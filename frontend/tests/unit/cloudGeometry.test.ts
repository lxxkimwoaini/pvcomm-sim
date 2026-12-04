import { describe, expect, it } from 'vitest'
import {
  cloudTransmission,
  projection,
  type CloudLayer,
  fieldProjection,
  arrayLayout,
  lastAt,
  cloudFieldSampler,
} from '../../src/cloudGeometry'
const layer: CloudLayer = {
  direction_degrees: 0,
  crosswind_width_m: 200,
  shadow: {
    model: 'advected_grey_optical_layer',
    optical_depth: 1.2,
    half_width_m: 150,
    speed_m_s: 10,
    center_s: 45,
  },
}
describe('existing advected optical layer display', () => {
  it('precomputes the identical scalar field without introducing new spatial noise', () => {
    const sample = cloudFieldSampler(layer, -100, -100, 400, 20)
    for (const t of [20, 45, 54, 90]) {
      const grid = sample(t)
      for (let row = 0; row < 20; row++)
        for (let col = 0; col < 20; col++)
          expect(grid[row * 20 + col]).toBeCloseTo(
            cloudTransmission(
              layer,
              -100 + (col + 0.5) * 20,
              -100 + (20 - row - 0.5) * 20,
              t,
            ),
            6,
          )
    }
  })
  it('uses a shared equal meter field and capacity proportional schematic area', () => {
    const p = fieldProjection([
      { x_m: 0, y_m: 0 },
      { x_m: 200, y_m: 0 },
    ])
    expect(p.x(100) - p.x(0)).toBeCloseTo(p.y(0) - p.y(100))
    expect(p.worldX(p.x(200))).toBeCloseTo(200)
    expect(
      (arrayLayout(300).width * arrayLayout(300).height) /
        (arrayLayout(30).width * arrayLayout(30).height),
    ).toBeCloseTo(10)
  })
  it('never interpolates or selects cached future telemetry', () => {
    const points = [
      { t: 1, value: 0 },
      { t: 2, value: 17 },
    ]
    expect(lastAt(points, 0.5, (p) => p.t)).toBeUndefined()
    expect(lastAt(points, 1.9, (p) => p.t)?.value).toBe(0)
    expect(lastAt(points, 2, (p) => p.t)?.value).toBe(17)
  })
  it('moves from east origin to downstream station with finite support', () => {
    expect(cloudTransmission(layer, 0, 0, 30)).toBe(1)
    expect(cloudTransmission(layer, 0, 0, 45)).toBeCloseTo(Math.exp(-1.2))
    expect(cloudTransmission(layer, 400, 0, 45)).toBe(1)
    expect(cloudTransmission(layer, 400, 0, 85)).toBeCloseTo(Math.exp(-1.2))
    expect(cloudTransmission(layer, 0, 0, 60)).toBe(1)
  })
  it('uses northward direction and Gaussian crosswind depth', () => {
    const north = { ...layer, direction_degrees: 90 }
    expect(cloudTransmission(north, 0, 400, 85)).toBeCloseTo(Math.exp(-1.2))
    expect(cloudTransmission(north, 400, 0, 45)).toBeCloseTo(
      Math.exp(-1.2 * Math.exp(-2)),
    )
  })
  it('keeps meter scales equal, north upwards and coordinates invertible', () => {
    const p = projection([
      { x_m: -500, y_m: -200 },
      { x_m: 500, y_m: 900 },
      { x_m: 0, y_m: 0 },
    ])
    expect(p.x(100) - p.x(0)).toBeCloseTo(p.y(0) - p.y(100))
    expect(p.worldX(p.x(-500))).toBeCloseTo(-500)
    expect(p.worldY(p.y(900))).toBeCloseTo(900)
  })
})
