import { cloudKnot, type CloudField } from './dualScaleGeometry'

export type GpuModule = { x: number; y: number; width: number; height: number }
type GL = globalThis.WebGL2RenderingContext
type WebGLProgram = globalThis.WebGLProgram
type WebGLBuffer = globalThis.WebGLBuffer
type WebGLVertexArrayObject = globalThis.WebGLVertexArrayObject
type WebGLTexture = globalThis.WebGLTexture
type WebGLUniformLocation = globalThis.WebGLUniformLocation
const vertex = `#version 300 es
precision highp float;
out vec2 uv;
void main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2); uv=p; gl_Position=vec4(p*2.-1.,0.,1.); }`
const palette = `vec3 palette(float v, bool power){
  vec3 a=power?vec3(43.,66.,103.):vec3(30.,61.,80.);
  vec3 b=power?vec3(53.,145.,140.):vec3(134.,166.,174.);
  vec3 c=power?vec3(235.,222.,140.):vec3(248.,247.,232.);
  float t=clamp(v,0.,1.)*2.; return (t<1.?mix(a,b,t):mix(b,c,t-1.))/255.;
}`
const fragment = `#version 300 es
precision highp float;
precision highp sampler2D;
in vec2 uv; out vec4 outColor;
uniform vec2 center, halfSpan;
uniform sampler2D mainKnots, detailKnots;
uniform vec2 mainOrigin, detailOrigin;
uniform float mainScale, detailScale, detailWeight, threshold, edgeWidth, depth;
uniform int model, waveCount;
uniform vec4 waves[64];
uniform float bias, contrast;
${palette}
vec4 weights(float t){float t2=t*t,t3=t2*t;return vec4(1.-3.*t+3.*t2-t3,3.*t3-6.*t2+4.,-3.*t3+3.*t2+3.*t+1.,t3)/6.;}
float correlated(sampler2D knots, vec2 origin, float scale, vec2 pos){
  vec2 q=pos/scale; ivec2 base=ivec2(floor(q)-origin)-ivec2(1);
  vec4 wx=weights(fract(q.x)), wy=weights(fract(q.y)); float value=0.;
  for(int y=0;y<4;y++) value+=wy[y]*dot(wx,texelFetch(knots,base+ivec2(0,y),0));
  return value/sqrt(dot(wx,wx)*dot(wy,wy));
}
void main(){
  vec2 pos=center+(uv*2.-1.)*halfSpan;
  float transmission;
  if(model==2){
    float v=correlated(mainKnots,mainOrigin,mainScale,pos)+detailWeight*correlated(detailKnots,detailOrigin,detailScale,pos);
    float core=max(0.,(v-threshold)/edgeWidth);
    transmission=exp(-depth*core*core/(1.+core*core));
  }else{
    float v=bias;
    for(int i=0;i<64;i++){ if(i>=waveCount)break; v+=waves[i].z*sin(dot(pos,waves[i].xy)+waves[i].w); }
    float z=contrast*v; transmission=exp(-depth*(max(z,0.)+log(1.+exp(-abs(z)))));
  }
  outColor=vec4(palette(transmission,false),1.);
}`
const moduleVertex = `#version 300 es
precision highp float;
layout(location=0) in vec4 geometry;
layout(location=1) in vec2 state;
uniform vec2 center, halfSpan;
uniform float resolution;
out vec2 moduleUv; flat out vec2 moduleState; flat out vec2 pixelSize;
void main(){
  vec2 corners[6]=vec2[6](vec2(-.5,-.5),vec2(.5,-.5),vec2(.5,.5),vec2(-.5,-.5),vec2(.5,.5),vec2(-.5,.5));
  vec2 c=corners[gl_VertexID]; moduleUv=c+.5; moduleState=state; pixelSize=geometry.zw/resolution;
  vec2 p=(geometry.xy-center+c*geometry.zw)/halfSpan;
  if(pixelSize.x<1.3)p=vec2(5.);
  gl_Position=vec4(p,0.,1.);
}`
const moduleFragment = `#version 300 es
precision highp float;
in vec2 moduleUv; flat in vec2 moduleState; flat in vec2 pixelSize;
uniform bool power;
out vec4 outColor;
${palette}
void main(){
  vec3 color=moduleState.y<.5?vec3(.796,.827,.816):palette(moduleState.x,power);
  vec2 edge=min(moduleUv,1.-moduleUv)*pixelSize;
  if(min(edge.x,edge.y)<.5)color=mix(color,vec3(.15,.27,.31),.5);
  if(pixelSize.x>8. && abs(moduleUv.y-.5)*pixelSize.y<.35)color=mix(color,vec3(.15,.27,.31),.4);
  outColor=vec4(color,1.);
}`

