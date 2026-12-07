import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { FIELD } from '../../src/cloudGeometry'
import { panViewport, zoomViewport, scaleBar } from '../../src/cloudViewport'
import {
  squareProjection,
  visibleFieldGrid,
  fieldTransmission,
  type CloudField,
} from '../../src/dualScaleGeometry'

const field: CloudField = JSON.parse(
  readFileSync('tests/fixtures/correlated-cloud.json', 'utf8'),
).cloud_field

describe('independent world cameras and visible field sampling', () => {
  it('keeps the exact world point under an off-center mouse through continuous zoom and limits', () => {
    let view = { x0: -5000, y0: -5000, span: 10000 }
    const px = FIELD.left + 97.3,
      py = FIELD.top + 306.7
    const initial = squareProjection(view.x0, view.y0, view.span)
    for (const factor of [0.73, 0.91, 0.126, 0.999, 1.132, 1e-10, 1e10]) {
      view = zoomViewport(view, px, py, factor)
      const map = squareProjection(view.x0, view.y0, view.span)
      expect(map.worldX(px)).toBeCloseTo(initial.worldX(px), 9)
      expect(map.worldY(py)).toBeCloseTo(initial.worldY(py), 9)
      expect(view.span).toBeGreaterThanOrEqual(0.5)
      expect(view.span).toBeLessThanOrEqual(10000)
    }
  })
  it('pans in screen direction with equal meter scales and leaves the other camera untouched', () => {
    const left = { x0: -5000, y0: -5000, span: 10000 }
    const right = { x0: 2770, y0: 2370, span: 60 }
    const moved = panViewport(right, 92, -46)
    expect(moved.x0).toBe(2758)
    expect(moved.y0).toBe(2364)
    expect(right).toEqual({ x0: 2770, y0: 2370, span: 60 })
    expect(left).toEqual({ x0: -5000, y0: -5000, span: 10000 })
  })
  it('samples the unchanged advected physical field at each visible pixel at kilometer and module scales', () => {
    for (const [x0, y0, span] of [
      [-6000, -4000, 10000],
      [-3020.33, -1820.71, 40],
      [2798.1, 2399.2, 0.7],
    ]) {
      for (const t of [0, 260.4, 1530.7, 1790]) {
        const n = 19,
          values = visibleFieldGrid(field, x0!, y0!, span!, n, t)
        for (let r = 0; r < n; r++)
          for (let c = 0; c < n; c++)
            expect(values[r * n + c]).toBeCloseTo(
              fieldTransmission(
                field,
                x0! + ((c + 0.5) * span!) / n,
                y0! + (1 - (r + 0.5) / n) * span!,
                t,
              ),
              6,
            )
      }
    }
  })
  it('expresses a readable ruler in meters or kilometers at arbitrary zoom', () => {
    for (const span of [10000, 8765.43, 50, 2.37, 0.5]) {
      const bar = scaleBar(span)
      expect(bar.meters).toBeGreaterThan(0)
      expect(bar.pixels).toBeGreaterThanOrEqual(FIELD.size / 10)
      expect(bar.pixels).toBeLessThanOrEqual(FIELD.size / 4)
    }
    expect(scaleBar(10000).label).toBe('2 km')
    expect(scaleBar(0.5).label).toBe('0.1 m')
  })
})
