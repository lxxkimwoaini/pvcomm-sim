// Real completed trial; no routes, measurements or field responses are mocked.
import { chromium, expect } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
import { registerHooks } from 'node:module'
import process from 'node:process'
import console from 'node:console'
registerHooks({
  resolve(s, c, next) {
    return next(s === './cloudGeometry' ? './cloudGeometry.ts' : s, c)
  },
})
const { fieldTransmission } = await import('../src/dualScaleGeometry.ts')
const { colorRamp, FIELD } = await import('../src/cloudGeometry.ts')
const output =
  process.env.PVCOMM_NAV_EVIDENCE ?? 'test-results/cloud-navigation'
await mkdir(output, { recursive: true })
const url = 'http://127.0.0.1:5173/?run=b8e652885b99757f&cloud=1&at_s=262'
const browser = await chromium.launch()
const context = await browser.newContext({
  viewport: { width: 1800, height: 1500 },
  recordVideo: { dir: output, size: { width: 1440, height: 1200 } },
})
const page = await context.newPage()
const errors = [],
  requests = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => {
  if (r.url().includes('/api/')) requests.push(r.url())
})
await page.addInitScript(() => {
  globalThis.__frames = []
  const draw = globalThis.CanvasRenderingContext2D.prototype.drawImage
  globalThis.CanvasRenderingContext2D.prototype.drawImage = function (...args) {
    if (this.canvas.classList.contains('regional-field'))
      globalThis.__frames.push(globalThis.performance.now())
    return draw.apply(this, args)
  }
})
const panel = page.getByTestId('cloud-replay'),
  dual = page.getByTestId('dual-scale')
const left = dual.locator('.regional-field'),
  right = dual.locator('.local-field')
const range = async (node) =>
  (
    await node.getAttribute(
      node === left ? 'data-map-range' : 'data-local-range',
    )
  )
    .split(',')
    .map(Number)
