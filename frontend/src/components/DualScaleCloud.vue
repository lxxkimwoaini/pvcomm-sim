<script setup lang="ts">
import {
  computed,
  inject,
  onBeforeUnmount,
  onMounted,
  ref,
  shallowRef,
  toRaw,
  watch,
} from 'vue'
import {
  getComponentWindow,
  type ComponentWindow,
  type RunSnapshot,
} from '../api/client'
import { FIELD, colorRamp, lastAt } from '../cloudGeometry'
import { squareProjection, type CloudField } from '../dualScaleGeometry'
import {
  ScientificCloudMap,
  type ModuleHit,
  type ComponentSample,
} from '../cloudMap'
import { replayClockKey, type ReplayClock } from '../replayClock'

type Canvas = globalThis.HTMLCanvasElement
type Context = globalThis.CanvasRenderingContext2D
type Station = RunSnapshot['stations'][number]
type Reading = {
  site: Station
  p: number | null
  avail: number | null
  ghi: number | null
  target: number | null
  state: string
}
const props = defineProps<{
  runKey: string
  field: CloudField
  time: number
  duration: number
  origin: string
  current: Reading[]
}>()
const emit = defineEmits<{ buffering: [value: boolean] }>()
const clock = inject<ReplayClock | undefined>(replayClockKey, undefined)
const selected = ref('PV01'),
  mode = ref('transmittance'),
  group = ref('inverter')
const hovered = shallowRef<ModuleHit>(null)
const regionTarget = ref<globalThis.HTMLDivElement>(),
  localTarget = ref<globalThis.HTMLDivElement>()
const regionFrame = ref<Canvas>(),
  localFrame = ref<Canvas>()
const windowData = shallowRef<ComponentWindow>()
const layouts = shallowRef<Record<string, ComponentWindow>>({})
const loading = ref(true),
  error = ref('')
const cache = new Map<string, ComponentWindow>(),
  pending = new Map<string, Promise<void>>()
const controllers = new Set<globalThis.AbortController>()
let generation = 0,
  animation = 0,
  lastDecor = 0,
  needsFit = true
let regionMap: ScientificCloudMap | undefined,
  localMap: ScientificCloudMap | undefined
let regionCtx: Context | undefined, localCtx: Context | undefined
const region = shallowRef(squareProjection(-5000, -5000, 10000)),
  local = shallowRef(squareProjection(-20, -20, 40))
const site = computed(
  () =>
    props.current.find((r) => r.site.station_id === selected.value) ??
    props.current[0],
)
const sec = (ns: string) => Number(BigInt(ns) - BigInt(props.origin)) / 1e9
const sample = computed(() => {
  const w = windowData.value
  if (
    !w ||
    w.station_id !== selected.value ||
    props.time < w.start_s ||
    props.time > w.end_s
  )
    return undefined
  const p = lastAt(w.samples, props.time, (p) => sec(p.ts_event_utc_ns))
  return p && props.time - sec(p.ts_event_utc_ns) <= 2.5 ? p : undefined
})
const moduleCount = computed(() => windowData.value?.layout.length ?? 0)
const fmt = (n: number | null | undefined, d = 2) =>
  n == null ? '—' : n.toFixed(d)
