import type { components } from './types/api.generated'
import { FIELD } from './cloudGeometry'
export type CloudField = components['schemas']['CloudField']
export type ModulePosition = components['schemas']['ModulePosition']

const knots = new Map<string, number>()
export function cloudKnot(seed: number, x: number, y: number): number {
  const key = `${seed}:${x}:${y}`
  const cached = knots.get(key)
  if (cached !== undefined) return cached
  function uniform(salt: number) {
    let h =
      (seed ^ Math.imul(x, 0x9e3779b1) ^ Math.imul(y, 0x85ebca77) ^ salt) >>> 0
    h = Math.imul(h ^ (h >>> 16), 0x7feb352d) >>> 0
    h = Math.imul(h ^ (h >>> 15), 0x846ca68b) >>> 0
    return (((h ^ (h >>> 16)) >>> 0) + 0.5) / 4294967296
  }
  const value =
    Math.sqrt(-2 * Math.log(uniform(0))) *
    Math.cos(2 * Math.PI * uniform(0x68bc21eb))
  if (knots.size >= 32768) knots.clear()
  knots.set(key, value)
  return value
}
function cloudWeights(t: number) {
  return [
    (1 - t) ** 3 / 6,
    (3 * t ** 3 - 6 * t * t + 4) / 6,
    (-3 * t ** 3 + 3 * t * t + 3 * t + 1) / 6,
    t ** 3 / 6,
  ]
}
export function correlatedCloudValue(
  seed: number,
  scale: number,
  x: number,
  y: number,
) {
  const fx = x / scale,
    fy = y / scale,
    ix = Math.floor(fx),
    iy = Math.floor(fy),
    wx = cloudWeights(fx - ix),
    wy = cloudWeights(fy - iy)
  let value = 0
  for (let r = 0; r < 4; r++)
    for (let c = 0; c < 4; c++)
      value += wx[c]! * wy[r]! * cloudKnot(seed, ix + c - 1, iy + r - 1)
  return (
    value /
    Math.sqrt(
      wx.reduce((s, v) => s + v * v, 0) * wy.reduce((s, v) => s + v * v, 0),
    )
  )
}

export function squareProjection(x0: number, y0: number, span: number) {
  return {
    x0,
    y0,
    span,
    x: (x: number) => FIELD.left + ((x - x0) / span) * FIELD.size,
    y: (y: number) => FIELD.top + FIELD.size - ((y - y0) / span) * FIELD.size,
    worldX: (px: number) => x0 + ((px - FIELD.left) / FIELD.size) * span,
    worldY: (py: number) =>
      y0 + ((FIELD.top + FIELD.size - py) / FIELD.size) * span,
  }
}

export function fieldTransmission(
  field: CloudField,
  x: number,
  y: number,
  t: number,
) {
  const a = (field.direction_degrees * Math.PI) / 180
  x -= field.speed_m_s * t * Math.cos(a)
  y -= field.speed_m_s * t * Math.sin(a)
  if (field.model === 'frozen_correlated_optical_depth_v2') {
    const p = field.correlated!
    const scalar =
      correlatedCloudValue(p.seed, p.main_scale_m, x, y) +
      (p.detail_weight ?? 0.1) *
        correlatedCloudValue(p.seed ^ 0xa511e9b3, p.detail_scale_m, x, y)
    const core = Math.max(
      0,
      (scalar - (p.clear_threshold ?? 0.15)) / (p.edge_width ?? 1),
    )
    return Math.exp((-field.optical_depth * core * core) / (1 + core * core))
  }
  let f = field.bias ?? 0
  for (const wave of field.waves ?? []) {
    const b = (wave.direction_degrees * Math.PI) / 180
    f +=
      wave.amplitude *
      Math.sin(
        (2 * Math.PI * (x * Math.cos(b) + y * Math.sin(b))) /
          wave.wavelength_m +
          wave.phase_radians,
      )
  }
  const z = (field.contrast ?? 1.5) * f
  return Math.exp(
    -field.optical_depth *
      (Math.max(z, 0) + Math.log1p(Math.exp(-Math.abs(z)))),
  )
}

