import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import {
  fieldTransmission,
  frozenFieldGrid,
  type CloudField,
} from '../../src/dualScaleGeometry'

const fixture = JSON.parse(
  readFileSync('tests/fixtures/correlated-cloud.json', 'utf8'),
)
const field: CloudField = fixture.cloud_field
describe('frozen low-frequency cloud field', () => {
  it('matches independent Python values including negative knot coordinates', () => {
    for (const p of fixture.expected)
      expect(fieldTransmission(field, p.x, p.y, p.t)).toBeCloseTo(p.value, 12)
  })
  it('precomputes the same physical field without periodic texture wrapping', () => {
    const grid = frozenFieldGrid(field, 1800, 40)
    for (const [row, col] of [
      [0, 0],
      [44, 25],
      [132, 190],
      [grid.height - 1, grid.width - 1],
    ]) {
      const x = grid.x0 + (col! + 0.5) * grid.step,
        y = grid.yTop - (row! + 0.5) * grid.step
      expect(grid.values[row! * grid.width + col!]).toBeCloseTo(
        fieldTransmission(field, x, y, 0),
        6,
      )
      expect(
        fieldTransmission(field, x + grid.vx * 1234, y + grid.vy * 1234, 1234),
      ).toBeCloseTo(grid.values[row! * grid.width + col!]!, 6)
    }
  })
})
