// Browser/DevTools acceptance against the original completed 30-minute trial.
// No mocked routes, generated telemetry, or replacement physical data.
import { chromium, expect } from '@playwright/test'
import { mkdir, writeFile, rename } from 'node:fs/promises'
import { registerHooks } from 'node:module'
import process from 'node:process'
import console from 'node:console'
registerHooks({
  resolve(s, c, next) {
    return next(s === './cloudGeometry' ? './cloudGeometry.ts' : s, c)
  },
})
const { fieldTransmission } = await import('../src/dualScaleGeometry.ts')
const { colorRamp } = await import('../src/cloudGeometry.ts')
const output = process.env.PVCOMM_OL_EVIDENCE ?? 'test-results/openlayers'
const recording = process.env.PVCOMM_OL_VIDEO === '1'
await mkdir(output, { recursive: true })
const url = 'http://127.0.0.1:5173/?run=b8e652885b99757f&cloud=1&at_s=262'
const browser = await chromium.launch()
const context = await browser.newContext({
  viewport: { width: 1800, height: 1500 },
  ...(recording
    ? { recordVideo: { dir: output, size: { width: 1440, height: 1200 } } }
    : {}),
})
const page = await context.newPage()
const cdp = await context.newCDPSession(page),
  browserCdp = await browser.newBrowserCDPSession()
const errors = [],
  requests = [],
  externalRequests = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => {
  if (r.url().includes('/api/')) requests.push(r.url())
  if (
    !r.url().startsWith('http://127.0.0.1:5173') &&
    !r.url().startsWith('data:')
  )
    externalRequests.push(r.url())
})
await page.addInitScript(() => {
  globalThis.__times = []
  globalThis.__longTasks = []
  globalThis.__published = []
  globalThis.__buffered = []
  new globalThis.PerformanceObserver((list) =>
    globalThis.__longTasks.push(
      ...list
        .getEntries()
        .map((e) => ({ start: e.startTime, duration: e.duration })),
    ),
  ).observe({ type: 'longtask', buffered: true })
  const tick = (now) => {
    globalThis.__times.push(now)
    globalThis.requestAnimationFrame(tick)
  }
  globalThis.requestAnimationFrame(tick)
})
const panel = page.getByTestId('cloud-replay'),
  dual = page.getByTestId('dual-scale')
const left = dual.locator('.regional-field'),
  right = dual.locator('.local-field')
const stats = async () =>
  page
    .locator('.map-host')
    .evaluateAll((nodes) => nodes.map((n) => n.__pvcommMap.diagnostics()))
const camera = (node) =>
  node.evaluate((n) => {
    const v = n.__pvcommMap.map.getView()
    return {
      center: v.getCenter(),
      resolution: v.getResolution(),
      zoom: v.getZoom(),
    }
  })
const time = async () => Number(await panel.getAttribute('data-scene-time'))
const settle = async (node) =>
  expect
    .poll(() =>
      node.evaluate((n) => n.__pvcommMap.map.getView().getAnimating()),
    )
    .toBe(false)