// Precompute spatial phase. Time only rotates each saved sine/cosine pair.
// No noise, random coefficients, or reconstructed electrical values in the UI.
export function fieldRaster(
  field: CloudField,
  x0: number,
  y0: number,
  span: number,
  n: number,
) {
  if (field.model === 'frozen_correlated_optical_depth_v2') {
    const values = new Float32Array(n * n)
    return (t: number) => {
      for (let row = 0; row < n; row++)
        for (let col = 0; col < n; col++)
          values[row * n + col] = fieldTransmission(
            field,
            x0 + ((col + 0.5) * span) / n,
            y0 + (1 - (row + 0.5) / n) * span,
            t,
          )
      return values
    }
  }
  const a = (field.direction_degrees * Math.PI) / 180,
    vx = field.speed_m_s * Math.cos(a),
    vy = field.speed_m_s * Math.sin(a)
  const modes = (field.waves ?? []).map((w) => {
    const b = (w.direction_degrees * Math.PI) / 180,
      kx = (2 * Math.PI * Math.cos(b)) / w.wavelength_m,
      ky = (2 * Math.PI * Math.sin(b)) / w.wavelength_m
    const sin = new Float32Array(n * n),
      cos = new Float32Array(n * n)
    for (let r = 0; r < n; r++)
      for (let c = 0; c < n; c++) {
        const phase =
            kx * (x0 + ((c + 0.5) / n) * span) +
            ky * (y0 + (1 - (r + 0.5) / n) * span) +
            w.phase_radians,
          i = r * n + c
        sin[i] = Math.sin(phase) * w.amplitude
        cos[i] = Math.cos(phase) * w.amplitude
      }
    return { sin, cos, omega: kx * vx + ky * vy }
  })
  const scalar = new Float32Array(n * n),
    result = new Float32Array(n * n)
  return (t: number) => {
    scalar.fill(field.bias ?? 0)
    for (const m of modes) {
      const c = Math.cos(m.omega * t),
        s = Math.sin(m.omega * t)
      for (let i = 0; i < scalar.length; i++)
        scalar[i]! += m.sin[i]! * c - m.cos[i]! * s
    }
    for (let i = 0; i < scalar.length; i++) {
      const z = (field.contrast ?? 1.5) * scalar[i]!
      result[i] = Math.exp(
        -field.optical_depth *
          (Math.max(z, 0) + Math.log1p(Math.exp(-Math.abs(z)))),
      )
    }
    return result
  }
}

// A frozen field can be sampled once over its complete advected footprint.
// The viewer then pans the retained texture instead of re-evaluating every
// pixel every frame. Fine samples allow proper minification at regional scale.
export function frozenFieldGrid(
  field: CloudField,
  duration: number,
  step = field.model === 'frozen_correlated_optical_depth_v2' ? 25 : 10,
) {
  const angle = (field.direction_degrees * Math.PI) / 180,
    vx = field.speed_m_s * Math.cos(angle),
    vy = field.speed_m_s * Math.sin(angle),
    span = field.extent_m ?? 10000,
    x0 = (field.x_min_m ?? -5000) - Math.max(0, vx * duration),
    yTop = (field.y_min_m ?? -5000) + span - Math.min(0, vy * duration),
    width = Math.ceil((span + Math.abs(vx * duration)) / step),
    height = Math.ceil((span + Math.abs(vy * duration)) / step),
    values = new Float32Array(width * height)
  values.fill(field.bias ?? 0)
  if (field.model === 'frozen_correlated_optical_depth_v2') {
    values.fill(0)
    const p = field.correlated!
    addCorrelatedGrid(
      values,
      width,
      height,
      x0,
      yTop,
      step,
      p.seed,
      p.main_scale_m,
      1,
    )
    addCorrelatedGrid(
      values,
      width,
      height,
      x0,
      yTop,
      step,
      p.seed ^ 0xa511e9b3,
      p.detail_scale_m,
      p.detail_weight ?? 0.1,
    )
    for (let i = 0; i < values.length; i++) {
      const core = Math.max(
        0,
        (values[i]! - (p.clear_threshold ?? 0.15)) / (p.edge_width ?? 1),
      )
      values[i] = Math.exp(
        (-field.optical_depth * core * core) / (1 + core * core),
      )
    }
    return { x0, yTop, width, height, step, vx, vy, values }
  }
  for (const wave of field.waves ?? []) {
    const a = (wave.direction_degrees * Math.PI) / 180,
      kx = (2 * Math.PI * Math.cos(a)) / wave.wavelength_m,
      ky = (2 * Math.PI * Math.sin(a)) / wave.wavelength_m,
      ds = Math.sin(kx * step),
      dc = Math.cos(kx * step)
    for (let row = 0; row < height; row++) {
      const phase =
        kx * (x0 + step / 2) +
        ky * (yTop - (row + 0.5) * step) +
        wave.phase_radians
      let s = Math.sin(phase),
        c = Math.cos(phase)
      for (let col = 0; col < width; col++) {
        values[row * width + col]! += wave.amplitude * s
        const next = s * dc + c * ds
        c = c * dc - s * ds
        s = next
      }
    }
  }
  for (let i = 0; i < values.length; i++) {
    const z = (field.contrast ?? 1.5) * values[i]!
    values[i] = Math.exp(
      -field.optical_depth *
        (Math.max(z, 0) + Math.log1p(Math.exp(-Math.abs(z)))),
    )
  }
  return { x0, yTop, width, height, step, vx, vy, values }
}

