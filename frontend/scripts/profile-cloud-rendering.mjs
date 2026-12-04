import { chromium } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
import process from 'node:process'
import console from 'node:console'
const output =
  process.env.PVCOMM_PROFILE_DIR ?? 'test-results/cloud-profile-before'
await mkdir(output, { recursive: true })
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1800, height: 1500 } })
await page.addInitScript(() => {
  globalThis.__longTasks = []
  new globalThis.PerformanceObserver((list) =>
    globalThis.__longTasks.push(
      ...list
        .getEntries()
        .map((e) => ({ start: e.startTime, duration: e.duration })),
    ),
  ).observe({ type: 'longtask', buffered: true })
})
const cdp = await page.context().newCDPSession(page)
await page.goto('http://127.0.0.1:5173/?run=b8e652885b99757f&cloud=1&at_s=262')
await page.getByTestId('dual-scale').getByText('组件独立MPP').waitFor()
await page.getByTestId('dual-scale').locator('.local-field').waitFor()
await cdp.send('Profiler.enable')
await cdp.send('Profiler.start')
await page.getByRole('button', { name: '播放云影回放', exact: true }).click()
await page.waitForTimeout(6000)
const { profile } = await cdp.send('Profiler.stop')
await page.getByRole('button', { name: '暂停云影回放', exact: true }).click()
const counts = new Map()
profile.samples?.forEach((id, i) =>
  counts.set(id, (counts.get(id) ?? 0) + (profile.timeDeltas?.[i] ?? 0)),
)
const hot = profile.nodes
  .map((n) => ({
    name: n.callFrame.functionName,
    url: n.callFrame.url,
    selfMs: (counts.get(n.id) ?? 0) / 1000,
  }))
  .sort((a, b) => b.selfMs - a.selfMs)
  .slice(0, 35)
const memory = await cdp.send('Runtime.getHeapUsage')
const longTasks = await page.evaluate(() => globalThis.__longTasks)
await writeFile(`${output}/cpu.cpuprofile`, JSON.stringify(profile))
await writeFile(
  `${output}/profile.json`,
  JSON.stringify({ hot, memory, longTasks }, null, 2),
)
console.log(
  JSON.stringify(
    { hot: hot.slice(0, 15), memory, longTasks: longTasks.length },
    null,
    2,
  ),
)
await browser.close()