async function zoom(node, delta, fx = 0.4, fy = 0.46) {
  const box = await node.locator('.ol-viewport').boundingBox(),
    x = Math.round(box.x + box.width * fx),
    y = Math.round(box.y + box.height * fy)
  const actual = { clientX: x, clientY: y }
  const before = await node.evaluate(
    (n, event) => n.__pvcommMap.map.getEventCoordinate(event),
    actual,
  )
  const original = (await camera(node)).resolution
  await page.mouse.move(x, y)
  await page.mouse.wheel(0, delta)
  await expect
    .poll(async () => (await camera(node)).resolution)
    .not.toBe(original)
  await settle(node)
  const after = await node.evaluate(
    (n, event) => n.__pvcommMap.map.getEventCoordinate(event),
    actual,
  )
  expect(after[0]).toBeCloseTo(before[0], 3)
  expect(after[1]).toBeCloseTo(before[1], 3)
}
async function pan(node, dx, dy) {
  const box = await node.locator('.ol-viewport').boundingBox(),
    x = Math.round(box.x + box.width * 0.47),
    y = Math.round(box.y + box.height * 0.48)
  const before = await camera(node)
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x + dx, y + dy, { steps: 12 })
  await page.mouse.up()
  await expect
    .poll(async () => (await camera(node)).center)
    .not.toEqual(before.center)
}
async function choose(station) {
  await dual
    .getByRole('button', { name: `选择场站 ${station}`, exact: true })
    .click()
  await expect(dual).toHaveAttribute('data-selected', station)
  await settle(right)
}
const report = { url, recording, phases: [], pageErrors: errors }
try {
  await page.goto(url)
  await expect(dual).toHaveAttribute('data-component-mpp', /\d/, {
    timeout: 60000,
  })
  await expect
    .poll(async () => (await stats()).map((s) => s.modules))
    .toEqual([1032, 1032])
  await settle(right)
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  const initialLeft = await camera(left),
    initialRight = await camera(right)
  const overview = await (
    await page.request.get(
      'http://127.0.0.1:5173/api/diagnostics/runs/b8e652885b99757f/cloud/overview',
    )
  ).json()
  expect(initialLeft.center).toEqual([0, 0])
  expect(Math.abs(initialRight.center[0] + 3000)).toBeLessThan(5)
  expect(initialLeft.zoom % 1).not.toBe(0)
  report.initialCameras = { left: initialLeft, right: initialRight }
  await page.evaluate(() => {
    const p = globalThis.document.querySelector('[data-testid=cloud-replay]')
    globalThis.__nodes = [
      p,
      p.querySelector('.regional-field'),
      p.querySelector('.local-field'),
      ...p.querySelectorAll('.cloud-gpu'),
      p.querySelector('.cloud-chart'),
    ]
    globalThis.__chart = p
      .querySelector('.cloud-chart')
      .getAttribute('_echarts_instance_')
    new globalThis.MutationObserver(() => {
      globalThis.__published.push(globalThis.performance.now())
      if (p.dataset.buffering === 'true')
        globalThis.__buffered.push(globalThis.performance.now())
    }).observe(p, {
      attributes: true,
      attributeFilter: ['data-scene-time', 'data-buffering'],
    })
  })
  const initialStats = await stats()
  // GPU pixels independently checked against the unchanged double-precision
  // model at exact fragment centers, including negative coordinates/advection.
  const probes = []
  for (const t of [0, 260, 690, 1530, 1790])
    for (const node of [left, right]) {
      probes.push(
        ...(await node.evaluate((n, t) => {
          const d = n.__pvcommMap,
            map = d.map,
            g = d.gpu
          d.render(t)
          map.renderSync()
          const size = map.getSize(),
            center = map.getView().getCenter(),
            res = map.getView().getResolution(),
            gl = g.gl,
            w = g.canvas.width,
            h = g.canvas.height
          const results = []
          for (let row = 1; row < 9; row++)
            for (let col = 1; col < 9; col++) {
              const px = Math.floor((w * col) / 10),
                py = Math.floor((h * row) / 10)
              const x = center[0] + ((px + 0.5) / w - 0.5) * size[0] * res,
                y = center[1] + ((py + 0.5) / h - 0.5) * size[1] * res
              if (d.query([x, y])) continue
              const rgb = new Uint8Array(4)
              gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgb)
              results.push({ x, y, t, rgb: [...rgb].slice(0, 3) })
            }
          return results
        }, t)),
      )
    }
  let maxPixelError = 0
  for (const p of probes)
    colorRamp(fieldTransmission(overview.field, p.x, p.y, p.t)).forEach(
      (v, i) => {
        maxPixelError = Math.max(maxPixelError, Math.abs(v - p.rgb[i]))
      },
    )
  expect(maxPixelError).toBeLessThanOrEqual(2)
  report.gpuFormulaCheck = {
    probes: probes.length,
    max8BitChannelError: maxPixelError,
  }
  await zoom(left, -180)
  expect(await camera(right)).toEqual(initialRight)
  const changedLeft = await camera(left)
  await zoom(right, -120)
  expect(await camera(left)).toEqual(changedLeft)
  await pan(left, 62, -37)
  await pan(right, -41, 28)
  await dual.getByRole('button', { name: '恢复区域默认视角' }).click()
  await settle(left)
  await dual.getByRole('button', { name: '恢复场站默认视角' }).click()
  await settle(right)
  expect((await camera(left)).center).toEqual(initialLeft.center)
  expect((await camera(right)).center).toEqual(initialRight.center)
  // Actual double click on a configured world position, not a synthetic call.
  const pos = await left.evaluate((n) =>
      n.__pvcommMap.map.getPixelFromCoordinate([2800, 2400]),
    ),
    box = await left.locator('.ol-viewport').boundingBox()
  await page.mouse.dblclick(box.x + pos[0], box.y + pos[1], { delay: 60 })
  await expect(dual).toHaveAttribute('data-selected', 'PV03')
  await settle(left)
  await settle(right)
  expect(Math.abs((await camera(left)).center[0] - 2800)).toBeLessThan(5)
  expect(Math.abs((await camera(right)).center[0] - 2800)).toBeLessThan(5)
  const segment = await (
    await page.request.get(
      `http://127.0.0.1:5173/api/diagnostics/runs/b8e652885b99757f/cloud/components?station=PV03&start_s=${Math.floor((await time()) / 30) * 30}`,
    )
  ).json()
  const mod = segment.layout[350]
  const modPixel = await right.evaluate(
    (n, mod) =>
      n.__pvcommMap.map.getPixelFromCoordinate([
        2800 + mod.x_m,
        2400 + mod.y_m,
      ]),
    mod,
  )
  const rb = await right.locator('.ol-viewport').boundingBox()
  for (let i = 0; i < 3; i++)
    await zoom(right, -250, modPixel[0] / rb.width, modPixel[1] / rb.height)
  await page.mouse.move(rb.x + modPixel[0], rb.y + modPixel[1])
  await expect(dual.locator('.local-note')).toContainText(
    `PV03 · M${mod.module + 1}`,
  )
  await expect(dual.locator('.local-note')).toContainText('工作DC')
  const retainedTime = await time()
  const retained = segment.samples
    .filter(
      (p) =>
        BigInt(p.ts_event_utc_ns) <=
        BigInt(overview.scene_start_utc_ns) +
          BigInt(Math.round(retainedTime * 1e9)),
    )
    .at(-1)

  expect(retained).toBeTruthy()
  await expect(dual.locator('.local-note')).toContainText(
    `独立MPP ${retained.module_mpp_kw[mod.module].toFixed(4)} kW`,
  )
  expect(Number(await dual.getAttribute('data-component-mpp'))).toBeCloseTo(
    retained.module_mpp_kw.reduce((s, v) => s + v, 0),
    8,
  )
  expect(Number(await dual.getAttribute('data-string-dc'))).toBeCloseTo(
    retained.string_working_dc_kw.reduce((s, v) => s + v, 0),
    8,
  )
  expect(Number(await dual.getAttribute('data-inverter-ac'))).toBeCloseTo(
    retained.inverter_available_ac_kw.reduce((s, v) => s + v, 0),
    8,
  )
  report.componentCheck = {
    module: mod.module,
    sampleTime: retained.model_elapsed_s,
    mppKw: retained.module_mpp_kw[mod.module],
    workingDcKw: retained.module_working_dc_kw[mod.module],
  }
  await page.screenshot({ path: `${output}/component-query.png` })
  for (const mode of ['ghi', 'mpp', 'working', 'normalized', 'transmittance'])
    await dual
      .getByRole('combobox', { name: '组件显示指标' })
      .selectOption(mode)
  await dual.getByRole('button', { name: '恢复区域默认视角' }).click()
  await settle(left)
  await choose('PV01')
  await page.mouse.move(20, 20)
  await page.screenshot({ path: `${output}/overview.png` })
  const before = await panel.evaluate((p) => ({
    scroll: globalThis.document.querySelector('main').parentElement.scrollTop,
    height: p.getBoundingClientRect().height,
  }))
  const requestStart = requests.length
  const memoryBefore = await cdp.send('Runtime.getHeapUsage')
  const gpuInfo = (await browserCdp.send('SystemInfo.getInfo')).gpu
  report.gpuDevice = {
    devices: gpuInfo.devices,
    featureStatus: gpuInfo.featureStatus,
  }
  const baseline = await stats()
  await panel.getByRole('button', { name: '播放云影回放', exact: true }).click()
  for (const rate of ['1', '5', '10']) {
    await panel
      .getByRole('combobox', { name: '云影回放速度' })
      .selectOption(rate)
    await page.waitForTimeout(400)
    const start = await page.evaluate(() => {
      globalThis.__times = []
      return globalThis.performance.now()
    })
    const startTime = await time(),
      beforeStats = await stats()
    for (const [i, station] of ['PV01', 'PV02', 'PV03'].entries()) {
      await zoom(left, i % 2 ? 38 : -70)
      await pan(left, 26, -18)
      await zoom(right, i % 2 ? 38 : -65)
      await pan(right, -21, 15)
      await choose(station)
      const p = await right.evaluate((n) => {
        const d = n.__pvcommMap,
          g = d.inventories.find((g) => g.item.site.station_id === d.selected),
          m = g.modules[5]
        return d.map.getPixelFromCoordinate([m.x, m.y])
      })
      const b = await right.locator('.ol-viewport').boundingBox()
      await page.mouse.move(b.x + p[0], b.y + p[1])
      await expect(dual.locator('.local-note')).toContainText(`${station} · M6`)
      await expect(
        panel.getByRole('button', { name: '暂停云影回放', exact: true }),
      ).toBeVisible()
    }
    const held = [await camera(left), await camera(right)]
    await page.waitForTimeout(1800)
    expect(await camera(left)).toEqual(held[0])
    expect(await camera(right)).toEqual(held[1])
    const measured = await page.evaluate((start) => {
      const times = globalThis.__times,
        end = globalThis.performance.now(),
        gaps = times
          .slice(1)
          .map((v, i) => v - times[i])
          .sort((a, b) => a - b)
      const longTasks = globalThis.__longTasks.filter(
        (e) => e.start >= start && e.start < end,
      )
      return {
        elapsedMs: end - start,
        frames: times.length,
        fps: ((times.length - 1) * 1000) / (times.at(-1) - times[0]),
        p95FrameIntervalMs: gaps[Math.floor(gaps.length * 0.95)],
        longTasks,
        lowFrequencyPublications: globalThis.__published.filter(
          (t) => t >= start && t < end,
        ).length,
        bufferingEvents: globalThis.__buffered.filter(
          (t) => t >= start && t < end,
        ).length,
      }
    }, start)
    const afterStats = await stats(),
      endTime = await time()
    expect(endTime).toBeGreaterThan(startTime)
    expect(measured.fps).toBeGreaterThan(30)
    expect(measured.bufferingEvents).toBe(0)
    expect(afterStats.map((s) => s.textureUploads)).toEqual(
      baseline.map((s) => s.textureUploads),
    )
    expect(afterStats.map((s) => s.geometryUploads)).toEqual(
      baseline.map((s) => s.geometryUploads),
    )
    expect(afterStats[0].id).toBe(initialStats[0].id)
    expect(afterStats[1].id).toBe(initialStats[1].id)
    report.phases.push({
      rate: Number(rate),
      startTime,
      endTime,
      ...measured,
      maps: afterStats,
      mapFrames: afterStats.map((s, i) => s.frames - beforeStats[i].frames),
      memory: await cdp.send('Runtime.getHeapUsage'),
    })
    await writeFile(`${output}/partial.json`, JSON.stringify(report, null, 2))
    console.log(
      JSON.stringify({
        rate,
        fps: measured.fps,
        p95: measured.p95FrameIntervalMs,
        longTasks: measured.longTasks.length,
      }),
    )
  }
  await panel.getByRole('button', { name: '暂停云影回放', exact: true }).click()
  await page.mouse.move(20, 20)
  const after = await panel.evaluate((p) => {
    const nodes = [
      p,
      p.querySelector('.regional-field'),
      p.querySelector('.local-field'),
      ...p.querySelectorAll('.cloud-gpu'),
      p.querySelector('.cloud-chart'),
    ]
    return {
      sameNodes: nodes.every((n, i) => n === globalThis.__nodes[i]),
      sameChart:
        p.querySelector('.cloud-chart').getAttribute('_echarts_instance_') ===
        globalThis.__chart,
      scroll: globalThis.document.querySelector('main').parentElement.scrollTop,
      height: p.getBoundingClientRect().height,
    }
  })
  expect(after.sameNodes && after.sameChart).toBe(true)
  expect(Math.abs(after.scroll - before.scroll)).toBeLessThanOrEqual(1)
  expect(Math.abs(after.height - before.height)).toBeLessThanOrEqual(1)
  report.stability = {
    ...after,
    scrollDelta: after.scroll - before.scroll,
    heightDelta: after.height - before.height,
  }
  report.memoryBefore = memoryBefore
  report.memoryAfter = await cdp.send('Runtime.getHeapUsage')
  await cdp.send('HeapProfiler.collectGarbage')
  report.memoryAfterGc = await cdp.send('Runtime.getHeapUsage')
  report.domCounters = await cdp.send('Memory.getDOMCounters')
  report.gpuAllocations = (await stats()).map((s) => ({
    id: s.id,
    textureBytes: s.textureBytes,
    bufferBytes: s.bufferBytes,
    drawingBufferBytes: s.drawingBufferBytes,
    contexts: s.contexts,
    textureUploads: s.textureUploads,
    geometryUploads: s.geometryUploads,
    colorUploads: s.colorUploads,
    lost: s.lost,
    gpuTimingExtension: s.gpuTimingExtension,
  }))
  report.gpuMeasurementLimits =
    'GPU allocations are explicit WebGL texture/buffer/drawing-buffer payloads; driver/compositor overhead and total GPU-process memory are not exposed. CPU render timings measure command submission, not GPU completion. GPU timer extension availability is reported per context.'
  report.playbackRequests = requests.slice(requestStart)
  expect(
    report.playbackRequests.filter((u) => u.includes('/snapshot')).length,
  ).toBeLessThanOrEqual(3)
  expect(externalRequests).toEqual([])
  expect(errors).toEqual([])
  await page.screenshot({ path: `${output}/after-playback.png` })
  await page.setViewportSize({ width: 390, height: 844 })
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  expect(
    await page.evaluate(
      () =>
        globalThis.document.documentElement.scrollWidth <=
        globalThis.innerWidth,
    ),
  ).toBe(true)
  await page.screenshot({ path: `${output}/mobile.png` })
  const video = page.video()
  await context.close()
  if (video) {
    const original = await video.path()
    await rename(original, `${output}/continuous-interaction.webm`)
  }
  await writeFile(
    `${output}/verification.json`,
    JSON.stringify(report, null, 2),
  )
  console.log(
    JSON.stringify(
      {
        success: true,
        gpuFormulaCheck: report.gpuFormulaCheck,
        phases: report.phases.map((p) => ({
          rate: p.rate,
          fps: p.fps,
          p95: p.p95FrameIntervalMs,
          longTasks: p.longTasks.length,
        })),
        stability: report.stability,
      },
      null,
      2,
    ),
  )
} finally {
  await context.close()
  await browser.close()
}
