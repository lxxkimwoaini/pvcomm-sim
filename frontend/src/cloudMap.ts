import Map from 'ol/Map.js'
import View from 'ol/View.js'
import Layer from 'ol/layer/Layer.js'
import Projection from 'ol/proj/Projection.js'
import ScaleLine from 'ol/control/ScaleLine.js'
import { defaults as interactions } from 'ol/interaction/defaults.js'
import type { FrameState } from 'ol/Map.js'
import type { ComponentWindow } from './api/client'
import { CloudGpu, type GpuModule } from './cloudGpu'
import { localProjection, type CloudField } from './dualScaleGeometry'
import 'ol/ol.css'

export type MapSite = {
  station_id: string
  capacity_kw: number
  x_m?: number | null
  y_m?: number | null
}
export type Inventory = { site: MapSite; data: ComponentWindow }
export type ComponentSample = ComponentWindow['samples'][number]
export type ModuleHit = { station: string; module: number } | null
type Bounds = [number, number, number, number]
type Geometry = {
  item: Inventory
  modules: GpuModule[]
  bounds: Bounds
  groups: { name: string; bounds: Bounds; kind: 'string' | 'inverter' }[]
}
const projection = new Projection({
  code: 'PVCOMM:LOCAL-METRES',
  units: 'm',
  extent: [-5000, -5000, 5000, 5000],
  global: false,
})