const summary = computed(() => {
  const p = sample.value
  if (!p) return undefined
  return {
    mpp: p.module_mpp_kw.reduce((a, b) => a + b, 0),
    dc: p.string_working_dc_kw.reduce((a, b) => a + b, 0),
    ac: p.inverter_available_ac_kw.reduce((a, b) => a + b, 0),
    min: Math.min(...p.transmittance),
    max: Math.max(...p.transmittance),
  }
})
const limit = computed(() =>
  site.value?.target == null || site.value?.avail == null
    ? '未知'
    : site.value.target + 0.1 < site.value.avail
      ? '目标限制中'
      : '未见目标限发',
)
const groups = computed(() => {
  const w = windowData.value,
    p = sample.value
  if (!w || !p) return []
  return group.value === 'string'
    ? p.string_working_dc_kw.map((v, i) => ({
        name: `S${String(i + 1).padStart(2, '0')}`,
        dc: v,
        ac: null as number | null,
      }))
    : p.inverter_dc_kw.map((v, i) => ({
        name: `INV${i + 1}`,
        dc: v,
        ac: p.inverter_available_ac_kw[i] ?? null,
      }))
})
function sync() {
  loading.value =
    !windowData.value ||
    windowData.value.station_id !== selected.value ||
    props.time < windowData.value.start_s ||
    props.time > windowData.value.end_s
  emit('buffering', false)
}
async function fetchWindow(station: string, start: number) {
  const key = `${station}:${start}`
  if (cache.has(key) || pending.has(key)) return pending.get(key)
  const expected = generation,
    c = new globalThis.AbortController()
  controllers.add(c)
  const task = (async () => {
    try {
      const value = await getComponentWindow(
        props.runKey,
        station,
        start,
        c.signal,
      )
      if (expected !== generation) return
      cache.set(key, value)
      layouts.value = { ...layouts.value, [station]: value }
      const target =
        Math.floor(
          Math.min(props.time, Math.max(0, props.duration - 0.001)) / 30,
        ) * 30
      if (station === selected.value && start === target) {
        windowData.value = value
        error.value = ''
      }
      // At most two windows per station, including its last selected interval.
      const same = [...cache.keys()]
        .filter((k) => k.startsWith(`${station}:`))
        .sort(
          (a, b) =>
            Math.abs(Number(b.split(':')[1]) - target) -
            Math.abs(Number(a.split(':')[1]) - target),
        )
      while (same.length > 2) cache.delete(same.shift()!)
      ensure()
    } catch (cause) {
      if (
        expected === generation &&
        !c.signal.aborted &&
        station === selected.value &&
        start === Math.floor(props.time / 30) * 30
      ) {
        error.value =
          cause instanceof Error ? cause.message : '组件记录读取失败'
        sync()
      }
    } finally {
      pending.delete(key)
      controllers.delete(c)
    }
  })()
  pending.set(key, task)
  await task
}
function ensure() {
  const start =
      Math.floor(
        Math.min(props.time, Math.max(0, props.duration - 0.001)) / 30,
      ) * 30,
    key = `${selected.value}:${start}`
  const cached = cache.get(key)
  if (cached && windowData.value !== cached) windowData.value = cached
  sync()
  if (loading.value && !error.value) void fetchWindow(selected.value, start)
  else if (start + 30 < props.duration && start + 30 - props.time < 20)
    void fetchWindow(selected.value, start + 30)
  // Preload all three inventories/windows so selecting a station during
  // playback does not introduce a new blocking request.
  for (const r of props.current) {
    void fetchWindow(r.site.station_id, start)
    if (start + 30 < props.duration && start + 30 - props.time < 20)
      void fetchWindow(r.site.station_id, start + 30)
  }
}
function retry() {
  if (!regionMap || !localMap) initialize()
  error.value = ''
  ensure()
}
function context(node: Canvas) {
  node.width = FIELD.width * 2
  node.height = FIELD.height * 2
  const ctx = node.getContext('2d')!
  ctx.setTransform(2, 0, 0, 2, 0, 0)
  return ctx
}
function base(ctx: Context) {
  ctx.fillStyle = '#fbfcfa'
  ctx.fillRect(0, 0, FIELD.width, FIELD.height)
  ctx.fillStyle = '#f0f2ec'
  ctx.fillRect(FIELD.left, FIELD.top, FIELD.size, FIELD.size)
}
function axes(
  ctx: Context,
  map: ReturnType<typeof squareProjection>,
  km = false,
) {
  const { left, top, size } = FIELD
  ctx.strokeStyle = '#91a3a2'
  ctx.lineWidth = 0.7
  ctx.strokeRect(left, top, size, size)
  ctx.font = '11px system-ui'
  ctx.fillStyle = '#627b7c'
  const decimals = Math.max(
    0,
    Math.min(5, 1 - Math.floor(Math.log10(map.span / 5 / (km ? 1000 : 1)))),
  )
  for (let i = 0; i <= 5; i++) {
    const x = left + (i / 5) * size,
      y = top + (i / 5) * size
    ctx.strokeStyle = 'rgba(95,117,120,.13)'
    ctx.beginPath()
    ctx.moveTo(x, top)
    ctx.lineTo(x, top + size)
    ctx.moveTo(left, y)
    ctx.lineTo(left + size, y)
    ctx.stroke()
    ctx.textAlign = 'center'
    ctx.fillText(
      ((map.x0 + (i / 5) * map.span) / (km ? 1000 : 1)).toFixed(decimals),
      x,
      top + size + 22,
    )
    ctx.textAlign = 'right'
    ctx.fillText(
      ((map.y0 + (1 - i / 5) * map.span) / (km ? 1000 : 1)).toFixed(decimals),
      left - 9,
      y + 4,
    )
  }
  ctx.textAlign = 'left'
  ctx.fillText(km ? '北 / km' : '北 / m', left - 35, top - 13)
  ctx.textAlign = 'center'
  ctx.fillText(
    km ? '东向 / km' : '世界坐标 · 东向 / m',
    left + size / 2,
    top + size + 44,
  )
}
function colorbar(ctx: Context, localMode = false) {
  const x = 562,
    y = 112,
    h = 232,
    power = localMode && mode.value !== 'transmittance' && mode.value !== 'ghi'
  for (let i = 0; i < h; i++) {
    ctx.fillStyle = `rgb(${colorRamp(1 - i / h, power).join(',')})`
    ctx.fillRect(x, y + i, 14, 1.4)
  }
  const maximum =
    mode.value === 'ghi'
      ? 1100
      : mode.value === 'mpp' || mode.value === 'working'
        ? (windowData.value?.array.module_stc_kw ?? 0.5)
        : 1
  ctx.font = '11px system-ui'
  ctx.fillStyle = '#456065'
  ctx.textAlign = 'left'
  const title = localMode
    ? ({
        transmittance: '组件透射率',
        ghi: '局部辐照度',
        mpp: '组件独立MPP',
        working: '组件工作DC',
        normalized: 'MPP / STC',
      }[mode.value] ?? '组件响应')
    : '有效透射率'
  ctx.fillText(title, x - 6, y - 18)
  for (const f of [1, 0.5, 0])
    ctx.fillText(
      fmt(
        f * (localMode ? maximum : 1),
        localMode && mode.value === 'ghi' ? 0 : 2,
      ),
      x + 21,
      y + (1 - f) * h + 4,
    )
  ctx.fillText(
    localMode
      ? mode.value === 'ghi'
        ? 'W/m²'
        : mode.value === 'mpp' || mode.value === 'working'
          ? 'kW DC'
          : '0–1'
      : '模型系数',
    x - 1,
    y + h + 25,
  )
  if (!localMode) {
    const a = (props.field.direction_degrees * Math.PI) / 180,
      dx = Math.cos(a) * 44,
      dy = -Math.sin(a) * 44,
      sy = 413
    ctx.strokeStyle = '#365e70'
    ctx.lineWidth = 1.5
    ctx.beginPath()
    ctx.moveTo(x, sy)
    ctx.lineTo(x + dx, sy + dy)
    ctx.stroke()
    ctx.beginPath()
    ctx.moveTo(x + dx, sy + dy)
    ctx.lineTo(x + dx - 9 * Math.cos(a - 0.4), sy + dy + 9 * Math.sin(a - 0.4))
    ctx.lineTo(x + dx - 9 * Math.cos(a + 0.4), sy + dy + 9 * Math.sin(a + 0.4))
    ctx.closePath()
    ctx.fill()
    ctx.fillText(`${props.field.speed_m_s} m/s`, x - 2, sy + 27)
    ctx.fillText(`${props.field.direction_degrees}° 东偏北`, x - 2, sy + 45)
  }
}

