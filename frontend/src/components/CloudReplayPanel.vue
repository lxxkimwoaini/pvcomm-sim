<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import DualScaleCloud from './DualScaleCloud.vue'
import { fieldTransmission } from '../dualScaleGeometry'
type HTMLCanvasElement = globalThis.HTMLCanvasElement
type CanvasRenderingContext2D = globalThis.CanvasRenderingContext2D
type ImageData = globalThis.ImageData
type AbortController = globalThis.AbortController
import { init, use, type EChartsType } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import {
  getCloudWindow,
  getCloudOverview,
  type CloudWindow,
  type RunSnapshot,
} from '../api/client'
import {
  arrayLayout,
  cloudFieldSampler,
  colorRamp,
  FIELD,
  fieldProjection,
  lastAt,
} from '../cloudGeometry'

use([
  LineChart,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
])
const props = defineProps<{
  runKey: string
  snapshot: RunSnapshot
  cursorNs: string
  playing: boolean
  rate: number
}>()
const emit = defineEmits<{
  seek: [utcNs: string]
  play: []
  rate: [value: number]
  buffering: [value: boolean]
}>()
const active = ref<CloudWindow>()
const overview = ref<CloudWindow>()
let overviewPending = false
const error = ref('')
const buffering = ref(false)
const localBuffering = ref(false)
const source = ref<'M2' | 'Oracle'>('M2')
const powerMode = ref('normalized')
const curve = ref('total')
const selectedLayer = ref(0)
const fieldNode = ref<HTMLCanvasElement>()
const powerNode = ref<HTMLCanvasElement>()
const chartNode = ref<HTMLDivElement>()
const cursorNode = ref<HTMLDivElement>()
const hover = ref('')
const cache = new Map<number, CloudWindow>()
const pending = new Map<number, Promise<void>>()
const controllers = new Set<AbortController>()
let version = 0
let chart: EChartsType | undefined
let observer: ResizeObserver | undefined
let imageCanvas: HTMLCanvasElement | undefined
let pixels: ImageData | undefined
let fieldContext: CanvasRenderingContext2D | null = null
let powerContext: CanvasRenderingContext2D | null = null
let paintFrame = 0
let lastPaint = -Infinity
let draggingCurve = false
function stopCurveDrag() {
  draggingCurve = false
}
let failedSegment: number | undefined
let samplerKey = ''
let sampler: ReturnType<typeof cloudFieldSampler> | undefined
const fieldPalette = Array.from({ length: 1025 }, (_, i) => colorRamp(i / 1024))
const origin = computed(() => active.value?.scene_start_utc_ns)
const time = computed(() =>
  origin.value
    ? Math.max(0, Number(BigInt(props.cursorNs) - BigInt(origin.value)) / 1e9)
    : 0,
)
const duration = computed(() => active.value?.duration_s ?? 0)
const sites = computed(() =>
  props.snapshot.stations.filter((s) => s.x_m != null && s.y_m != null),
)
const map = computed(() => fieldProjection(sites.value))
const layers = computed(() => [
  ...new Map(
    (active.value?.stations ?? [])
      .filter((s) => s.layer)
      .map((s) => [JSON.stringify(s.layer), s.layer!]),
  ).values(),
])
const layer = computed(
  () => layers.value[selectedLayer.value] ?? layers.value[0],
)
const sec = (ns: string) =>
  origin.value ? Number(BigInt(ns) - BigInt(origin.value)) / 1e9 : 0
function streamsFor(window: CloudWindow | undefined) {
  return sites.value.map((site) => {
    const record = window?.stations?.find(
      (s) => s.station_id === site.station_id,
    )
    return {
      site,
      physical: (record?.physical ?? []).map((p) => ({
        ...p,
        t: sec(p.ts_event_utc_ns),
      })),
      telemetry: [1001, 1005, 1006, 1008].map((ioa) => ({
        ioa,
        rows: (record?.telemetry ?? [])
          .filter((p) => p.ioa === ioa)
          .map((p) => ({ ...p, t: sec(p.available_at) })),
      })),
      connections: (record?.telemetry ?? [])
        .filter((p) => p.event_type === 'master_connection_state')
        .map((p) => ({ ...p, t: sec(p.available_at) })),
    }
  })
}
const streams = computed(() => streamsFor(active.value))
function reading(
  stream: (typeof streams.value)[number],
  ioa: number,
  t: number,
  window: CloudWindow | undefined = active.value,
): number | null {
  if (!window || t < window.start_s || t > window.end_s) return null
  if (source.value === 'Oracle') {
    const point = lastAt(stream.physical, t, (p) => p.t)
    if (!point || t - point.t > 2.5) return null
    const key = {
      1001: 'p_actual_kw',
      1005: 'ghi_w_m2',
      1006: 'p_set_accepted_kw',
      1008: 'p_avail_kw',
    }[ioa] as 'p_actual_kw' | 'ghi_w_m2' | 'p_set_accepted_kw' | 'p_avail_kw'
    return point[key] ?? null
  }
  const point = lastAt(
    stream.telemetry.find((s) => s.ioa === ioa)?.rows ?? [],
    t,
    (p) => p.t,
  )
  const connection = lastAt(stream.connections, t, (p) => p.t)
  if (
    !point ||
    point.quality_valid === false ||
    t - point.t > stream.site.telemetry_period_s * 2 + 1 ||
    connection?.state !== 'OPEN'
  )
    return null
  return point.value ?? null
}
const current = computed(() =>
  streams.value.map((s) => {
    const p = reading(s, 1001, time.value),
      avail = reading(s, 1008, time.value)
    const connection = lastAt(s.connections, time.value, (p) => p.t)
    return {
      site: s.site,
      p,
      avail,
      ghi: reading(s, 1005, time.value),
      target: reading(s, 1006, time.value),
      normalized: p == null ? null : p / s.site.capacity_kw,
      state:
        connection?.state === 'OPEN'
          ? '正常'
          : connection?.state === 'CLOSED'
            ? '中断'
            : '未知',
    }
  }),
)
const complete = computed(
  () => current.value.length === 3 && current.value.every((s) => s.p != null),
)
const total = computed(() =>
  complete.value ? current.value.reduce((sum, s) => sum + s.p!, 0) : null,
)
const powerMaximum = computed(() =>
  powerMode.value === 'normalized'
    ? 1
    : Math.max(1, ...sites.value.map((s) => s.capacity_kw)),
)
const unit = computed(() =>
  powerMode.value === 'normalized' ? 'P / P额定' : 'kW',
)
const format = (v: number | null | undefined, n = 2) =>
  v == null ? '—' : v.toFixed(n)