// Frozen *model coefficients*, not a low-resolution image. The original cubic
// B-spline/normalization is reconstructed in the shader at every screen pixel.
export function knotTextureData(
  field: CloudField,
  scale: number,
  seed: number,
  duration: number,
) {
  const a = (field.direction_degrees * Math.PI) / 180
  const vx = field.speed_m_s * duration * Math.cos(a),
    vy = field.speed_m_s * duration * Math.sin(a)
  const extent = field.extent_m ?? 10000,
    margin = extent * 4
  const minX =
    Math.floor(((field.x_min_m ?? -5000) - margin - Math.max(0, vx)) / scale) -
    2
  const minY =
    Math.floor(((field.y_min_m ?? -5000) - margin - Math.max(0, vy)) / scale) -
    2
  const maxX =
    Math.ceil(
      ((field.x_min_m ?? -5000) + extent + margin - Math.min(0, vx)) / scale,
    ) + 2
  const maxY =
    Math.ceil(
      ((field.y_min_m ?? -5000) + extent + margin - Math.min(0, vy)) / scale,
    ) + 2
  const width = maxX - minX + 1,
    height = maxY - minY + 1,
    values = new Float32Array(width * height)
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++)
      values[y * width + x] = cloudKnot(seed, minX + x, minY + y)
  return { minX, minY, width, height, values }
}