function windowAt(station: string) {
  const start =
    Math.floor(Math.min(props.time, Math.max(0, props.duration - 0.001)) / 30) *
    30
  return cache.get(`${station}:${start}`)
}
function selectStation(id: string) {
  selected.value = id
  hovered.value = null
  needsFit = true
  ensure()
  updateMaps()
}
function updateMaps() {
  if (!regionMap || !localMap) return
  const items = props.current.flatMap((r) => {
    const data = layouts.value[r.site.station_id]
    return data ? [{ site: toRaw(r.site), data }] : []
  })
  regionMap.setInventories(items)
  localMap.setInventories(items)
  const samples = new Map<string, ComponentSample | undefined>()
  for (const r of props.current) {
    const w = windowAt(r.site.station_id)
    const p = w
      ? lastAt(w.samples, props.time, (p) => sec(p.ts_event_utc_ns))
      : undefined
    samples.set(
      r.site.station_id,
      p && props.time - sec(p.ts_event_utc_ns) <= 2.5 ? p : undefined,
    )
  }
  regionMap.update(samples, 'transmittance', selected.value)
  localMap.update(samples, mode.value, selected.value, group.value)
  if (needsFit && layouts.value[selected.value]) {
    localMap.fitStation(selected.value, 350)
    needsFit = false
  }
}
const moduleTip = computed(() => {
  const hit = hovered.value
  if (!hit) return ''
  const w = windowAt(hit.station),
    id = hit.module
  const p = w
    ? lastAt(w.samples, props.time, (p) => sec(p.ts_event_utc_ns))
    : undefined
  if (!w || !p || props.time - sec(p.ts_event_utc_ns) > 2.5)
    return '当前组件记录缺测 / 过期'
  const m = w.layout.find((m) => m.module === id)!
  return `${hit.station} · M${id + 1} · S${m.string + 1} · INV${m.inverter + 1} | T ${fmt(p.transmittance[id], 3)} | GHI ${fmt(p.ghi_w_m2[id])} W/m² | 独立MPP ${fmt(p.module_mpp_kw[id], 4)} kW | 工作DC ${fmt(p.module_working_dc_kw[id], 4)} kW`
})
function camera(map: ScientificCloudMap) {
  const view = map.map.getView(),
    center = view.getCenter()!,
    size = map.map.getSize()!,
    span = view.getResolution()! * size[0]!
  return squareProjection(center[0]! - span / 2, center[1]! - span / 2, span)
}
function tick(now: number) {
  if (regionMap && localMap) {
    const time =
      clock?.playing && clock.cursorNs !== '0'
        ? Math.max(
            0,
            Number(BigInt(clock.cursorNs) - BigInt(props.origin)) / 1e9,
          )
        : props.time
    regionMap.render(time)
    localMap.render(time)
    if (now - lastDecor > 150) {
      lastDecor = now
      region.value = camera(regionMap)
      local.value = camera(localMap)
      if (regionFrame.value && localFrame.value) {
        regionCtx ??= context(regionFrame.value)
        localCtx ??= context(localFrame.value)
        base(regionCtx)
        axes(regionCtx, region.value, region.value.span >= 2000)
        colorbar(regionCtx)
        base(localCtx)
        axes(localCtx, local.value, local.value.span >= 2000)
        colorbar(localCtx, true)
      }
    }
  }
  animation = globalThis.requestAnimationFrame(tick)
}
function initialize() {
  if (!regionTarget.value || !localTarget.value || regionMap) return
  try {
    const field = toRaw(props.field)
    regionMap = new ScientificCloudMap(
      regionTarget.value,
      field,
      props.duration,
      true,
      selectStation,
      (hit) => {
        hovered.value = hit
      },
    )
    localMap = new ScientificCloudMap(
      localTarget.value,
      field,
      props.duration,
      false,
      selectStation,
      (hit) => {
        hovered.value = hit
      },
    )
    updateMaps()
    animation = globalThis.requestAnimationFrame(tick)
  } catch (cause) {
    regionMap?.dispose()
    localMap?.dispose()
    regionMap = undefined
    localMap = undefined
    error.value = cause instanceof Error ? cause.message : '地图初始化失败'
  }
}
watch(
  () => props.time,
  () => {
    ensure()
    updateMaps()
  },
)
watch([layouts, mode, group], updateMaps)
watch(selected, () => {
  error.value = ''
  hovered.value = null
  windowData.value = undefined
  ensure()
  updateMaps()
})
watch(
  () => props.runKey,
  () => {
    generation++
    for (const c of controllers) c.abort()
    controllers.clear()
    pending.clear()
    cache.clear()
    layouts.value = {}
    windowData.value = undefined
    error.value = ''
    needsFit = true
    ensure()
  },
  { immediate: true },
)
onMounted(initialize)
onBeforeUnmount(() => {
  generation++
  for (const c of controllers) c.abort()
  globalThis.cancelAnimationFrame(animation)
  regionMap?.dispose()
  localMap?.dispose()
  emit('buffering', false)
})
</script>