const cursor = computed(() =>
  origin.value
    ? (BigInt(origin.value) + BigInt(Math.round(time.value * 1e9))).toString()
    : undefined,
)
const jumps = computed(() => {
  if (active.value?.field) {
    const field = active.value.field
    const events = sites.value.map((s) => {
      let min = 1,
        t = 0
      for (let sec = 15; sec < duration.value - 15; sec += 5) {
        const value = fieldTransmission(field, s.x_m!, s.y_m!, sec)
        if (value < min) {
          min = value
          t = sec
        }
      }
      return { label: `${s.station_id} 低透射`, t }
    })
    return [
      { label: '试验开始', t: 0 },
      ...events,
      { label: '试验末段', t: Math.max(0, duration.value - 10) },
    ]
  }
  if (!layer.value) return []
  const l = layer.value,
    angle = (l.direction_degrees * Math.PI) / 180
  const arrivals = sites.value.map((s) => ({
    label: s.station_id,
    t:
      l.shadow.center_s +
      (s.x_m! * Math.cos(angle) + s.y_m! * Math.sin(angle)) /
        l.shadow.speed_m_s,
  }))
  return [
    {
      label: '云影到达',
      t:
        Math.min(...arrivals.map((p) => p.t)) -
        l.shadow.half_width_m / l.shadow.speed_m_s,
    },
    ...arrivals,
    {
      label: '云影离开',
      t:
        Math.max(...arrivals.map((p) => p.t)) +
        l.shadow.half_width_m / l.shadow.speed_m_s,
    },
  ].filter((p) => p.t >= 0 && p.t <= duration.value)
})
function seek(t: number) {
  if (origin.value)
    emit(
      'seek',
      (
        BigInt(origin.value) +
        BigInt(Math.round(Math.max(0, Math.min(duration.value, t)) * 1e9))
      ).toString(),
    )
}
function syncBuffer() {
  const needs =
    !active.value ||
    time.value < active.value.start_s ||
    time.value > active.value.end_s
  buffering.value = needs
  emit('buffering', needs || localBuffering.value)
}
function localBuffer(value: boolean) {
  localBuffering.value = value
  syncBuffer()
}
async function fetchSegment(start: number) {
  if (cache.has(start) || pending.has(start) || failedSegment === start)
    return pending.get(start)
  const controller = new globalThis.AbortController(),
    expected = version
  controllers.add(controller)
  const task = (async () => {
    try {
      const result = await getCloudWindow(
        props.runKey,
        start,
        controller.signal,
      )
      if (expected !== version) return
      cache.set(start, result)
      if (result.field && !overview.value && !overviewPending)
        void preloadOverview()
      const target = Math.floor(time.value / 120) * 120
      if (!active.value || start === target) active.value = result
      // Three bounded windows; never accumulate the entire run in browser memory.
      for (const key of [...cache.keys()].sort(
        (a, b) => Math.abs(b - target) - Math.abs(a - target),
      ))
        if (cache.size > 3 && key !== target) cache.delete(key)
      error.value = ''
      ensureWindow()
    } catch (cause) {
      if (expected === version && !controller.signal.aborted) {
        failedSegment = start
        if (start === Math.floor(time.value / 120) * 120) {
          error.value =
            cause instanceof Error ? cause.message : '时间段读取失败'
          emit('buffering', true)
        }
      }
    } finally {
      if (expected === version) pending.delete(start)
      controllers.delete(controller)
    }
  })()
  pending.set(start, task)
  await task
}
async function preloadOverview() {
  overviewPending = true
  const c = new globalThis.AbortController(),
    expected = version
  controllers.add(c)
  try {
    const result = await getCloudOverview(props.runKey, c.signal)
    if (expected === version) overview.value = result
  } catch {
    /* Bounded window replay remains usable. */
  } finally {
    if (expected === version) overviewPending = false
    controllers.delete(c)
  }
}
function ensureWindow() {
  if (!active.value) {
    void fetchSegment(0)
    return
  }
  if (active.value.unavailable_reason) {
    emit('buffering', true)
    return
  }
  const target =
    Math.floor(
      Math.min(time.value, Math.max(0, duration.value - 0.000001)) / 120,
    ) * 120
  if (cache.has(target) && active.value !== cache.get(target))
    active.value = cache.get(target)
  syncBuffer()
  if (buffering.value) void fetchSegment(target)
  else if (
    active.value!.end_s - time.value < 20 &&
    active.value!.end_s < duration.value
  )
    void fetchSegment(target + 120)
}
function retry() {
  failedSegment = undefined
  ensureWindow()
}
function makeContext(canvas: HTMLCanvasElement) {
  canvas.width = FIELD.width * 2
  canvas.height = FIELD.height * 2
  const ctx = canvas.getContext('2d')!
  ctx.setTransform(2, 0, 0, 2, 0, 0)
  return ctx
}
function axes(ctx: CanvasRenderingContext2D, power = false) {
  const { left, top, size, width, height } = FIELD
  ctx.fillStyle = '#fbfcfa'
  ctx.fillRect(0, 0, width, height)
  ctx.fillStyle = power ? '#eef1ee' : '#f8f7e8'
  ctx.fillRect(left, top, size, size)
}
function decorations(ctx: CanvasRenderingContext2D, power = false) {
  const { left, top, size } = FIELD
  ctx.strokeStyle = '#9eaaa9'
  ctx.lineWidth = 0.8
  ctx.strokeRect(left, top, size, size)
  ctx.font = '11px system-ui'
  ctx.fillStyle = '#71817f'
  for (let i = 0; i <= 4; i++) {
    const p = left + (i / 4) * size,
      q = top + (i / 4) * size
    ctx.beginPath()
    ctx.moveTo(p, top + size)
    ctx.lineTo(p, top + size + 5)
    ctx.moveTo(left - 5, q)
    ctx.lineTo(left, q)
    ctx.stroke()
    ctx.textAlign = 'center'
    ctx.fillText(
      (map.value.x0 + (i / 4) * map.value.span).toFixed(0),
      p,
      top + size + 21,
    )
    ctx.textAlign = 'right'
    ctx.fillText(
      (map.value.y0 + (1 - i / 4) * map.value.span).toFixed(0),
      left - 9,
      q + 4,
    )
  }
  ctx.textAlign = 'left'
  ctx.fillText('北 / m', left - 37, top - 12)
  ctx.textAlign = 'center'
  ctx.fillText('东向 / m', left + size / 2, top + size + 43)
  const gx = 562,
    gy = 115,
    gh = 220
  for (let y = 0; y < gh; y++) {
    ctx.fillStyle = `rgb(${colorRamp(1 - y / gh, power).join(',')})`
    ctx.fillRect(gx, gy + y, 14, 1.5)
  }
  ctx.strokeRect(gx, gy, 14, gh)
  ctx.fillStyle = '#455b5b'
  ctx.textAlign = 'left'
  ctx.font = '11px system-ui'
  ctx.fillText(
    power
      ? powerMode.value === 'normalized'
        ? '归一化出力'
        : powerMode.value === 'available'
          ? '可用功率'
          : '实际有功'
      : '有效透射率',
    gx - 6,
    gy - 17,
  )
  for (const fraction of [1, 0.5, 0])
    ctx.fillText(
      format(
        fraction * (power ? powerMaximum.value : 1),
        power && powerMaximum.value > 1 ? 0 : 1,
      ),
      gx + 22,
      gy + (1 - fraction) * gh + 4,
    )
  ctx.fillText(power ? unit.value : '模型系数', gx - 4, gy + gh + 29)
  if (!power && layer.value) {
    const angle = (layer.value.direction_degrees * Math.PI) / 180
    const x = gx + 5,
      y = 412,
      dx = 43 * Math.cos(angle),
      dy = -43 * Math.sin(angle)
    ctx.strokeStyle = '#456a74'
    ctx.lineWidth = 1.6
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(x + dx, y + dy)
    ctx.stroke()
    ctx.beginPath()
    ctx.moveTo(x + dx, y + dy)
    ctx.lineTo(
      x + dx - 9 * Math.cos(angle - 0.4),
      y + dy + 9 * Math.sin(angle - 0.4),
    )
    ctx.lineTo(
      x + dx - 9 * Math.cos(angle + 0.4),
      y + dy + 9 * Math.sin(angle + 0.4),
    )
    ctx.closePath()
    ctx.fillStyle = '#456a74'
    ctx.fill()
    ctx.fillText(`${layer.value.shadow.speed_m_s} m/s`, gx - 2, y + 28)
    ctx.fillText(`${layer.value.direction_degrees}° 东偏北`, gx - 2, y + 46)
  }
}
function arrays(ctx: CanvasRenderingContext2D, power = false) {
  for (const record of current.value) {
    const s = record.site,
      layout = arrayLayout(s.capacity_kw),
      scale = FIELD.size / map.value.span
    const width = layout.width * scale,
      height = layout.height * scale,
      x = map.value.x(s.x_m!) - width / 2,
      y = map.value.y(s.y_m!) - height / 2
    ctx.strokeStyle = '#657e7a'
    ctx.lineWidth = 0.9
    ctx.setLineDash(power ? [] : [3, 3])
    ctx.strokeRect(x - 3, y - 3, width + 6, height + 6)
    ctx.setLineDash([])
    if (power) {
      const v =
        powerMode.value === 'normalized'
          ? record.normalized
          : powerMode.value === 'available'
            ? record.avail
            : record.p
      const rgb =
        v == null
          ? '#c8cfcc'
          : `rgb(${colorRamp(v / powerMaximum.value, true).join(',')})`
      ctx.fillStyle = rgb
      for (let col = 0; col < layout.columns; col++)
        for (let row = 0; row < layout.rows; row++)
          ctx.fillRect(
            x + (col * width) / layout.columns,
            y + (row * height) / layout.rows,
            width / layout.columns - 1.2,
            height / layout.rows - 1.2,
          )
      ctx.fillStyle = '#3b5455'
      ctx.textAlign = 'center'
      ctx.font = '11px system-ui'
      ctx.fillText(
        `${format(record.p)} kW`,
        map.value.x(s.x_m!),
        y + height + 20,
      )
    }
    ctx.font = '12px system-ui'
    ctx.textAlign = 'center'
    ctx.fillStyle = '#294950'
    // White label backing prevents text disappearing in the cloud field.
    const label = `${s.station_id} · ${s.capacity_kw} kW`,
      tw = ctx.measureText(label).width
    ctx.fillStyle = 'rgba(251,252,250,.86)'
    ctx.fillRect(map.value.x(s.x_m!) - tw / 2 - 4, y - 29, tw + 8, 19)
    ctx.fillStyle = '#294950'
    ctx.fillText(label, map.value.x(s.x_m!), y - 15)
  }
}
function paint() {
  if (!fieldNode.value || !powerNode.value || !active.value) return
  fieldContext ??= makeContext(fieldNode.value)
  powerContext ??= makeContext(powerNode.value)
  axes(fieldContext)
  if (layer.value) {
    if (!imageCanvas) {
      imageCanvas = globalThis.document.createElement('canvas')
      imageCanvas.width = 240
      imageCanvas.height = 240
      pixels = imageCanvas.getContext('2d')!.createImageData(240, 240)
    }
    const img = pixels!,
      l = layer.value,
      m = map.value
    const key = JSON.stringify([l, m.x0, m.y0, m.span])
    if (key !== samplerKey) {
      sampler = cloudFieldSampler(l, m.x0, m.y0, m.span, 240)
      samplerKey = key
    }
    const values = sampler!(time.value)
    for (let i = 0; i < values.length; i++) {
      const rgb = fieldPalette[Math.round(values[i]! * 1024)]!,
        pos = i * 4
      img.data[pos] = rgb[0]
      img.data[pos + 1] = rgb[1]
      img.data[pos + 2] = rgb[2]
      img.data[pos + 3] = 255
    }
    imageCanvas.getContext('2d')!.putImageData(img, 0, 0)
    fieldContext.imageSmoothingEnabled = true
    fieldContext.imageSmoothingQuality = 'high'
    fieldContext.drawImage(
      imageCanvas,
      FIELD.left,
      FIELD.top,
      FIELD.size,
      FIELD.size,
    )
  }
  arrays(fieldContext)
  decorations(fieldContext)
  axes(powerContext, true)
  arrays(powerContext, true)
  decorations(powerContext, true)
}
function schedulePaint() {
  if (paintFrame) return
  paintFrame = globalThis.requestAnimationFrame(() => {
    paintFrame = 0
    paint()
    if (chart && cursorNode.value) {
      const x = chart.convertToPixel({ xAxisIndex: 0 }, time.value)
      if (typeof x === 'number')
        cursorNode.value.style.transform = `translateX(${x}px)`
    }
  })
}
function drawChart() {
  if (!chartNode.value || !active.value) return
  if (!chart) {
    chart = init(chartNode.value)
    chart.getZr().on('click', (e) => {
      if (!chart?.containPixel({ gridIndex: 0 }, [e.offsetX, e.offsetY])) return
      const point = chart.convertFromPixel({ gridIndex: 0 }, [
        e.offsetX,
        e.offsetY,
      ])
      if (Array.isArray(point)) seek(point[0])
    })
    const dragTo = (e: { offsetX: number; offsetY: number }) => {
      if (!chart?.containPixel({ gridIndex: 0 }, [e.offsetX, e.offsetY])) return
      const point = chart.convertFromPixel({ gridIndex: 0 }, [
        e.offsetX,
        e.offsetY,
      ])
      if (Array.isArray(point)) seek(point[0])
    }
    chart.getZr().on('mousedown', (e) => {
      draggingCurve = !!chart?.containPixel({ gridIndex: 0 }, [
        e.offsetX,
        e.offsetY,
      ])
      if (draggingCurve) dragTo(e)
    })
    chart.getZr().on('mousemove', (e) => {
      if (draggingCurve) dragTo(e)
    })
    chart.getZr().on('mouseup', stopCurveDrag)
    globalThis.addEventListener('pointerup', stopCurveDrag)
    observer = new ResizeObserver(() => {
      chart?.resize()
      schedulePaint()
    })
    observer.observe(chartNode.value)
  }
  const chartWindow = overview.value ?? active.value
  const chartStreams = streamsFor(chartWindow)
  const ioa =
    curve.value === 'ghi' ? 1005 : curve.value === 'available' ? 1008 : 1001
  const stamps = new Set<number>([chartWindow.start_s, chartWindow.end_s])
  for (const s of chartStreams) {
    const points =
      source.value === 'Oracle'
        ? s.physical
        : (s.telemetry.find((m) => m.ioa === ioa)?.rows ?? [])
    for (const p of points) {
      if (p.t >= chartWindow.start_s && p.t <= chartWindow.end_s)
        stamps.add(p.t)
      const expiry =
        p.t +
        (source.value === 'Oracle' ? 2.5 : s.site.telemetry_period_s * 2 + 1) +
        0.00001
      if (expiry < chartWindow.end_s) stamps.add(expiry)
    }
    if (source.value === 'M2')
      for (const p of s.connections)
        if (p.t >= chartWindow.start_s) stamps.add(p.t)
  }
  const ordered = [...stamps].sort((a, b) => a - b)
  const colors = ['#306985', '#3d9484', '#be9954']
  const lines =
    curve.value === 'total'
      ? [
          {
            name: '三站合计',
            data: ordered.map((t) => {
              const values = chartStreams.map((s) =>
                reading(s, 1001, t, chartWindow),
              )
              return [
                t,
                values.length === 3 && values.every((v) => v != null)
                  ? values.reduce<number>((sum, v) => sum + v!, 0)
                  : null,
              ]
            }),
            color: '#357d79',
          },
        ]
      : chartStreams.map((s, i) => ({
          name: s.site.station_id,
          color: colors[i],
          data: ordered.map((t) => {
            const v = reading(s, ioa, t, chartWindow)
            return [
              t,
              v == null
                ? null
                : curve.value === 'normalized'
                  ? v / s.site.capacity_kw
                  : v,
            ]
          }),
        }))
  chart.setOption(
    {
      animation: false,
      color: colors,
      tooltip: {
        trigger: 'axis',
        valueFormatter: (v: unknown) =>
          typeof v === 'number' ? v.toFixed(3) : '缺测',
      },
      legend: {
        top: 0,
        right: 14,
        textStyle: { color: '#647878', fontSize: 11 },
      },
      grid: { left: 64, right: 38, top: 38, bottom: 38 },
      xAxis: {
        type: 'value',
        min: chartWindow.start_s,
        max: chartWindow.end_s,
        name: 's',
        axisLabel: { formatter: (v: number) => v.toFixed(0), color: '#748481' },
        splitLine: { lineStyle: { color: '#e8edeb' } },
      },
      yAxis: {
        type: 'value',
        name:
          curve.value === 'ghi'
            ? 'W/m²'
            : curve.value === 'normalized'
              ? 'P / P额定'
              : 'kW',
        min: 0,
        max: curve.value === 'normalized' ? 1 : undefined,
        axisLabel: { color: '#748481' },
        splitLine: { lineStyle: { color: '#e5ebe8' } },
      },
      series: [
        {
          id: 'cursor',
          name: '',
          type: 'line',
          data: [],
          markLine: {
            silent: true,
            symbol: 'none',
            label: { show: false },
            lineStyle: { color: '#b86b49', width: 1.4, type: 'solid' },
            data: [],
          },
        },
        ...lines.map((line) => ({
          id: line.name,
          name: line.name,
          type: 'line',
          step: 'end',
          showSymbol: false,
          connectNulls: false,
          lineStyle: { width: 1.5, color: line.color },
          itemStyle: { color: line.color },
          data: line.data,
        })),
      ],
    },
    { replaceMerge: ['series'] },
  )
  schedulePaint()
}
const title = (r: (typeof current.value)[number]) =>
  `${r.site.station_id} · (${r.site.x_m}, ${r.site.y_m}) m\n${source.value === 'M2' ? '主站已收遥测' : 'Oracle电气真值'}\n辐照度 ${format(r.ghi)} W/m²\n实际 ${format(r.p)} kW · 可用 ${format(r.avail)} kW\n调控目标 ${format(r.target)} kW · 通信${r.state}`