export class ScientificCloudMap {
  readonly map: Map
  readonly gpu: CloudGpu
  readonly id = globalThis.crypto.randomUUID()
  private overlay = globalThis.document.createElement('canvas')
  private root = globalThis.document.createElement('div')
  private inventories: Geometry[] = []
  private geometryKey = ''
  private stateKey = ''
  private labelKey = ''
  private selected = 'PV01'
  private mode = 'transmittance'
  private group = 'inverter'
  private hover: ModuleHit = null
  private time = 0
  private lastMeta = 0
  private renderCost: number[] = []
  private region: boolean
  private defaultExtent: Bounds
  constructor(
    readonly target: globalThis.HTMLElement,
    field: CloudField,
    duration: number,
    region: boolean,
    private onSelect: (id: string) => void,
    private onHover: (hit: ModuleHit) => void,
  ) {
    this.region = region
    const extent = field.extent_m ?? 10000,
      x = field.x_min_m ?? -5000,
      y = field.y_min_m ?? -5000
    this.defaultExtent = [x, y, x + extent, y + extent]
    this.gpu = new CloudGpu(field, duration)
    this.root.className = 'ol-layer scientific-gpu-layer'
    this.root.style.cssText = 'position:absolute;inset:0;pointer-events:none'
    this.overlay.style.cssText =
      'position:absolute;inset:0;width:100%;height:100%;pointer-events:none'
    this.overlay.className = 'map-annotations'
    this.root.append(this.gpu.canvas, this.overlay)
    const layer = new Layer({ render: (state) => this.draw(state) })
    this.map = new Map({
      target,
      layers: [layer],
      pixelRatio: Math.min(2, globalThis.devicePixelRatio || 1),
      controls: [
        new ScaleLine({ units: 'metric', minWidth: 70, maxWidth: 130 }),
      ],
      interactions: interactions({
        altShiftDragRotate: false,
        pinchRotate: false,
        doubleClickZoom: false,
      }),
      view: new View({
        projection,
        center: [0, 0],
        resolution: 10000 / 460,
        minResolution: 0.0005,
        maxResolution: 10000 / 256,
        constrainResolution: false,
        smoothResolutionConstraint: true,
        enableRotation: false,
        extent: [x, y, x + extent, y + extent],
        constrainOnlyCenter: true,
      }),
    })
    target.dataset.mapId = this.id
    if (import.meta.env.DEV)
      Object.defineProperty(target, '__pvcommMap', {
        configurable: true,
        value: this,
      })
    this.map.on('singleclick', (event) => {
      const id = this.hitStation(event.coordinate)
      if (id) this.onSelect(id)
    })
    this.map.on('dblclick', (event) => {
      const id = this.hitStation(event.coordinate)
      if (id) {
        this.onSelect(id)
        this.fitStation(id, 420)
      } else
        this.map.getView().animate({
          resolution: this.map.getView().getResolution()! / 2,
          anchor: event.coordinate,
          duration: 300,
        })
      event.preventDefault()
    })
    this.map.on('pointermove', (event) => {
      if (event.dragging) return
      const hit = this.query(event.coordinate)
      if (
        hit?.station !== this.hover?.station ||
        hit?.module !== this.hover?.module
      ) {
        this.hover = hit
        this.labelKey = ''
        this.onHover(hit)
        this.map.render()
      }
      target.style.cursor = this.hitStation(event.coordinate)
        ? 'pointer'
        : 'grab'
    })
    this.map.getViewport()!.addEventListener('pointerleave', this.leave)
    this.reset(0)
  }
  private leave = () => {
    this.hover = null
    this.onHover(null)
    this.labelKey = ''
    this.map.render()
  }
  private hitStation(coordinate: number[]) {
    const resolution = this.map.getView().getResolution()!
    for (const g of this.inventories) {
      const s = g.item.site
      if (
        Math.abs(coordinate[0]! - s.x_m!) < 25 * resolution &&
        Math.abs(coordinate[1]! - s.y_m!) < 25 * resolution
      )
        return s.station_id
      if (
        coordinate[0]! >= g.bounds[0] &&
        coordinate[0]! <= g.bounds[2] &&
        coordinate[1]! >= g.bounds[1] &&
        coordinate[1]! <= g.bounds[3]
      )
        return s.station_id
    }
  }
  query(coordinate: number[]): ModuleHit {
    for (const g of this.inventories)
      for (let i = 0; i < g.modules.length; i++) {
        const m = g.modules[i]!
        if (
          Math.abs(coordinate[0]! - m.x) <= m.width / 2 &&
          Math.abs(coordinate[1]! - m.y) <= m.height / 2
        )
          return {
            station: g.item.site.station_id,
            module: g.item.data.layout[i]!.module,
          }
      }
    return null
  }
  setInventories(items: Inventory[]) {
    const key = items
      .map(
        ({ site, data }) =>
          `${site.station_id}:${site.x_m}:${site.y_m}:${data.layout.length}:${data.array.module_width_m}:${data.array.module_height_m}`,
      )
      .join('|')
    if (key === this.geometryKey) return
    this.geometryKey = key
    this.inventories = items.map((item) => {
      const { site, data } = item
      const width = data.array.module_width_m ?? 1.15,
        height = data.array.module_height_m ?? 2.2
      const modules = data.layout.map((m) => ({
        x: site.x_m! + m.x_m,
        y: site.y_m! + m.y_m,
        width,
        height,
      }))
      const bounds = (mods: GpuModule[]): Bounds => [
        Math.min(...mods.map((m) => m.x - m.width / 2)),
        Math.min(...mods.map((m) => m.y - m.height / 2)),
        Math.max(...mods.map((m) => m.x + m.width / 2)),
        Math.max(...mods.map((m) => m.y + m.height / 2)),
      ]
      const groups = (['inverter', 'string'] as const).flatMap((kind) =>
        [...new Set(data.layout.map((m) => m[kind]))].map((id) => ({
          kind,
          name: `${kind === 'string' ? 'S' : 'INV'}${id + 1}`,
          bounds: bounds(
            modules.filter((_, i) => data.layout[i]![kind] === id),
          ),
        })),
      )
      return { item, modules, bounds: bounds(modules), groups }
    })
    this.gpu.setGeometry(this.inventories.flatMap((g) => g.modules))
    this.stateKey = ''
    this.labelKey = ''
  }
  update(
    samples: globalThis.Map<string, ComponentSample | undefined>,
    mode: string,
    selected: string,
    group = 'inverter',
  ) {
    if (this.group !== group) {
      this.group = group
      this.labelKey = ''
    }
    if (this.selected !== selected) {
      this.selected = selected
      this.labelKey = ''
    }
    this.mode = this.region ? 'transmittance' : mode
    const key =
      this.mode +
      '|' +
      this.inventories
        .map(
          (g) =>
            samples.get(g.item.site.station_id)?.ts_event_utc_ns ?? 'missing',
        )
        .join('|')
    if (key === this.stateKey) return
    this.stateKey = key
    const values = new Float32Array(
      this.inventories.reduce((s, g) => s + g.modules.length * 2, 0),
    )
    let offset = 0
    for (const g of this.inventories) {
      const p = samples.get(g.item.site.station_id),
        stc = g.item.data.array.module_stc_kw ?? 0.5
      for (const m of g.item.data.layout) {
        values[offset++] = !p
          ? 0
          : this.mode === 'transmittance'
            ? p.transmittance[m.module]!
            : this.mode === 'ghi'
              ? p.ghi_w_m2[m.module]! / 1100
              : this.mode === 'working'
                ? p.module_working_dc_kw[m.module]! / stc
                : p.module_mpp_kw[m.module]! / stc
        values[offset++] = p ? 1 : 0
      }
    }
    this.gpu.setStates(values)
    this.labelKey = ''
  }
  fitStation(id: string, duration = 350) {
    const g = this.inventories.find((g) => g.item.site.station_id === id)
    if (!g) return
    const local = localProjection(
      g.item.data.layout,
      g.item.data.array.module_width_m ?? 1.15,
      g.item.data.array.module_height_m ?? 2.2,
    )
    const x0 = local.x0 + g.item.site.x_m!,
      y0 = local.y0 + g.item.site.y_m!
    this.map.getView().fit([x0, y0, x0 + local.span, y0 + local.span], {
      duration,
      size: this.map.getSize(),
    })
  }
  reset(duration = 350) {
    if (!this.region) {
      this.fitStation(this.selected, duration)
      return
    }
    this.map
      .getView()
      .fit(this.defaultExtent, { duration, size: this.map.getSize() })
  }
  render(time: number) {
    if (this.time === time) return
    this.time = time
    this.map.renderSync()
  }
  private draw(state: FrameState) {
    const start = globalThis.performance.now()
    const { center, resolution } = state.viewState,
      [width, height] = state.size
    this.gpu.render(
      width!,
      height!,
      state.pixelRatio,
      center,
      resolution,
      this.time,
      !['transmittance', 'ghi'].includes(this.mode),
    )
    this.annotations(state)
    const now = globalThis.performance.now()
    this.renderCost.push(now - start)
    if (this.renderCost.length > 3600) this.renderCost.shift()
    if (now - this.lastMeta > 100) {
      this.lastMeta = now
      this.target.dataset.mapRange = `${center[0]! - (width! * resolution) / 2},${center[1]! - (height! * resolution) / 2},${width! * resolution}`
      this.target.dataset.resolution = String(resolution)
      this.target.dataset.renderTime = String(this.time)
      this.target.dataset.center = center.join(',')
    }
    return this.root
  }
  private annotations(state: FrameState) {
    const { center, resolution } = state.viewState,
      [width, height] = state.size,
      ratio = state.pixelRatio
    const key = `${center.join(',')}:${resolution}:${width}:${height}:${this.selected}:${this.hover?.station}:${this.hover?.module}:${this.stateKey}`
    if (this.labelKey === key) return
    this.labelKey = key
    const canvas = this.overlay
    if (
      canvas.width !== Math.round(width! * ratio) ||
      canvas.height !== Math.round(height! * ratio)
    ) {
      canvas.width = Math.round(width! * ratio)
      canvas.height = Math.round(height! * ratio)
    }
    const ctx = canvas.getContext('2d')!
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
    ctx.clearRect(0, 0, width!, height!)
    const x = (v: number) => width! / 2 + (v - center[0]!) / resolution
    const y = (v: number) => height! / 2 - (v - center[1]!) / resolution
    const rect = (b: Bounds) =>
      [
        x(b[0]),
        y(b[3]),
        (b[2] - b[0]) / resolution,
        (b[3] - b[1]) / resolution,
      ] as const
    // World-coordinate grid, never fictitious topography.
    const span = width! * resolution,
      step = 10 ** Math.floor(Math.log10(span / 3))
    ctx.strokeStyle = '#5f75781b'
    ctx.lineWidth = 0.6
    for (
      let wx = Math.ceil((center[0]! - span / 2) / step) * step;
      wx < center[0]! + span / 2;
      wx += step
    ) {
      ctx.beginPath()
      ctx.moveTo(x(wx), 0)
      ctx.lineTo(x(wx), height!)
      ctx.stroke()
    }
    const sy = height! * resolution
    for (
      let wy = Math.ceil((center[1]! - sy / 2) / step) * step;
      wy < center[1]! + sy / 2;
      wy += step
    ) {
      ctx.beginPath()
      ctx.moveTo(0, y(wy))
      ctx.lineTo(width!, y(wy))
      ctx.stroke()
    }
    for (const g of this.inventories) {
      const b = rect(g.bounds)
      if (b[0] > width! || b[1] > height! || b[0] + b[2] < 0 || b[1] + b[3] < 0)
        continue
      const s = g.item.site,
        px = x(s.x_m!),
        py = y(s.y_m!),
        mw = g.modules[0]!.width / resolution
      if (b[2] > 6) {
        ctx.strokeStyle = this.selected === s.station_id ? '#ad7444' : '#3b6070'
        ctx.lineWidth = 1.2
        ctx.strokeRect(...b)
      }
      if (mw < 1.3) {
        ctx.fillStyle = '#fbfcfae6'
        ctx.fillRect(px - 20, py - 15, 40, 30)
        ctx.strokeStyle = this.selected === s.station_id ? '#ad7444' : '#3b6070'
        ctx.lineWidth = this.selected === s.station_id ? 2 : 1
        ctx.strokeRect(px - 20, py - 15, 40, 30)
        ctx.fillStyle = '#4b7480'
        for (let a = 0; a < 4; a++)
          for (let b = 0; b < 2; b++)
            ctx.fillRect(px - 15 + a * 8, py - 9 + b * 10, 6, 8)
      }
      if (mw > 3)
        for (const group of g.groups) {
          if (group.kind === 'string' && this.group !== 'string' && mw <= 12)
            continue
          const b = rect(group.bounds)
          ctx.strokeStyle = '#55778f99'
          ctx.setLineDash([4, 3])
          ctx.strokeRect(...b)
          ctx.setLineDash([])
          if (mw > 12 && b[0] > -200 && b[0] < width!) {
            ctx.fillStyle = '#36545e'
            ctx.font = '10px system-ui'
            ctx.textAlign = 'left'
            ctx.fillText(group.name, b[0] + 2, b[1] - 3)
          }
        }
      if (mw > 42)
        for (let i = 0; i < g.modules.length; i++) {
          const m = g.modules[i]!,
            px = x(m.x),
            py = y(m.y)
          if (px < -mw || px > width! + mw || py < -mw || py > height! + mw)
            continue
          ctx.font = '11px system-ui'
          ctx.fillStyle = '#173d48'
          ctx.textAlign = 'center'
          ctx.fillText(`M${g.item.data.layout[i]!.module + 1}`, px, py)
        }
      if (this.hover?.station === s.station_id) {
        const i = g.item.data.layout.findIndex(
            (m) => m.module === this.hover?.module,
          ),
          m = g.modules[i]
        if (m) {
          ctx.strokeStyle = '#bd643b'
          ctx.lineWidth = 2
          ctx.strokeRect(
            x(m.x - m.width / 2),
            y(m.y + m.height / 2),
            m.width / resolution,
            m.height / resolution,
          )
        }
      }
      const label = `${s.station_id} · ${s.capacity_kw} kW`
      ctx.font = '12px system-ui'
      ctx.textAlign = 'center'
      const labelWidth = ctx.measureText(label).width
      const labelY =
        mw < 1.3 ? py - 30 : Math.max(17, Math.min(height! - 12, b[1] - 10))
      if (px >= 0 && px <= width!) {
        ctx.fillStyle = '#fbfcfae6'
        ctx.fillRect(px - labelWidth / 2 - 4, labelY - 14, labelWidth + 8, 19)
        ctx.fillStyle = '#2c4d58'
        ctx.fillText(label, px, labelY)
      }
    }
  }
  diagnostics() {
    const costs = [...this.renderCost].sort((a, b) => a - b)
    return {
      id: this.id,
      ...this.gpu.diagnostics(),
      cpuRenderP95Ms: costs[Math.floor(costs.length * 0.95)] ?? 0,
      center: this.map.getView().getCenter(),
      resolution: this.map.getView().getResolution(),
    }
  }
  dispose() {
    this.map.getViewport()!.removeEventListener('pointerleave', this.leave)
    delete (
      this.target as globalThis.HTMLElement & {
        __pvcommMap?: ScientificCloudMap
      }
    ).__pvcommMap
    this.map.setTarget(undefined)
    this.map.dispose()
    this.gpu.dispose()
  }
}