// Sample the current visible world extent, including advection, at display
// resolution. Zoom never magnifies the old overview texture or adds frequencies.
export function visibleFieldGrid(
  field: CloudField,
  x0: number,
  y0: number,
  span: number,
  n: number,
  time: number,
) {
  if (field.model !== 'frozen_correlated_optical_depth_v2')
    return fieldRaster(field, x0, y0, span, n)(time)
  const a = (field.direction_degrees * Math.PI) / 180
  const x = x0 - field.speed_m_s * time * Math.cos(a)
  const yTop = y0 + span - field.speed_m_s * time * Math.sin(a)
  const values = new Float32Array(n * n)
  const p = field.correlated!
  addCorrelatedGrid(values, n, n, x, yTop, span / n, p.seed, p.main_scale_m, 1)
  addCorrelatedGrid(
    values,
    n,
    n,
    x,
    yTop,
    span / n,
    p.seed ^ 0xa511e9b3,
    p.detail_scale_m,
    p.detail_weight ?? 0.1,
  )
  for (let i = 0; i < values.length; i++) {
    const core = Math.max(
      0,
      (values[i]! - (p.clear_threshold ?? 0.15)) / (p.edge_width ?? 1),
    )
    values[i] = Math.exp(
      (-field.optical_depth * core * core) / (1 + core * core),
    )
  }
  return values
}

// Separable evaluation of the same B-spline formula, with no texture tiling.
function addCorrelatedGrid(
  values: Float32Array,
  width: number,
  height: number,
  x0: number,
  yTop: number,
  step: number,
  seed: number,
  scale: number,
  amplitude: number,
) {
  if (!amplitude) return
  const minRow = Math.floor((yTop - height * step) / scale) - 2,
    maxRow = Math.floor(yTop / scale) + 2,
    horizontal = new Float64Array((maxRow - minRow + 1) * width)
  const columns = Array.from({ length: width }, (_, col) => {
    const x = (x0 + (col + 0.5) * step) / scale,
      ix = Math.floor(x),
      w = cloudWeights(x - ix),
      norm = Math.sqrt(w.reduce((s, v) => s + v * v, 0))
    return { ix, w: w.map((v) => v / norm) }
  })
  for (let row = minRow; row <= maxRow; row++)
    for (let col = 0; col < width; col++) {
      const { ix, w } = columns[col]!
      let v = 0
      for (let c = 0; c < 4; c++) v += w[c]! * cloudKnot(seed, ix + c - 1, row)
      horizontal[(row - minRow) * width + col] = v
    }
  for (let row = 0; row < height; row++) {
    const y = (yTop - (row + 0.5) * step) / scale,
      iy = Math.floor(y),
      w = cloudWeights(y - iy),
      norm = Math.sqrt(w.reduce((s, v) => s + v * v, 0))
    for (let col = 0; col < width; col++) {
      let v = 0
      for (let r = 0; r < 4; r++)
        v += w[r]! * horizontal[(iy + r - 1 - minRow) * width + col]!
      values[row * width + col]! += (amplitude * v) / norm
    }
  }
}

export function localProjection(
  layout: ModulePosition[],
  width: number,
  height: number,
) {
  const xs = layout.map((m) => m.x_m),
    ys = layout.map((m) => m.y_m)
  const loX = Math.min(...xs) - width / 2,
    hiX = Math.max(...xs) + width / 2,
    loY = Math.min(...ys) - height / 2,
    hiY = Math.max(...ys) + height / 2
  const span = Math.max(25, (hiX - loX) * 1.26, (hiY - loY) * 1.26)
  return squareProjection((loX + hiX - span) / 2, (loY + hiY - span) / 2, span)
}
