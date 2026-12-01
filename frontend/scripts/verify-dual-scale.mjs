// Real browser acceptance against the completed isolated component trial.
// No mocked routes, generated measurements, or altered replay responses.
import { chromium, expect } from '@playwright/test'
import { mkdir, writeFile, copyFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { registerHooks } from 'node:module'

// The app uses Vite's extensionless TS imports; resolve this one dependency
// when the same geometry is executed directly by Node's native TS loader.
registerHooks({
  resolve(specifier, context, nextResolve) {
    return nextResolve(
      specifier === './cloudGeometry' ? './cloudGeometry.ts' : specifier,
      context,
    )
  },
})
const { fieldTransmission } = await import('../src/dualScaleGeometry.ts')
const { FIELD, colorRamp } = await import('../src/cloudGeometry.ts')

const run = createHash('sha256')
  .update(
    process.env.PVCOMM_DUAL_RUN_ID ?? 'trial_correlated_cloud_20261130_02',
  )
  .digest('hex')
  .slice(0, 16)
const base = 'http://127.0.0.1:5173'
const url = `${base}/?run=${run}&cloud=1&at_s=125`
const output = process.env.PVCOMM_DUAL_EVIDENCE ?? 'test-results/dual-scale'
await mkdir(output, { recursive: true })
const browser = await chromium.launch()
const context = await browser.newContext({
  viewport: { width: 1800, height: 1580 },
})
const page = await context.newPage()
const errors = [],
  requests = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => {
  if (r.url().includes('/api/')) requests.push(r.url())
})
await page.addInitScript(() => {
  globalThis.__fieldFrames = []
  const original = CanvasRenderingContext2D.prototype.drawImage
  CanvasRenderingContext2D.prototype.drawImage = function (...args) {
    if (this.canvas.classList.contains('regional-field'))
      globalThis.__fieldFrames.push(performance.now())
    return original.apply(this, args)
  }
})
const response = await page.request.get(
  `${base}/api/diagnostics/runs/${run}/cloud/overview`,
)
expect(response.status()).toBe(200)
const overview = await response.json()
expect(overview.duration_s).toBeGreaterThanOrEqual(1799)
const meta = await (
  await page.request.get(`${base}/api/runs/${run}/snapshot`)
).json()
const origin = BigInt(overview.scene_start_utc_ns),
  field = overview.field
expect(field.model).toBe(
  process.env.PVCOMM_CLOUD_MODEL ?? 'frozen_correlated_optical_depth_v2',
)
expect(meta.stations.map((s) => [s.x_m, s.y_m])).toEqual([
  [-3000, -1800],
  [200, -400],
  [2800, 2400],
])
const panel = page.getByTestId('cloud-replay'),
  dual = page.getByTestId('dual-scale')