export class CloudGpu {
  readonly canvas = globalThis.document.createElement('canvas')
  readonly gl: GL
  private fieldProgram: WebGLProgram
  private moduleProgram: WebGLProgram
  private geometry: WebGLBuffer
  private states: WebGLBuffer
  private vao: WebGLVertexArrayObject
  private textures: WebGLTexture[] = []
  private locations = new Map<string, WebGLUniformLocation | null>()
  private count = 0
  private textureBytes = 0
  private geometryBytes = 0
  private stateBytes = 0
  private vx: number
  private vy: number
  private disposed = false
  private lost = false
  readonly stats = {
    frames: 0,
    textureUploads: 0,
    geometryUploads: 0,
    colorUploads: 0,
    drawCalls: 0,
    contexts: 1,
  }
  constructor(field: CloudField, duration: number) {
    this.canvas.className = 'cloud-gpu'
    this.canvas.style.cssText =
      'position:absolute;inset:0;width:100%;height:100%'
    const gl = this.canvas.getContext('webgl2', {
      alpha: false,
      antialias: false,
      depth: false,
      stencil: false,
    })
    if (!gl)
      throw new Error(
        '当前浏览器未提供 WebGL2，无法启用 GPU 云场；请检查浏览器硬件加速。',
      )
    this.gl = gl
    const a = (field.direction_degrees * Math.PI) / 180
    this.vx = field.speed_m_s * Math.cos(a)
    this.vy = field.speed_m_s * Math.sin(a)
    this.fieldProgram = this.program(vertex, fragment)
    this.moduleProgram = this.program(moduleVertex, moduleFragment)
    this.geometry = gl.createBuffer()!
    this.states = gl.createBuffer()!
    this.vao = gl.createVertexArray()!
    gl.bindVertexArray(this.vao)
    gl.bindBuffer(gl.ARRAY_BUFFER, this.geometry)
    gl.enableVertexAttribArray(0)
    gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0)
    gl.vertexAttribDivisor(0, 1)
    gl.bindBuffer(gl.ARRAY_BUFFER, this.states)
    gl.enableVertexAttribArray(1)
    gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 0, 0)
    gl.vertexAttribDivisor(1, 1)
    gl.bindVertexArray(null)
    gl.useProgram(this.fieldProgram)
    const p = field.correlated
    for (const [unit, name, scale, seed] of [
      [0, 'main', p?.main_scale_m ?? 1600, p?.seed ?? 0],
      [1, 'detail', p?.detail_scale_m ?? 350, (p?.seed ?? 0) ^ 0xa511e9b3],
    ] as const) {
      const data = knotTextureData(field, scale, seed, duration)
      // Pack four adjacent original coefficients in RGBA. This evaluates the
      // identical cubic dot product with four fetches instead of sixteen.
      const packed = new Float32Array(data.width * data.height * 4)
      for (let y = 0; y < data.height; y++)
        for (let x = 0; x < data.width; x++)
          for (let c = 0; c < 4; c++)
            packed[(y * data.width + x) * 4 + c] = cloudKnot(
              seed,
              data.minX + x + c,
              data.minY + y,
            )
      const texture = gl.createTexture()!
      this.textures.push(texture)
      gl.activeTexture(gl.TEXTURE0 + unit)
      gl.bindTexture(gl.TEXTURE_2D, texture)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
      gl.texImage2D(
        gl.TEXTURE_2D,
        0,
        gl.RGBA32F,
        data.width,
        data.height,
        0,
        gl.RGBA,
        gl.FLOAT,
        packed,
      )
      this.textureBytes += packed.byteLength
      this.stats.textureUploads++
      gl.uniform1i(this.location(this.fieldProgram, `${name}Knots`), unit)
      gl.uniform2f(
        this.location(this.fieldProgram, `${name}Origin`),
        data.minX,
        data.minY,
      )
      gl.uniform1f(this.location(this.fieldProgram, `${name}Scale`), scale)
    }
    const scalar = {
      detailWeight: p?.detail_weight ?? 0.1,
      threshold: p?.clear_threshold ?? 0.15,
      edgeWidth: p?.edge_width ?? 1,
      depth: field.optical_depth,
      bias: field.bias ?? 0,
      contrast: field.contrast ?? 1.5,
    }
    for (const [key, value] of Object.entries(scalar))
      gl.uniform1f(this.location(this.fieldProgram, key), value)
    gl.uniform1i(
      this.location(this.fieldProgram, 'model'),
      field.model === 'frozen_correlated_optical_depth_v2' ? 2 : 1,
    )
    const waves = field.waves ?? []
    if (waves.length > 64)
      throw new Error('当前运行的云场波数超过 GPU 显式支持上限64，未截断模型。')
    gl.uniform1i(this.location(this.fieldProgram, 'waveCount'), waves.length)
    if (waves.length)
      gl.uniform4fv(
        this.location(this.fieldProgram, 'waves[0]'),
        new Float32Array(
          waves.flatMap((w) => {
            const a = (w.direction_degrees * Math.PI) / 180,
              k = (2 * Math.PI) / w.wavelength_m
            return [
              k * Math.cos(a),
              k * Math.sin(a),
              w.amplitude,
              w.phase_radians,
            ]
          }),
        ),
      )
    this.canvas.addEventListener('webglcontextlost', this.onLost)
  }
  private onLost = (e: globalThis.Event) => {
    e.preventDefault()
    this.lost = true
  }
  private location(program: WebGLProgram, name: string) {
    const key = `${program === this.fieldProgram ? 'f' : 'm'}:${name}`
    if (!this.locations.has(key))
      this.locations.set(key, this.gl.getUniformLocation(program, name))
    return this.locations.get(key)!
  }
  private program(vs: string, fs: string) {
    const gl = this.gl,
      program = gl.createProgram()!
    for (const [type, source] of [
      [gl.VERTEX_SHADER, vs],
      [gl.FRAGMENT_SHADER, fs],
    ] as const) {
      const shader = gl.createShader(type)!
      gl.shaderSource(shader, source)
      gl.compileShader(shader)
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS))
        throw new Error(`云场着色器编译失败：${gl.getShaderInfoLog(shader)}`)
      gl.attachShader(program, shader)
      gl.deleteShader(shader)
    }
    gl.linkProgram(program)
    if (!gl.getProgramParameter(program, gl.LINK_STATUS))
      throw new Error(`云场着色器链接失败：${gl.getProgramInfoLog(program)}`)
    return program
  }
  setGeometry(items: GpuModule[]) {
    const gl = this.gl
    this.count = items.length
    const data = new Float32Array(
      items.flatMap((m) => [m.x, m.y, m.width, m.height]),
    )
    gl.bindBuffer(gl.ARRAY_BUFFER, this.geometry)
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW)
    this.geometryBytes = data.byteLength
    gl.bindBuffer(gl.ARRAY_BUFFER, this.states)
    gl.bufferData(gl.ARRAY_BUFFER, this.count * 8, gl.DYNAMIC_DRAW)
    this.stateBytes = this.count * 8
    this.stats.geometryUploads++
  }
  setStates(values: Float32Array) {
    if (values.length !== this.count * 2)
      throw new Error('组件状态长度与冻结几何不一致')
    this.gl.bindBuffer(this.gl.ARRAY_BUFFER, this.states)
    this.gl.bufferSubData(this.gl.ARRAY_BUFFER, 0, values)
    this.stats.colorUploads++
  }
  render(
    width: number,
    height: number,
    pixelRatio: number,
    center: number[],
    resolution: number,
    time: number,
    power: boolean,
  ) {
    if (this.disposed || this.lost) return
    const gl = this.gl,
      w = Math.round(width * pixelRatio),
      h = Math.round(height * pixelRatio)
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w
      this.canvas.height = h
    }
    gl.viewport(0, 0, w, h)
    gl.useProgram(this.fieldProgram)
    gl.bindVertexArray(null)
    gl.uniform2f(
      this.location(this.fieldProgram, 'center'),
      center[0]! - this.vx * time,
      center[1]! - this.vy * time,
    )
    gl.uniform2f(
      this.location(this.fieldProgram, 'halfSpan'),
      (width * resolution) / 2,
      (height * resolution) / 2,
    )
    gl.drawArrays(gl.TRIANGLES, 0, 3)
    this.stats.drawCalls++
    if (this.count) {
      gl.useProgram(this.moduleProgram)
      gl.bindVertexArray(this.vao)
      gl.uniform2f(
        this.location(this.moduleProgram, 'center'),
        center[0]!,
        center[1]!,
      )
      gl.uniform2f(
        this.location(this.moduleProgram, 'halfSpan'),
        (width * resolution) / 2,
        (height * resolution) / 2,
      )
      gl.uniform1f(this.location(this.moduleProgram, 'resolution'), resolution)
      gl.uniform1i(this.location(this.moduleProgram, 'power'), power ? 1 : 0)
      gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, this.count)
      this.stats.drawCalls++
      gl.bindVertexArray(null)
    }
    this.stats.frames++
  }
  diagnostics() {
    return {
      ...this.stats,
      lost: this.lost,
      modules: this.count,
      textureBytes: this.textureBytes,
      bufferBytes: this.geometryBytes + this.stateBytes,
      drawingBufferBytes: this.canvas.width * this.canvas.height * 4,
      gpuTimingExtension: !!this.gl.getExtension(
        'EXT_disjoint_timer_query_webgl2',
      ),
      maxTextureSize: this.gl.getParameter(this.gl.MAX_TEXTURE_SIZE) as number,
    }
  }
  dispose() {
    if (this.disposed) return
    this.disposed = true
    const gl = this.gl
    for (const texture of this.textures) gl.deleteTexture(texture)
    gl.deleteBuffer(this.geometry)
    gl.deleteBuffer(this.states)
    gl.deleteVertexArray(this.vao)
    gl.deleteProgram(this.fieldProgram)
    gl.deleteProgram(this.moduleProgram)
    this.canvas.removeEventListener('webglcontextlost', this.onLost)
    gl.getExtension('WEBGL_lose_context')?.loseContext()
  }
}
