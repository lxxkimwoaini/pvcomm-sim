import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import {
  fieldRaster,
  frozenFieldGrid,
  fieldTransmission,
  squareProjection,
  localProjection,
  type CloudField,
} from '../../src/dualScaleGeometry'

const config = JSON.parse(
  readFileSync('tests/fixtures/dual-scale-cloud.json', 'utf8'),
)
const field: CloudField = config.cloud_field
describe('retained dual-scale trial coordinates and field', () => {
  it('retains exact model samples across the complete advected texture', () => {
    const grid = frozenFieldGrid(field, 1800, 35)
    for (const [row, col] of [
      [0, 0],
      [100, 200],
      [grid.height - 1, grid.width - 1],
    ]) {
      const x = grid.x0 + (col! + 0.5) * grid.step,
        y = grid.yTop - (row! + 0.5) * grid.step
      expect(grid.values[row! * grid.width + col!]).toBeCloseTo(
        fieldTransmission(field, x, y, 0),
        6,
      )
      const t = 1799
      expect(
        fieldTransmission(field, x + grid.vx * t, y + grid.vy * t, t),
      ).toBeCloseTo(grid.values[row! * grid.width + col!]!, 6)
    }
  })
  it('agrees with Python model samples at retained station coordinates', () => {
    for (const row of config.expected)
      expect(fieldTransmission(field, row.x, row.y, row.t)).toBeCloseTo(
        row.value,
        12,
      )
  })
  it('advects one frozen two-dimensional field with the configured velocity', () => {
    const a = (field.direction_degrees * Math.PI) / 180
    for (const t of [0, 45, 600, 1799]) {
      const x = 153,
        y = -380
      expect(
        fieldTransmission(
          field,
          x + field.speed_m_s * t * Math.cos(a),
          y + field.speed_m_s * t * Math.sin(a),
          t,
        ),
      ).toBeCloseTo(fieldTransmission(field, x, y, 0), 11)
    }
    expect(fieldTransmission(field, 100, 0, 123)).not.toBeCloseTo(
      fieldTransmission(field, 0, 0, 123),
      3,
    )
    expect(fieldTransmission(field, 0, 100, 123)).not.toBeCloseTo(
      fieldTransmission(field, 0, 0, 123),
      3,
    )
  })
  it('reuses the exact scalar formula in the optimized raster at both scales', () => {
    for (const [x0, y0, span] of [
      [-5000, -5000, 10000],
      [-3015, -1815, 30],
    ]) {
      const raster = fieldRaster(field, x0!, y0!, span!, 20)
      for (const t of [0, 123, 600, 1799]) {
        const values = raster(t)
        for (let r = 0; r < 20; r++)
          for (let c = 0; c < 20; c++)
            expect(values[r * 20 + c]).toBeCloseTo(
              fieldTransmission(
                field,
                x0! + ((c + 0.5) / 20) * span!,
                y0! + (1 - (r + 0.5) / 20) * span!,
                t,
              ),
              6,
            )
      }
    }
  })
  it('keeps kilometer and local-meter axes equal and stations non-collinear', () => {
    const m = squareProjection(-5000, -5000, 10000)
    expect(m.worldX(m.x(2800))).toBeCloseTo(2800)
    expect(m.x(1000) - m.x(0)).toBeCloseTo(m.y(0) - m.y(1000))
    const [a, b, c] = config.protocol.stations
    expect(
      Math.abs(
        (b.x_m - a.x_m) * (c.y_m - a.y_m) - (c.x_m - a.x_m) * (b.y_m - a.y_m),
      ),
    ).toBeGreaterThan(1e6)
    const local = localProjection(
      [
        { module: 0, string: 0, inverter: 0, x_m: -5, y_m: -5 },
        { module: 1, string: 0, inverter: 0, x_m: 5, y_m: 5 },
      ],
      1.15,
      2.2,
    )
    expect(local.span).toBeGreaterThan(10)
    expect(local.x(5) - local.x(0)).toBeCloseTo(local.y(0) - local.y(5))
  })
})