<template>
  <section
    class="dual-scale"
    data-testid="dual-scale"
    :data-selected="selected"
    :data-time="time"
    :data-module-count="moduleCount"
    :data-sample-time="sample?.model_elapsed_s"
    :data-component-mpp="summary?.mpp"
    :data-string-dc="summary?.dc"
    :data-inverter-ac="summary?.ac"
  >
    <div class="dual-fields">
      <figure>
        <figcaption>
          <span><b>A</b> 区域云影场 <small>10 × 10 km · Oracle</small></span
          ><span class="quiet">连续光学透射率</span>
        </figcaption>
        <div class="map-tools">
          <span>滚轮连续缩放 · 拖拽平移 · 双击定位</span>
          <button aria-label="恢复区域默认视角" @click="regionMap?.reset()">
            区域总览
          </button>
        </div>
        <div class="surface">
          <canvas ref="regionFrame" class="map-frame" aria-hidden="true" />
          <div
            ref="regionTarget"
            class="map-host regional-field"
            aria-label="区域云影交互地图"
          />
        </div>
      </figure>
      <figure>
        <figcaption>
          <span
            ><b>B</b> {{ selected }} 场站局部
            <small>组件物理响应 · Oracle</small></span
          ><select v-model="mode" aria-label="组件显示指标">
            <option value="transmittance">组件透射率</option>
            <option value="ghi">局部辐照度</option>
            <option value="normalized">归一化独立MPP</option>
            <option value="mpp">独立可用DC（MPP）</option>
            <option value="working">组串约束后工作DC</option>
          </select>
        </figcaption>
        <div class="map-tools">
          <span>同一物理场 · 独立视角</span>
          <button aria-label="恢复场站默认视角" @click="localMap?.reset()">
            适配场站
          </button>
        </div>
        <div class="surface">
          <canvas ref="localFrame" class="map-frame" aria-hidden="true" />
          <div
            ref="localTarget"
            class="map-host local-field"
            aria-label="场站组件交互地图"
          />
        </div>
      </figure>
    </div>
    <div class="local-strip">
      <div class="station-select" aria-label="选中场站">
        <button
          v-for="r in current"
          :key="r.site.station_id"
          :aria-pressed="selected === r.site.station_id"
          :aria-label="`选择场站 ${r.site.station_id}`"
          @click="selectStation(r.site.station_id)"
        >
          {{ r.site.station_id }}
        </button>
      </div>
      <span
        >{{ moduleCount }} 块 · {{ windowData?.array.strings ?? '—' }} 组串 ·
        {{ sample?.inverter_dc_kw.length ?? '—' }} 逆变器</span
      >
      <span
        >局部可见范围 {{ local.span.toFixed(2) }} ×
        {{ local.span.toFixed(2) }} m</span
      >
      <span class="record-state">{{
        error
          ? '读取失败'
          : loading
            ? '预载组件记录…'
            : sample
              ? `物理采样 t=${sample.model_elapsed_s.toFixed(2)} s`
              : '当前记录缺测 / 过期'
      }}</span>
    </div>
    <p v-if="error" class="local-error">
      {{ error }}
      <button @click="retry">重试</button>
    </p>
    <div class="physical-chain">
      <span
        >组件独立MPP <b>{{ fmt(summary?.mpp) }} <small>kW DC</small></b></span
      ><i>→</i>
      <span
        >组串工作 <b>{{ fmt(summary?.dc) }} <small>kW DC</small></b></span
      ><i>→</i>
      <span
        >逆变器可用 <b>{{ fmt(summary?.ac) }} <small>kW AC</small></b></span
      ><i>→</i>
      <span
        >站点实际 <b>{{ fmt(site?.p) }} <small>kW AC</small></b></span
      >
      <span class="status"
        >目标 {{ fmt(site?.target) }} kW · {{ limit }} · 通信{{
          site?.state ?? '未知'
        }}</span
      >
    </div>
    <p class="local-note">
      {{
        moduleTip ||
        `区域与局部共用 t=${time.toFixed(2)} s；区域站点符号放大显示，中心为配置坐标。组件颜色读取RTU原始计算记录，灰色表示缺测。布局为参与仿真的工程假设；站点实际AC沿用上方选定的M2 / Oracle来源。`
      }}
    </p>
    <details class="aggregation">
      <summary>组串 / 逆变器聚合与模型边界</summary>
      <label
        >分区
        <select v-model="group" aria-label="组件分区层级">
          <option value="inverter">逆变器</option>
          <option value="string">组串</option>
        </select></label
      >
      <div class="group-values">
        <span v-for="g in groups" :key="g.name"
          ><b>{{ g.name }}</b> DC {{ fmt(g.dc) }} kW
          <template v-if="g.ac != null">
            · 可用AC {{ fmt(g.ac) }} kW</template
          ></span
        >
      </div>
      <p>
        局部采样来自同一区域云场。组件以PVWatts计算独立MPP；串联工作点采用最小电流约束，每串理想独立MPPT，无旁路二极管与详细I–V扫描。损失和限幅进入实际RTU模型，组件工作DC不等于实际交流输出。
      </p>
    </details>
  </section>