const hitStyle = (s: (typeof sites.value)[number]) => {
  const a = arrayLayout(s.capacity_kw),
    scale = FIELD.size / map.value.span
  return {
    left: `${((map.value.x(s.x_m!) - (a.width * scale) / 2 - 5) / FIELD.width) * 100}%`,
    top: `${((map.value.y(s.y_m!) - (a.height * scale) / 2 - 5) / FIELD.height) * 100}%`,
    width: `${((a.width * scale + 10) / FIELD.width) * 100}%`,
    height: `${((a.height * scale + 10) / FIELD.height) * 100}%`,
  }
}
watch(
  () => props.runKey,
  () => {
    version++
    for (const c of controllers) c.abort()
    controllers.clear()
    pending.clear()
    cache.clear()
    active.value = undefined
    overview.value = undefined
    overviewPending = false
    localBuffering.value = false
    failedSegment = undefined
    selectedLayer.value = 0
    error.value = ''
    buffering.value = true
    emit('buffering', true)
    void fetchSegment(0)
  },
  { immediate: true },
)
watch(time, () => {
  ensureWindow()
  if (Math.abs(time.value - lastPaint) > 0.02 || !props.playing) {
    lastPaint = time.value
    schedulePaint()
  }
})
watch([active, overview, source, curve], async () => {
  await nextTick()
  drawChart()
  schedulePaint()
})
watch([powerMode, selectedLayer], schedulePaint)
onBeforeUnmount(() => {
  version++
  for (const c of controllers) c.abort()
  globalThis.cancelAnimationFrame(paintFrame)
  observer?.disconnect()
  chart?.dispose()
  globalThis.removeEventListener('pointerup', stopCurveDrag)
  emit('buffering', false)
})
</script>

