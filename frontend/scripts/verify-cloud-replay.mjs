import { chromium, expect } from '@playwright/test'
import { mkdir, writeFile, copyFile } from 'node:fs/promises'
import {
  cloudTransmission,
  colorRamp,
  fieldProjection,
  FIELD,
} from '../src/cloudGeometry.ts'
const run = 'd7e1c9351466020f'
const url = `http://127.0.0.1:5173/?run=${run}&cloud=1&at_s=22`
const output =
  process.env.PVCOMM_CLOUD_EVIDENCE ?? 'test-results/cloud-scientific'
await mkdir(output, { recursive: true })
const browser = await chromium.launch()
const context = await browser.newContext({
  viewport: { width: 1660, height: 1220 },
  recordVideo: { dir: output, size: { width: 1660, height: 1220 } },
})
const page = await context.newPage()
const errors = [],
  requests = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => {
  if (r.url().includes('/api/')) requests.push(r.url())
})
await page.addInitScript(() => {
  globalThis.__paintTimes = []
  const draw = CanvasRenderingContext2D.prototype.drawImage
  CanvasRenderingContext2D.prototype.drawImage = function (...args) {
    if (this.canvas.classList.contains('scalar-field'))
      globalThis.__paintTimes.push(performance.now())
    return draw.apply(this, args)
  }
})
try {
  await page.goto(url)
  const panel = page.getByTestId('cloud-replay')
  await expect(panel).toHaveAttribute('data-buffering', 'false')
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  const data = await (
    await page.request.get(
      `http://127.0.0.1:5173/api/diagnostics/runs/${run}/cloud/window?start_s=0`,
    )
  ).json()
  const meta = await (
    await page.request.get(`http://127.0.0.1:5173/api/runs/${run}/snapshot`)
  ).json()
  const origin = BigInt(data.scene_start_utc_ns)
  const sites = meta.stations
  const map = fieldProjection(sites)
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
    await expect(panel).toHaveAttribute('data-buffering', 'false')
    await page.evaluate(
      () =>
        new Promise((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(resolve)),
        ),
    )
  }
  const cases = []
  await page.evaluate(() => {
    const panel = document.querySelector('[data-testid=cloud-replay]')
    globalThis.__nodes = [
      panel,
      ...panel.querySelectorAll('canvas'),
      panel.querySelector('.cloud-chart').getAttribute('_echarts_instance_'),
    ]
  })
  for (const t of [20, 45, 54, 63, 90]) {
    await seek(t)
    const ns = (origin + BigInt(t * 1e9)).toString()
    const m2 = await (
      await page.request.get(
        `http://127.0.0.1:5173/api/runs/${run}/snapshot?at_ns=${ns}`,
      )
    ).json()
    expect(JSON.stringify(m2)).not.toContain('optical_transmittance')
    const actual = []
    for (const s of sites) {
      const element = panel.locator(`[data-cloud-station=${s.station_id}]`)
      await expect(element).toHaveAttribute('data-x-m', String(s.x_m))
      await expect(element).toHaveAttribute('data-y-m', String(s.y_m))
      await expect(element).toHaveAttribute(
        'data-capacity',
        String(s.capacity_kw),
      )
      const rows = data.stations.find((r) => r.station_id === s.station_id)
      const physical = rows.physical
        .filter((p) => BigInt(p.ts_event_utc_ns) <= BigInt(ns))
        .at(-1)
      const fraction = physical.source_weather_ts.match(/\.(\d+)/)?.[1] ?? ''
      const modelTime =
        (Date.parse(physical.source_weather_ts) -
          Date.parse(rows.source_start)) /
          1000 +
        Number(fraction.padEnd(6, '0').slice(3, 6)) / 1e6
      const exact = cloudTransmission(rows.layer, s.x_m, s.y_m, modelTime)
      expect(exact).toBeCloseTo(physical.optical_transmittance, 6)
      const observed = m2.stations.find((r) => r.station_id === s.station_id)
      const power = observed.measurements
        .find((r) => r.ioa === 1001)
        .points.at(-1)
      const p = Number(await element.getAttribute('data-power'))
      expect(p).toBe(power.value)
      actual.push({
        id: s.station_id,
        m2_kw: p,
        ghi: Number(await element.getAttribute('data-ghi')),
        physical_kw: physical.p_actual_kw,
        physical_transmission: physical.optical_transmittance,
        model_transmission: exact,
      })
      // Raster color at the station center must agree with the unaltered scalar model.
      const rgba = await panel
        .locator('.scalar-field')
        .evaluate(
          (canvas, point) =>
            Array.from(
              canvas
                .getContext('2d')
                .getImageData(
                  Math.round(point.x * 2),
                  Math.round(point.y * 2),
                  1,
                  1,
                ).data,
            ),
          { x: map.x(s.x_m), y: map.y(s.y_m) },
        )
      const expected = colorRamp(cloudTransmission(rows.layer, s.x_m, s.y_m, t))
      for (let i = 0; i < 3; i++)
        expect(Math.abs(rgba[i] - expected[i])).toBeLessThan(4)
    }
    const ranges = await panel
      .locator('.field-surface > canvas')
      .evaluateAll((nodes) =>
        nodes.map((n) => n.getAttribute('data-map-range')),
      )
    expect(ranges[0]).toBe(ranges[1])
    expect(
      Number(
        (await panel.getByTestId('cloud-total').innerText())
          .replace('kW', '')
          .trim(),
      ),
    ).toBeCloseTo(
      actual.reduce((sum, s) => sum + s.m2_kw, 0),
      2,
    )
    await panel.screenshot({ path: `${output}/cloud-${t}s.png` })
    cases.push({ t, stations: actual })
  }
  expect(cases[0].stations[0].ghi).toBeGreaterThan(cases[1].stations[0].ghi * 2)
  expect(cases[0].stations[1].ghi).toBeGreaterThan(cases[2].stations[1].ghi * 2)
  expect(cases[0].stations[2].ghi).toBeGreaterThan(cases[3].stations[2].ghi * 2)
  await panel
    .getByRole('combobox', { name: '空间出力数据来源' })
    .selectOption('Oracle')
  await seek(54)
  for (const s of data.stations) {
    const last = s.physical
      .filter((p) => BigInt(p.ts_event_utc_ns) <= origin + 54000000000n)
      .at(-1)
    await expect(
      panel.locator(`[data-cloud-station=${s.station_id}]`),
    ).toHaveAttribute('data-power', String(last.p_actual_kw))
  }
  await panel
    .getByRole('combobox', { name: '空间出力指标' })
    .selectOption('available')
  await panel.getByRole('button', { name: '三站辐照度', exact: true }).click()
  const chart = panel.locator('.cloud-chart canvas')
  const box = await chart.boundingBox()
  await chart.click({ position: { x: 64 + (box.width - 102) / 2, y: 110 } })
  await expect
    .poll(async () => Number(await panel.getAttribute('data-scene-time')))
    .toBeGreaterThan(55)
  await expect
    .poll(async () => Number(await panel.getAttribute('data-scene-time')))
    .toBeLessThan(65)
  await panel
    .getByRole('combobox', { name: '空间出力指标' })
    .selectOption('normalized')
  await panel
    .getByRole('combobox', { name: '空间出力数据来源' })
    .selectOption('M2')
  await panel.getByRole('button', { name: '合计有功', exact: true }).click()
  await panel.getByRole('combobox', { name: '云影回放速度' }).selectOption('5')
  await seek(20)
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  const beforeRequests = requests.length
  const stats = await page.evaluate(() => ({
    paintIndex: globalThis.__paintTimes.length,
    scroll: document.querySelector('.content-scroll-viewport').scrollTop,
    height: document
      .querySelector('[data-testid=cloud-replay]')
      .getBoundingClientRect().height,
  }))
  await panel.getByRole('button', { name: '播放云影回放' }).click()
  await expect
    .poll(async () => Number(await panel.getAttribute('data-scene-time')), {
      timeout: 35000,
    })
    .toBeGreaterThan(90)
  await panel.getByRole('button', { name: '暂停云影回放' }).click()
  const performance = await page.evaluate((start) => {
    const times = globalThis.__paintTimes.slice(start.paintIndex)
    const gaps = times
      .slice(1)
      .map((t, i) => t - times[i])
      .sort((a, b) => a - b)
    const panel = document.querySelector('[data-testid=cloud-replay]')
    return {
      frames: times.length,
      fps: ((times.length - 1) * 1000) / (times.at(-1) - times[0]),
      p95_ms: gaps[Math.floor(gaps.length * 0.95)],
      sameNodes: globalThis.__nodes.slice(0, -1).every((n) => n.isConnected),
      chartId: panel
        .querySelector('.cloud-chart')
        .getAttribute('_echarts_instance_'),
      originalChartId: globalThis.__nodes.at(-1),
      scrollDelta:
        document.querySelector('.content-scroll-viewport').scrollTop -
        start.scroll,
      heightDelta: panel.getBoundingClientRect().height - start.height,
    }
  }, stats)
  expect(performance.fps).toBeGreaterThan(18)
  expect(performance.sameNodes).toBe(true)
  expect(performance.chartId).toBe(performance.originalChartId)
  expect(performance.scrollDelta).toBe(0)
  expect(performance.heightDelta).toBe(0)
  const playbackRequests = requests.slice(beforeRequests)
  expect(
    playbackRequests.filter((u) => u.includes('/snapshot')).length,
  ).toBeLessThanOrEqual(2)
  expect(
    playbackRequests.filter((u) => u.includes('/cloud/window')).length,
  ).toBeLessThanOrEqual(1)
  // Rapid seeks across cache boundaries must settle on the last target without stale overwrite.
  await seek(120.1)
  await seek(30)
  await seek(63)
  await panel.getByRole('button', { name: /^PV02 53/ }).click()
  await expect
    .poll(async () => Number(await panel.getAttribute('data-scene-time')))
    .toBeCloseTo(53.660254, 3)
  await page.setViewportSize({ width: 390, height: 844 })
  await panel
    .locator('.science-heading')
    .evaluate((el) => el.scrollIntoView({ block: 'start' }))
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true)
  await page.screenshot({ path: `${output}/cloud-mobile.png` })
  expect(errors).toEqual([])
  const result = {
    passed: true,
    cases,
    performance,
    playbackRequests,
    allRequests: requests.length,
    errors,
  }
  await writeFile(
    `${output}/verification.json`,
    JSON.stringify(result, null, 2),
  )
  globalThis.console.log(JSON.stringify(result))
} finally {
  const video = page.video()
  await context.close()
  if (video)
    await copyFile(await video.path(), `${output}/cloud-continuous-replay.webm`)
  await browser.close()
}