async function ready() {
  await expect(dual).toBeVisible()
  await expect(panel).toHaveAttribute('data-buffering', 'false')
  await expect(dual).toHaveAttribute('data-component-mpp', /\d/)
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  )
}
async function seek(t) {
  await panel
    .getByRole('slider', { name: '云影仿真时间' })
    .evaluate((el, value) => {
      el.value = String(value)
      el.dispatchEvent(new Event('input', { bubbles: true }))
    }, t)
  await expect
    .poll(async () => Number(await panel.getAttribute('data-scene-time')))
    .toBeCloseTo(t, 4)
  await ready()
}
const phases = []
try {
  const initialWindow = page.waitForResponse(
    (r) => r.url().includes('/cloud/window?') && r.ok(),
  )
  await page.goto(url)
  await initialWindow
  await ready()
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  await page.evaluate(() => {
    const p = document.querySelector('[data-testid=cloud-replay]')
    globalThis.__originalNodes = [
      p,
      p.querySelector('.regional-field'),
      p.querySelector('.local-field'),
      p.querySelector('.cloud-chart'),
    ]
    globalThis.__chartID = p
      .querySelector('.cloud-chart')
      .getAttribute('_echarts_instance_')
  })
  const inventory = { PV01: 72, PV02: 240, PV03: 720 }
  for (const [t, station] of [
    [60, 'PV01'],
    [260, 'PV01'],
    [690, 'PV02'],
    [1530, 'PV03'],
    [1790, 'PV03'],
  ]) {
    await seek(t)
    const before = Number(await dual.getAttribute('data-time'))
    await dual
      .getByRole('button', { name: `选择场站 ${station}`, exact: true })
      .click()
    await ready()
    await expect(dual).toHaveAttribute('data-selected', station)
    await expect(dual).toHaveAttribute(
      'data-module-count',
      String(inventory[station]),
    )
    expect(Number(await dual.getAttribute('data-time'))).toBeCloseTo(before, 4)
    const ns = (origin + BigInt(Math.round(t * 1e9))).toString()
    const m2 = await (
      await page.request.get(`${base}/api/runs/${run}/snapshot?at_ns=${ns}`)
    ).json()
    let total = 0
    for (const s of m2.stations) {
      const hit = dual.locator(`[data-cloud-station="${s.station_id}"]`)
      const p = s.measurements.find((m) => m.ioa === 1001).points.at(-1)?.value
      const ghi = s.measurements
        .find((m) => m.ioa === 1005)
        .points.at(-1)?.value
      expect(Number(await hit.getAttribute('data-power'))).toBe(p)
      expect(Number(await hit.getAttribute('data-ghi'))).toBe(ghi)
      total += p
    }
    expect(
      Number(
        (await panel.getByTestId('cloud-total').innerText()).split(' ')[0],
      ),
    ).toBeCloseTo(total, 1)
    const segment = await (
      await page.request.get(
        `${base}/api/diagnostics/runs/${run}/cloud/components?station=${station}&start_s=${Math.floor(t / 30) * 30}`,
      )
    ).json()
    const sample = segment.samples
      .filter((s) => BigInt(s.ts_event_utc_ns) <= BigInt(ns))
      .at(-1)
    const site = meta.stations.find((s) => s.station_id === station)
    expect(sample).toBeTruthy()
    for (const m of segment.layout) {
      expect(sample.transmittance[m.module]).toBeCloseTo(
        fieldTransmission(
          field,
          site.x_m + m.x_m,
          site.y_m + m.y_m,
          sample.model_elapsed_s,
        ),
        11,
      )
    }
    const mpp = sample.module_mpp_kw.reduce((a, b) => a + b, 0),
      dc = sample.string_working_dc_kw.reduce((a, b) => a + b, 0),
      ac = sample.inverter_available_ac_kw.reduce((a, b) => a + b, 0)
    expect(Number(await dual.getAttribute('data-component-mpp'))).toBeCloseTo(
      mpp,
      9,
    )
    expect(Number(await dual.getAttribute('data-string-dc'))).toBeCloseTo(dc, 9)
    expect(Number(await dual.getAttribute('data-inverter-ac'))).toBeCloseTo(
      ac,
      9,
    )
    expect(dc).toBeLessThanOrEqual(mpp + 1e-8)
    // Read actual rendered pixels, away from axes, symbols and annotations.
    // This catches a correctly labelled model rendered with a stale texture.
    const probes = await dual.locator('.regional-field').evaluate(
      (canvas, { FIELD, sites }) => {
        const ratio = canvas.width / FIELD.width,
          ctx = canvas.getContext('2d'),
          samples = []
        for (const x of [-4600, -3700, -2200, -600, 400, 1800, 3600, 4600])
          for (const y of [-4400, -3600, -2200, -600, 400, 1800, 3600, 4400]) {
            if (x > 2500 && y > 2000) continue // propagation arrow
            if (x < -1500 && y < -3500) continue // scale bar
            if (
              sites.some(
                (s) => Math.abs(x - s.x_m) < 1200 && Math.abs(y - s.y_m) < 1000,
              )
            )
              continue
            const px = Math.floor(
                (FIELD.left + ((x + 5000) / 10000) * FIELD.size) * ratio,
              ),
              py = Math.floor(
                (FIELD.top + ((5000 - y) / 10000) * FIELD.size) * ratio,
              )
            samples.push({
              x:
                (((px + 0.5) / ratio - FIELD.left) / FIELD.size) * 10000 - 5000,
              y: 5000 - (((py + 0.5) / ratio - FIELD.top) / FIELD.size) * 10000,
              rgb: Array.from(ctx.getImageData(px, py, 1, 1).data).slice(0, 3),
            })
          }
        return samples
      },
      { FIELD, sites: meta.stations },
    )
    expect(probes.length).toBeGreaterThan(20)
    const rasterError = Math.max(
      ...probes.flatMap((p) => {
        const expected = colorRamp(fieldTransmission(field, p.x, p.y, t))
        return expected.map((v, i) => Math.abs(v - p.rgb[i]))
      }),
    )
    // 25 m grid filtering and integer colour rounding, in 8-bit channels.
    expect(rasterError).toBeLessThanOrEqual(6)
    await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
    await page.screenshot({ path: `${output}/dual-${t}s-${station}.png` })
    await dual
      .locator('.regional-field')
      .screenshot({ path: `${output}/region-${t}s.png` })
    phases.push({
      t,
      station,
      module_count: segment.layout.length,
      m2_total_kw: total,
      module_mpp_kw: mpp,
      string_dc_kw: dc,
      inverter_available_ac_kw: ac,
      transmittance_min: Math.min(...sample.transmittance),
      transmittance_max: Math.max(...sample.transmittance),
      raster_max_channel_error: rasterError,
    })
  }
  for (const station of ['PV01', 'PV02', 'PV03']) {
    await dual
      .getByRole('button', { name: `选择场站 ${station}`, exact: true })
      .click()
    await ready()
    expect(Number(await dual.getAttribute('data-module-count'))).toBe(
      inventory[station],
    )
  }
  for (const mode of ['normalized', 'mpp', 'working', 'ghi', 'transmittance'])
    await dual
      .getByRole('combobox', { name: '组件显示指标' })
      .selectOption(mode)
  for (const label of [
    '三站实际功率',
    '三站辐照度',
    '可用功率',
    '归一化出力',
    '合计有功',
  ])
    await panel.getByRole('button', { name: label, exact: true }).click()
  await panel
    .getByRole('combobox', { name: '空间出力数据来源' })
    .selectOption('Oracle')
  await seek(600)
  await panel
    .getByRole('combobox', { name: '空间出力数据来源' })
    .selectOption('M2')
  const box = await panel.locator('.cloud-chart').boundingBox()
  const from = box.x + 64 + (box.width - 102) * 0.25,
    to = box.x + 64 + (box.width - 102) * 0.4
  await page.mouse.move(from, box.y + 110)
  await page.mouse.down()
  await page.mouse.move(to, box.y + 110, { steps: 8 })
  await page.mouse.up()
  await ready()
  expect(Number(await panel.getAttribute('data-scene-time'))).toBeCloseTo(
    overview.end_s * 0.4,
    0,
  )
  // Stress stale request ordering with three seeks and an immediate station switch.
  await panel.getByRole('slider', { name: '云影仿真时间' }).evaluate((el) => {
    for (const t of [1200, 119, 125]) {
      el.value = String(t)
      el.dispatchEvent(new Event('input', { bubbles: true }))
    }
  })
  await dual.getByRole('button', { name: '选择场站 PV02', exact: true }).click()
  await ready()
  await expect(dual).toHaveAttribute('data-selected', 'PV02')
  expect(Number(await panel.getAttribute('data-scene-time'))).toBeCloseTo(
    125,
    4,
  )
  await seek(120)
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  const before = await page.evaluate(() => {
    const node = document.querySelector('[data-testid=cloud-replay]')
    return {
      scroll: document.querySelector('main').parentElement.scrollTop,
      height: node.getBoundingClientRect().height,
    }
  })
  const requestStart = requests.length
  await page.evaluate(() => {
    globalThis.__fieldFrames = []
  })
  await panel.getByRole('combobox', { name: '云影回放速度' }).selectOption('10')
  await panel.getByRole('button', { name: '播放云影回放', exact: true }).click()
  await expect
    .poll(async () => Number(await panel.getAttribute('data-scene-time')), {
      timeout: 20000,
    })
    .toBeGreaterThan(235)
  await panel.getByRole('button', { name: '暂停云影回放', exact: true }).click()
  const stability = await page.evaluate(() => {
    const p = document.querySelector('[data-testid=cloud-replay]'),
      nodes = [
        p,
        p.querySelector('.regional-field'),
        p.querySelector('.local-field'),
        p.querySelector('.cloud-chart'),
      ],
      times = globalThis.__fieldFrames
    const gaps = times
      .slice(1)
      .map((t, i) => t - times[i])
      .sort((a, b) => a - b)
    return {
      sameNodes: nodes.every((n, i) => n === globalThis.__originalNodes[i]),
      sameChart:
        p.querySelector('.cloud-chart').getAttribute('_echarts_instance_') ===
        globalThis.__chartID,
      scroll: document.querySelector('main').parentElement.scrollTop,
      height: p.getBoundingClientRect().height,
      frames: times.length,
      fps: (times.length / (times.at(-1) - times[0])) * 1000,
      p95GapMs: gaps[Math.floor(gaps.length * 0.95)],
    }
  })
  expect(stability.sameNodes && stability.sameChart).toBe(true)
  expect(Math.abs(stability.scroll - before.scroll)).toBeLessThanOrEqual(1)
  expect(Math.abs(stability.height - before.height)).toBeLessThanOrEqual(1)
  expect(stability.fps).toBeGreaterThan(18)
  const playbackRequests = requests.slice(requestStart)
  expect(
    playbackRequests.filter((u) => u.includes('/snapshot')).length,
  ).toBeLessThanOrEqual(3)
  expect(
    playbackRequests.filter((u) => u.includes('/components?')).length,
  ).toBeLessThanOrEqual(6)
  await page.setViewportSize({ width: 390, height: 844 })
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true)
  await page.screenshot({ path: `${output}/dual-mobile.png` })
  expect(errors).toEqual([])
  await writeFile(
    `${output}/verification.json`,
    JSON.stringify(
      {
        url,
        run,
        phases,
        stability,
        scrollDelta: stability.scroll - before.scroll,
        heightDelta: stability.height - before.height,
        playbackRequests,
        allRequests: requests.length,
        pageErrors: errors,
      },
      null,
      2,
    ),
  )
  console.log(
    JSON.stringify({
      run,
      phases: phases.length,
      stability,
      playbackRequests: playbackRequests.length,
      pageErrors: errors,
    }),
  )
} finally {
  await context.close()
}