<template>
  <div
    class="cloud-replay scientific-cloud"
    data-testid="cloud-replay"
    :data-cloud-cursor="cursor"
    :data-scene-time="time"
    :data-buffering="buffering"
    :data-source="source"
  >
    <header class="science-heading">
      <div>
        <p class="science-eyebrow">SPATIOTEMPORAL RESPONSE · ORACLE</p>
        <h2>云影运动与分布式光伏出力</h2>
      </div>
      <div class="science-clock">
        <span>仿真时刻</span
        ><strong
          >{{ time.toFixed(1).padStart(5, '0') }}
          <small>/ {{ duration.toFixed(0) }} s</small></strong
        >
      </div>
    </header>
    <div class="science-context">
      <span
        >三站 · {{ sites.reduce((sum, s) => sum + s.capacity_kw, 0) }} kW ·
        {{
          active?.field ? '区域—场站双尺度 / 北向上' : '同坐标 / 北向上'
        }}</span
      >
      <span v-if="layer"
        >{{ layer.shadow.speed_m_s }} m/s · {{ layer.direction_degrees }}° ·
        半宽 {{ layer.shadow.half_width_m }} m · τ
        {{ layer.shadow.optical_depth }}</span
      >
      <span v-else-if="active?.field"
        >{{ active.field.speed_m_s }} m/s ·
        {{ active.field.direction_degrees }}° · 二维多尺度合成云场 ·
        独立试验</span
      >
      <label
        >出力来源
        <select v-model="source" aria-label="空间出力数据来源">
          <option value="M2">M2 主站遥测</option>
          <option value="Oracle">Oracle 电气真值</option>
        </select></label
      >
    </div>
    <p v-if="error" class="science-notice" role="alert">
      {{ error }} <button @click="retry">重试</button>
    </p>
    <p v-else-if="active?.unavailable_reason" class="science-notice">
      {{ active.unavailable_reason }}
    </p>
    <DualScaleCloud
      v-if="active?.field && origin"
      :run-key="runKey"
      :field="active.field"
      :time="time"
      :duration="duration"
      :origin="origin"
      :current="current"
      @buffering="localBuffer"
    />
    <div v-else class="science-fields">
      <figure>
        <figcaption>
          <span><b>A</b> 地面云影透射率分布场</span
          ><label v-if="layers.length > 1"
            >配置
            <select v-model="selectedLayer">
              <option v-for="(_, i) in layers" :key="i" :value="i">
                光学层 {{ i + 1 }}
              </option>
            </select></label
          ><small v-else>既有光学层 · 模型诊断</small>
        </figcaption>
        <div class="field-surface">
          <canvas
            ref="fieldNode"
            class="scalar-field"
            aria-label="连续二维地面云影透射率场"
            :data-map-range="`${map.x0},${map.y0},${map.span}`"
          />
          <button
            v-for="r in current"
            :key="r.site.station_id"
            class="station-hit"
            :style="hitStyle(r.site)"
            :title="title(r)"
            :aria-label="`${r.site.station_id} 云影位置`"
            @mouseenter="hover = r.site.station_id"
            @mouseleave="hover = ''"
            @focus="hover = r.site.station_id"
            @blur="hover = ''"
          />
        </div>
      </figure>
      <figure>
        <figcaption>
          <span><b>B</b> 光伏站点出力空间分布</span
          ><select v-model="powerMode" aria-label="空间出力指标">
            <option value="normalized">归一化实际出力</option>
            <option value="actual">实际有功功率</option>
            <option value="available">可用功率</option>
          </select>
        </figcaption>
        <div class="field-surface">
          <canvas
            ref="powerNode"
            class="power-field"
            aria-label="光伏阵列站点出力场"
            :data-map-range="`${map.x0},${map.y0},${map.span}`"
          />
          <button
            v-for="r in current"
            :key="r.site.station_id"
            class="station-hit"
            :style="hitStyle(r.site)"
            :title="title(r)"
            :aria-label="`${r.site.station_id} 阵列出力`"
            :data-cloud-station="r.site.station_id"
            :data-x-m="r.site.x_m"
            :data-y-m="r.site.y_m"
            :data-capacity="r.site.capacity_kw"
            :data-power="r.p"
            :data-ghi="r.ghi"
            :data-normalized="r.normalized"
            @mouseenter="hover = r.site.station_id"
            @mouseleave="hover = ''"
            @focus="hover = r.site.station_id"
            @blur="hover = ''"
          />
        </div>
      </figure>
    </div>
    <div v-if="!active?.field" class="field-footnote">
      <span>细线：容量比例阵列示意，同站组件共享站点值；灰色：缺测或过期</span
      ><span>{{
        hover
          ? title(current.find((r) => r.site.station_id === hover)!).replaceAll(
              '\n',
              ' · ',
            )
          : '背景：NASA POWER 历史小时数据；云影：模型空间扰动；出力：已有运行记录'
      }}</span>
    </div>
    <div class="science-controls">
      <button
        class="play-control"
        :aria-label="playing ? '暂停云影回放' : '播放云影回放'"
        :disabled="!!active?.unavailable_reason || !!error"
        @click="emit('play')"
      >
        {{ playing ? 'Ⅱ 暂停' : '▷ 播放' }}
      </button>
      <select
        :value="rate"
        aria-label="云影回放速度"
        @change="
          emit('rate', Number(($event.target as HTMLSelectElement).value))
        "
      >
        <option v-for="v in [1, 5, 10]" :key="v" :value="v">{{ v }}×</option>
      </select>
      <input
        class="science-timeline"
        type="range"
        min="0"
        :max="duration || 1"
        step="0.05"
        :value="time"
        aria-label="云影仿真时间"
        @input="seek(Number(($event.target as HTMLInputElement).value))"
      />
      <span class="buffer-status" role="status">{{
        error
          ? '读取失败'
          : buffering
            ? '缓存时间段…'
            : playing
              ? '连续回放'
              : '已暂停'
      }}</span>
    </div>
    <div class="science-jumps">
      <span>关键时刻</span
      ><button v-for="p in jumps" :key="p.label" @click="seek(p.t)">
        {{ p.label }} <small>{{ p.t.toFixed(1) }}s</small>
      </button>
    </div>
    <section class="response-section">
      <header class="response-heading">
        <div class="total-power">
          <span>三站合计实际有功</span
          ><strong data-testid="cloud-total"
            >{{ format(total) }} <small>kW</small></strong
          ><small
            >{{ source === 'M2' ? 'M2 已收观测' : 'Oracle 电气记录' }} · 有效
            {{ current.filter((s) => s.p != null).length }} / 3{{
              complete ? '' : ' · 数据不完整'
            }}</small
          >
        </div>
        <div class="curve-tabs" role="group" aria-label="响应曲线指标">
          <button
            v-for="tab in [
              { key: 'total', label: '合计有功' },
              { key: 'actual', label: '三站实际功率' },
              { key: 'ghi', label: '三站辐照度' },
              { key: 'available', label: '可用功率' },
              { key: 'normalized', label: '归一化出力' },
            ]"
            :key="tab.key"
            :aria-pressed="curve === tab.key"
            @click="curve = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>
      </header>
      <div class="chart-wrap">
        <div
          ref="chartNode"
          class="cloud-chart"
          role="img"
          aria-label="站点响应与当前时间游标联动曲线"
        />
        <div ref="cursorNode" class="curve-cursor" aria-hidden="true" />
      </div>
      <p class="curve-note">
        离线曲线 {{ (overview ?? active)?.start_s.toFixed(0) ?? '—' }}–{{
          (overview ?? active)?.end_s.toFixed(0) ?? '—'
        }}
        s · 测量值按原采样保持，不插值；预载记录逐时刻筛选，竖线为唯一回放游标。
      </p>
    </section>
    <details class="science-details">
      <summary>站点读数、配置与科学边界</summary>
      <table>
        <thead>
          <tr>
            <th>站点 / 坐标 m</th>
            <th>辐照度 W/m²</th>
            <th>实际 kW</th>
            <th>可用 kW</th>
            <th>调控目标 kW</th>
            <th>M2通信</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in current" :key="r.site.station_id">
            <td>
              {{ r.site.station_id }} ({{ r.site.x_m }}, {{ r.site.y_m }})
            </td>
            <td>{{ format(r.ghi) }}</td>
            <td>{{ format(r.p) }}</td>
            <td>{{ format(r.avail) }}</td>
            <td>{{ format(r.target) }}</td>
            <td>{{ r.state }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="!active?.field">
        阵列组件数量、形状及占地均为示意，不代表真实组件清单；未计算组件级电气功率。透射率0–1是既有模型衰减系数，不是卫星观测或独立M3气象输入。完整场及预载窗口均仅用于Oracle离线诊断，M2默认接口不变。
      </p>
      <p v-else>
        本次为独立空间气象试验：坐标、云场及静态布局来自冻结配置，电气计算粒度与可用记录以局部视图的模型说明为准；未混入正式V1.0。历史小时背景、模型云影、物理诊断和M2遥测分别保留，Oracle信息不作为M2气象输入。
      </p>
      <p v-if="layer">
        center_s={{ layer.shadow.center_s }} · half_width_m={{
          layer.shadow.half_width_m
        }}
        · crosswind_width_m={{ layer.crosswind_width_m }} · optical_depth={{
          layer.shadow.optical_depth
        }}。色标仅显示裁剪，原数值保留；站点内无随机差异。
      </p>
    </details>
  </div>
</template>

<style scoped>
.chart-wrap {
  position: relative;
}
.curve-cursor {
  position: absolute;
  left: 0;
  top: 38px;
  bottom: 38px;
  width: 1.4px;
  background: #b86b49;
  pointer-events: none;
  will-change: transform;
}
.scientific-cloud {
  min-width: 0;
  background: #fbfcfa;
  color: #304e51;
  padding: 22px 24px 15px;
  border: 1px solid #dce5df;
  border-radius: 3px;
}
.science-heading,
.science-context,
.science-controls,
.response-heading,
.field-footnote {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
}
.science-heading h2 {
  font-size: 23px;
  letter-spacing: 0.015em;
  margin: 5px 0 12px;
  color: #25464d;
}
.science-eyebrow {
  font-size: 10px;
  letter-spacing: 0.16em;
  color: #7c928e;
  margin: 0;
}
.science-clock {
  text-align: right;
  white-space: nowrap;
  font-size: 11px;
  color: #728680;
}
.science-clock strong {
  display: block;
  font-size: 28px;
  font-weight: 500;
  color: #315759;
  font-variant-numeric: tabular-nums;
}
.science-clock small {
  font-size: 15px;
  color: #7a8e88;
}
.science-context {
  font-size: 11px;
  color: #7a8d87;
  padding: 3px 0 17px;
  flex-wrap: wrap;
  gap: 9px;
}
select,
button {
  font: inherit;
  color: #486862;
  background: #fbfcfa;
  border: 1px solid #cddbd4;
  border-radius: 3px;
  padding: 6px 9px;
}
button {
  cursor: pointer;
}
button:hover {
  background: #edf4ef;
}
button:disabled {
  opacity: 0.5;
  cursor: default;
}
select {
  padding: 4px 6px;
}
.science-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 22px;
}
figure {
  margin: 0;
  min-width: 0;
}
figcaption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 7px;
  font-size: 13px;
  height: 29px;
}
figcaption b {
  color: #98aaa3;
  font-size: 11px;
  margin-right: 9px;
}
figcaption small {
  font-size: 10px;
  color: #84958e;
}
.field-surface {
  position: relative;
  aspect-ratio: 650 / 552;
}
.field-surface canvas {
  display: block;
  width: 100%;
  height: 100%;
}
.station-hit {
  position: absolute;
  border: 0;
  padding: 0;
  background: transparent;
  border-radius: 0;
}
.station-hit:hover,
.station-hit:focus {
  background: #ffffff12;
  outline: 1px solid #9bafa5;
}
.field-footnote {
  align-items: flex-start;
  min-height: 35px;
  font-size: 10px;
  color: #86958e;
  line-height: 1.7;
  padding: 0 6px 10px;
}
.field-footnote span {
  flex: 1;
}
.science-controls {
  border-top: 1px solid #dce5df;
  padding: 14px 0 7px;
  justify-content: flex-start;
  gap: 12px;
  font-size: 12px;
}
.play-control {
  min-width: 76px;
  background: #e8f0e9;
}
.science-timeline {
  flex: 1;
  min-width: 70px;
  accent-color: #50857a;
}
.buffer-status {
  width: 87px;
  font-size: 11px;
  color: #8b9c94;
}
.science-jumps {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 10px;
  color: #8b9c94;
  padding: 0 0 14px 3px;
}
.science-jumps button {
  border-color: transparent;
  font-size: 11px;
  padding: 4px 7px;
}
.science-jumps small {
  color: #91a39a;
  margin-left: 3px;
}
.response-section {
  border-top: 1px solid #dce5df;
  padding-top: 13px;
}
.response-heading {
  align-items: flex-start;
}
.total-power {
  display: grid;
  gap: 2px;
  font-size: 11px;
  white-space: nowrap;
  color: #799087;
}
.total-power strong {
  color: #35796f;
  font-size: 25px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}