</template>

<style scoped>
.dual-scale {
  color: #36545e;
}
.dual-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}
.dual-fields figure {
  margin: 0;
  min-width: 0;
}
.dual-fields figcaption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 39px;
  border-bottom: 1px solid #dbe4e1;
  font-size: 13px;
}
.dual-fields figcaption b {
  font-size: 11px;
  margin-right: 8px;
  background: #e9efed;
  padding: 3px 5px;
}
.dual-fields small,
.quiet {
  color: #7a8c8e;
  font-size: 11px;
}
.surface {
  position: relative;
  touch-action: none;
  user-select: none;
  cursor: grab;
}
.surface:active {
  cursor: grabbing;
}
.map-tools {
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-height: 35px;
  gap: 8px;
  font-size: 10px;
  color: #7a8c8e;
}
.map-tools button {
  cursor: pointer;
  font: inherit;
  color: #425f68;
  background: #fafcf9;
  border: 1px solid #d6e1dd;
  border-radius: 3px;
  padding: 4px 7px;
}
.surface > canvas {
  display: block;
  width: 100%;
  height: auto;
  aspect-ratio: 650/552;
}
.map-host {
  position: absolute;
  left: 9.8461538%;
  top: 5.7971014%;
  width: 70.7692308%;
  height: 83.3333333%;
  border: 1px solid #91a3a2;
  box-sizing: border-box;
  overflow: hidden;
}
.map-host :deep(.ol-scale-line) {
  background: #fbfcfae8;
  left: 10px;
  bottom: 10px;
}
.map-host :deep(.ol-scale-line-inner) {
  border-color: #365967;
  color: #365967;
  font: 10px system-ui;
}
.map-frame {
  pointer-events: none;
}