// A separate clean recording: real continuous playback only, with one station switch.
const recording = await browser.newContext({
  viewport: { width: 1800, height: 1580 },
  recordVideo: { dir: output, size: { width: 1800, height: 1580 } },
})
const movie = await recording.newPage()
const recordingWindow = movie.waitForResponse(
  (r) => r.url().includes('/cloud/window?') && r.ok(),
)
await movie.goto(url)
await recordingWindow
const panel2 = movie.getByTestId('cloud-replay')
await expect(movie.getByTestId('dual-scale')).toBeVisible()
await expect(panel2).toHaveAttribute('data-buffering', 'false')
await panel2.evaluate((el) => el.scrollIntoView({ block: 'start' }))
await panel2.getByRole('combobox', { name: '云影回放速度' }).selectOption('10')
await panel2.getByRole('button', { name: '播放云影回放', exact: true }).click()
await expect
  .poll(async () => Number(await panel2.getAttribute('data-scene-time')), {
    timeout: 20000,
  })
  .toBeGreaterThan(190)
await movie.getByRole('button', { name: '选择场站 PV03', exact: true }).click()
await expect
  .poll(async () => Number(await panel2.getAttribute('data-scene-time')), {
    timeout: 20000,
  })
  .toBeGreaterThan(270)
await panel2.getByRole('button', { name: '暂停云影回放', exact: true }).click()
const video = movie.video()
await recording.close()
await copyFile(await video.path(), `${output}/dual-scale-continuous.webm`)
await browser.close()