.total-power strong small {
  font-size: 13px;
}
.total-power > small {
  font-size: 10px;
}
.curve-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  font-size: 11px;
}
.curve-tabs button {
  border-color: transparent;
}
.curve-tabs button[aria-pressed='true'] {
  color: #2c6e63;
  background: #e7efe7;
}
.cloud-chart {
  height: 225px;
  width: 100%;
}
.curve-note {
  font-size: 10px;
  color: #95a199;
  margin: 0 0 7px 3px;
}
.science-details {
  font-size: 11px;
  color: #87988f;
  line-height: 1.9;
  border-top: 1px solid #e7ece7;
  padding-top: 7px;
}
.science-details summary {
  cursor: pointer;
}
table {
  width: 100%;
  text-align: left;
  font-size: 10px;
  border-collapse: collapse;
}
td,
th {
  padding: 6px;
  border-bottom: 1px solid #e2e9e2;
}
.science-notice {
  font-size: 12px;
  color: #936f45;
}
@media (max-width: 1000px) {
  .science-fields {
    gap: 8px;
  }
  figcaption {
    font-size: 11px;
  }
  figcaption small {
    display: none;
  }
}
@media (max-width: 760px) {
  .scientific-cloud {
    padding: 13px 10px;
  }
  .science-fields {
    grid-template-columns: 1fr;
  }
  .science-heading {
    flex-wrap: wrap;
    gap: 0;
  }
  .science-heading h2 {
    font-size: 19px;
  }
  .science-clock {
    text-align: left;
  }
  .science-clock strong {
    font-size: 22px;
  }
  .field-footnote {
    flex-direction: column;
    gap: 4px;
  }
  .response-heading {
    flex-direction: column;
    gap: 9px;
  }
  .science-controls {
    gap: 7px;
  }
  .buffer-status {
    display: none;
  }
  .science-details {
    overflow-x: auto;
  }
}
</style>