const time = async () => Number(await panel.getAttribute('data-scene-time'))
async function painted() {
  await page.evaluate(
    () =>
      new Promise((r) =>
        globalThis.requestAnimationFrame(() =>
          globalThis.requestAnimationFrame(r),
        ),
      ),
  )
}
function world(v, p) {
  return [
    v[0] + ((p.x - FIELD.left) / FIELD.size) * v[2],
    v[1] + ((FIELD.top + FIELD.size - p.y) / FIELD.size) * v[2],
  ]
}
async function zoom(node, delta, p = { x: 240, y: 260 }) {
  const before = await range(node),
    box = await node.boundingBox()
  const screenX = Math.round(box.x + (p.x / FIELD.width) * box.width),
    screenY = Math.round(box.y + (p.y / FIELD.height) * box.height)
  const actual = {
    x: ((screenX - box.x) / box.width) * FIELD.width,
    y: ((screenY - box.y) / box.height) * FIELD.height,
  }
  await page.mouse.move(screenX, screenY)
  await page.mouse.wheel(0, delta)
  await expect.poll(async () => (await range(node))[2]).not.toBe(before[2])
  await painted()
  const after = await range(node)
  const a = world(before, actual),
    b = world(after, actual)
  expect(b[0]).toBeCloseTo(a[0], 6)
  expect(b[1]).toBeCloseTo(a[1], 6)
  return after
}
async function pan(node, dx = 52, dy = 29) {
  const before = await range(node),
    box = await node.boundingBox()
  const x = Math.round(box.x + box.width * 0.43),
    y = Math.round(box.y + box.height * 0.48)
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x + dx, y + dy, { steps: 12 })
  await page.mouse.up()
  await painted()
  const after = await range(node)
  expect(after[2]).toBe(before[2])
  expect(after[0]).toBeCloseTo(
    before[0] - (((dx / box.width) * FIELD.width) / FIELD.size) * before[2],
    6,
  )
  expect(after[1]).toBeCloseTo(
    before[1] + (((dy / box.height) * FIELD.height) / FIELD.size) * before[2],
    6,
  )
  return after
}
try {
  await page.goto(url)
  await expect(dual).toHaveAttribute('data-component-mpp', /\d/, {
    timeout: 60000,
  })
  await expect(panel).toHaveAttribute('data-buffering', 'false')
  await panel.evaluate((el) => el.scrollIntoView({ block: 'start' }))
  const overview = await (
    await page.request.get(
      'http://127.0.0.1:5173/api/diagnostics/runs/b8e652885b99757f/cloud/overview',
    )
  ).json()
  const initialLeft = await range(left),
    initialRight = await range(right),
    initialTime = await time()
  expect(initialLeft).toEqual([-5000, -5000, 10000])
  expect(initialRight[0]).toBeLessThan(-3000)
  expect(initialRight[1]).toBeLessThan(-1800)
  expect(initialRight[0] + initialRight[2]).toBeGreaterThan(-3000)
  await page.screenshot({ path: `${output}/overview.png` })
  await page.evaluate(() => {
    const p = globalThis.document.querySelector('[data-testid=cloud-replay]')
    globalThis.__nodes = [
      p,
      p.querySelector('.regional-field'),
      p.querySelector('.local-field'),
      p.querySelector('.cloud-chart'),
    ]
    globalThis.__chart = p
      .querySelector('.cloud-chart')
      .getAttribute('_echarts_instance_')
  })
  await zoom(left, -270)
  await pan(left)
  expect(await range(right)).toEqual(initialRight)
  const leftMoved = await range(left)
  await zoom(right, -530)
  await pan(right, -35, 28)
  expect(await range(left)).toEqual(leftMoved)
  expect(await time()).toBe(initialTime)
  expect(Number(await left.getAttribute('data-scale-m'))).toBeLessThan(2000)
  expect(Number(await right.getAttribute('data-scale-m'))).toBeLessThan(
    initialRight[2] / 4,
  )
  await dual.getByRole('button', { name: '恢复区域默认视角' }).click()
  expect(await range(left)).toEqual(initialLeft)
  await dual.getByRole('button', { name: '选择场站 PV03', exact: true }).click()
  await expect(dual).toHaveAttribute('data-selected', 'PV03')
  await expect(dual).toHaveAttribute('data-module-count', '720')
  const pv3Default = await range(right)
  expect(pv3Default[0]).toBeGreaterThan(2700)
  expect(pv3Default[1]).toBeGreaterThan(2300)
  expect(await range(left)).toEqual(initialLeft)
  await zoom(right, -370)
  await dual.getByRole('button', { name: '恢复场站默认视角' }).click()
  expect(await range(right)).toEqual(pv3Default)
  // Left can also reach actual module scale while the right camera stays put.
  const hit = dual.getByRole('button', { name: '选择场站 PV03', exact: true })
  const hb = await hit.boundingBox(),
    lb = await left.boundingBox()
  const anchor = {
    x: ((hb.x + hb.width / 2 - lb.x) / lb.width) * FIELD.width,
    y: ((hb.y + hb.height / 2 - lb.y) / lb.height) * FIELD.height,
  }
  for (let i = 0; i < 4; i++) await zoom(left, -800, anchor)
  expect((await range(left))[2]).toBeLessThan(100)
  expect(await range(right)).toEqual(pv3Default)
  await page.screenshot({ path: `${output}/regional-array-zoom.png` })
  // Verify actual cloud pixels against the unchanged model at the visible world extent.
  const probe = await left.evaluate((node) => {
    const ctx = node.getContext('2d'),
      pixels = []
    for (const [x, y] of [
      [100, 70],
      [470, 80],
      [100, 360],
    ])
      pixels.push({
        x,
        y,
        rgb: [...ctx.getImageData(x * 2, y * 2, 1, 1).data].slice(0, 3),
      })
    return {
      pixels,
      sample: node.getAttribute('data-cloud-sampling').split(',').map(Number),
    }
  })
  let maxPixelError = 0
  for (const p of probe.pixels) {
    const [x0, y0, span, , t] = probe.sample
    const [x, y] = world([x0, y0, span], p)
    const rgb = colorRamp(fieldTransmission(overview.field, x, y, t))
    rgb.forEach((v, i) => {
      maxPixelError = Math.max(maxPixelError, Math.abs(v - p.rgb[i]))
    })
  }
  expect(maxPixelError).toBeLessThanOrEqual(4)
  // Query a real component after mouse-centered zoom.
  const segment = await (
    await page.request.get(
      `http://127.0.0.1:5173/api/diagnostics/runs/b8e652885b99757f/cloud/components?station=PV03&start_s=${Math.floor(initialTime / 30) * 30}`,
    )
  ).json()
  const mod = segment.layout[Math.floor(segment.layout.length / 2)]
  let rv = await range(right)
  const modulePoint = {
    x: FIELD.left + ((2800 + mod.x_m - rv[0]) / rv[2]) * FIELD.size,
    y: FIELD.top + FIELD.size - ((2400 + mod.y_m - rv[1]) / rv[2]) * FIELD.size,
  }
  for (let i = 0; i < 3; i++) await zoom(right, -650, modulePoint)
  const rb = await right.boundingBox()
  await page.mouse.move(
    rb.x + (modulePoint.x / FIELD.width) * rb.width,
    rb.y + (modulePoint.y / FIELD.height) * rb.height,
  )
  await expect(dual.locator('.local-note')).toContainText(
    `PV03 · M${mod.module + 1}`,
  )
  await expect(dual.locator('.local-note')).toContainText('独立MPP')
  await page.screenshot({ path: `${output}/component-zoom.png` })
  await dual.getByRole('button', { name: '恢复区域默认视角' }).click()
  await dual.getByRole('button', { name: '恢复场站默认视角' }).click()
  const before = await panel.evaluate((p) => ({
    scroll: globalThis.document.querySelector('main').parentElement.scrollTop,
    height: p.getBoundingClientRect().height,
  }))
  const requestStart = requests.length
  await panel.getByRole('combobox', { name: '云影回放速度' }).selectOption('10')
  await panel.getByRole('button', { name: '播放云影回放', exact: true }).click()
  await page.evaluate(() => {
    globalThis.__frames = []
  })
  const playbackStart = await time()
  for (let i = 0; i < 5; i++) {
    await zoom(left, i % 2 ? 110 : -160)
    await pan(left, 18, -11)
    await zoom(right, i % 2 ? 80 : -120)
    await pan(right, -13, 9)
    await expect(
      panel.getByRole('button', { name: '暂停云影回放', exact: true }),
    ).toBeVisible()
  }
  const heldLeft = await range(left),
    heldRight = await range(right),
    holdTime = await time()
  await expect.poll(time, { timeout: 15000 }).toBeGreaterThan(holdTime + 60)
  expect(await range(left)).toEqual(heldLeft)
  expect(await range(right)).toEqual(heldRight)
  await panel.getByRole('button', { name: '暂停云影回放', exact: true }).click()
  const stability = await panel.evaluate((p) => {
    const nodes = [
      p,
      p.querySelector('.regional-field'),
      p.querySelector('.local-field'),
      p.querySelector('.cloud-chart'),
    ]
    const frames = globalThis.__frames,
      gaps = frames
        .slice(1)
        .map((v, i) => v - frames[i])
        .sort((a, b) => a - b)
    return {
      sameNodes: nodes.every((n, i) => n === globalThis.__nodes[i]),
      sameChart:
        nodes[3].getAttribute('_echarts_instance_') === globalThis.__chart,
      scroll: globalThis.document.querySelector('main').parentElement.scrollTop,
      height: p.getBoundingClientRect().height,
      frames: frames.length,
      fps: ((frames.length - 1) * 1000) / (frames.at(-1) - frames[0]),
      p95GapMs: gaps[Math.floor(gaps.length * 0.95)],
    }
  })
  expect(stability.sameNodes && stability.sameChart).toBe(true)
  expect(Math.abs(stability.scroll - before.scroll)).toBeLessThanOrEqual(1)
  expect(Math.abs(stability.height - before.height)).toBeLessThanOrEqual(1)
  expect(stability.fps).toBeGreaterThan(18)
  const playbackRequests = requests.slice(requestStart)
  expect(playbackRequests.length).toBeLessThan(60)
  await page.screenshot({ path: `${output}/playback-navigated.png` })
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
  expect(errors).toEqual([])
  const report = {
    url,
    initialLeft,
    initialRight,
    pv3Default,
    maxPixelError,
    playbackStart,
    playbackEnd: await time(),
    heldLeft,
    heldRight,
    stability,
    scrollDelta: stability.scroll - before.scroll,
    heightDelta: stability.height - before.height,
    playbackRequests,
    pageErrors: errors,
  }
  await writeFile(
    `${output}/verification.json`,
    JSON.stringify(report, null, 2),
  )
  console.log(JSON.stringify(report, null, 2))
} finally {
  await context.close()
  await browser.close()
}
