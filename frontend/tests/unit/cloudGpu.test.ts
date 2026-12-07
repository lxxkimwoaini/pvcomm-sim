import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import {
  cloudKnot,
  fieldTransmission,
  type CloudField,
} from '../../src/dualScaleGeometry'
import { knotTextureData } from '../../src/cloudGpu'
const field: CloudField = JSON.parse(
  readFileSync('tests/fixtures/correlated-cloud.json', 'utf8'),
).cloud_field

describe('frozen GPU model coefficient contract', () => {
  it('uploads the original Gaussian coefficients, including negative world knots', () => {
    const p = field.correlated!
    for (const [scale, seed] of [
      [p.main_scale_m, p.seed],
      [p.detail_scale_m, p.seed ^ 0xa511e9b3],
    ]) {
      const data = knotTextureData(field, scale!, seed!, 1800)
      for (const [r, c] of [
        [0, 0],
        [5, 13],
        [data.height - 1, data.width - 1],
      ])
        expect(data.values[r! * data.width + c!]).toBeCloseTo(
          cloudKnot(seed!, data.minX + c!, data.minY + r!),
          6,
        )
      expect(data.minX).toBeLessThan(-10)
      expect(data.values.byteLength).toBe(data.width * data.height * 4)
    }
  })
  it('covers the full advection footprint at both scales without wrapping or new detail', () => {
    const p = field.correlated!,
      a = (field.direction_degrees * Math.PI) / 180
    for (const scale of [p.main_scale_m, p.detail_scale_m]) {
      const data = knotTextureData(field, scale, p.seed, 1800)
      for (const t of [0, 690, 1800])
        for (const x of [-20000, 20000])
          for (const y of [-20000, 20000]) {
            const ix = Math.floor(
              (x - field.speed_m_s * t * Math.cos(a)) / scale,
            )
            const iy = Math.floor(
              (y - field.speed_m_s * t * Math.sin(a)) / scale,
            )
            expect(ix - 1).toBeGreaterThanOrEqual(data.minX)
            expect(iy - 1).toBeGreaterThanOrEqual(data.minY)
            expect(ix + 2).toBeLessThan(data.minX + data.width)
            expect(iy + 2).toBeLessThan(data.minY + data.height)
          }
    }
    expect(fieldTransmission(field, -3000, -1800, 260)).toBeGreaterThan(0)
  })
})