.region-hit {
  position: absolute;
  cursor: pointer;
  border: 0;
  background: transparent;
  border-radius: 2px;
}
.region-hit:hover,
.region-hit:focus-visible {
  outline: 2px solid #ad7444;
  background: #fff2;
}
.dual-scale select {
  font: inherit;
  font-size: 11px;
  color: #425f68;
  background: #fafcf9;
  border: 1px solid #d6e1dd;
  padding: 4px;
  border-radius: 3px;
}
.local-strip {
  display: flex;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
  font-size: 11px;
  border-top: 1px solid #e1e7e2;
  padding-top: 10px;
}
.station-select {
  display: flex;
  gap: 4px;
}
.station-select button {
  padding: 4px 10px;
  border: 1px solid #d3dfdb;
  background: #fbfcfa;
  color: #557178;
  font-size: 11px;
  border-radius: 3px;
  cursor: pointer;
}
.station-select button[aria-pressed='true'] {
  background: #e6efed;
  border-color: #649088;
  color: #2d6058;
}
.record-state {
  margin-left: auto;
  color: #7d8b87;
}
.physical-chain {
  display: flex;
  gap: 14px;
  align-items: center;
  flex-wrap: wrap;
  padding: 13px 0 8px;
  font-size: 11px;
}
.physical-chain > span:not(.status) {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.physical-chain b {
  font-size: 18px;
  font-weight: 550;
  font-variant-numeric: tabular-nums;
  color: #2e525c;
}
.physical-chain small {
  font-size: 10px;
  font-weight: 400;
  color: #75898d;
}
.physical-chain i {
  font-style: normal;
  color: #a4b7b2;
}
.physical-chain .status {
  margin-left: auto;
  color: #607a80;
}
.local-note {
  font-size: 11px;
  min-height: 30px;
  margin: 4px 0 10px;
  color: #7a8b8a;
  line-height: 1.6;
}
.local-error {
  font-size: 12px;
  color: #a95943;
}
.aggregation {
  font-size: 11px;
  color: #73878a;
  border-top: 1px solid #e3eae7;
  padding: 8px 0;
}
.aggregation summary {
  cursor: pointer;
}
.aggregation label {
  display: block;
  margin: 10px 0;
}
.group-values {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 5px;
}
.group-values > span {
  padding: 5px;
  background: #f1f5f1;
}
.aggregation p {
  line-height: 1.7;
}
.status {
  font-variant-numeric: tabular-nums;
}
@media (max-width: 1000px) {
  .dual-fields {
    grid-template-columns: 1fr;
  }
  .record-state {
    margin-left: 0;
  }
  .physical-chain .status {
    width: 100%;
    margin: 0;
  }
  .dual-fields figcaption {
    font-size: 12px;
  }
}
@media (prefers-reduced-motion: reduce) {
  * {
    scroll-behavior: auto;
  }
}
</style>
