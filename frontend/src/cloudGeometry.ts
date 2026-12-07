import type { components } from './types/api.generated'
export type CloudLayer = components['schemas']['CloudLayer']

export const FIELD = { left: 64, top: 32, size: 460, width: 650, height: 552 }
export function fieldProjection(
  sites: { x_m?: number | null; y_m?: number | null }[],
) {
  const xs = sites.flatMap((s) => (s.x_m == null ? [] : [s.x_m]))
  const ys = sites.flatMap((s) => (s.y_m == null ? [] : [s.y_m]))
  const minX = Math.min(0, ...xs),
    maxX = Math.max(0, ...xs)
  const minY = Math.min(0, ...ys),
    maxY = Math.max(0, ...ys)
  const span = Math.max(260, maxX - minX + 160, maxY - minY + 160)
  const x0 = (minX + maxX - span) / 2,
    y0 = (minY + maxY - span) / 2
  return {
    x0,
    y0,
    span,
    x: (x: number) => FIELD.left + ((x - x0) / span) * FIELD.size,
    y: (y: number) => FIELD.top + FIELD.size - ((y - y0) / span) * FIELD.size,
    worldX: (px: number) => x0 + ((px - FIELD.left) / FIELD.size) * span,
    worldY: (py: number) =>
      y0 + ((FIELD.top + FIELD.size - py) / FIELD.size) * span,
  }
}

// Capacity-scaled symbols only: neither component inventory nor surveyed land area.
export function arrayLayout(capacity: number) {
  const area = Math.max(1, capacity) * 16
  const width = Math.sqrt(area * 1.5),
    height = area / width
  return {
    width,
    height,
    columns: Math.max(4, Math.round(width / 3.5)),
    rows: Math.max(3, Math.round(height / 3)),
  }
}

export function colorRamp(
  value: number,
  power = false,
): [number, number, number] {
  const stops = power
    ? [
        [43, 66, 103],
        [53, 145, 140],
        [235, 222, 140],
      ]
    : [
        [30, 61, 80],
        [134, 166, 174],
        [248, 247, 232],
      ]
  const t = Math.min(1, Math.max(0, value)) * 2
  const i = Math.min(1, Math.floor(t)),
    f = t - i
  return stops[i]!.map((v, k) =>
    Math.round(v + (stops[i + 1]![k]! - v) * f),
  ) as [number, number, number]
}

export function lastAt<T>(
  rows: T[],
  time: number,
  stamp: (row: T) => number,
): T | undefined {
  let lo = 0,
    hi = rows.length
  while (lo < hi) {
    const mid = (lo + hi) >>> 1
    if (stamp(rows[mid]!) <= time) lo = mid + 1
    else hi = mid
  }
  return rows[lo - 1]
}

// Display projection of weather.py: east/north, counter-clockwise propagation.
export function cloudTransmission(
  layer: CloudLayer,
  x: number,
  y: number,
  time: number,
) {
  const angle = (layer.direction_degrees * Math.PI) / 180
  const along = x * Math.cos(angle) + y * Math.sin(angle)
  const across = -x * Math.sin(angle) + y * Math.cos(angle)
  const position =
    layer.shadow.speed_m_s * (time - layer.shadow.center_s) - along
  if (Math.abs(position) >= layer.shadow.half_width_m) return 1
  const tau =
    layer.shadow.optical_depth *
    Math.exp(-0.5 * (across / layer.crosswind_width_m) ** 2) *
    Math.cos((Math.PI * position) / (2 * layer.shadow.half_width_m)) ** 2
  return Math.exp(-tau)
}

// Algebraic precomputation of the same optical layer, only for raster rendering.
export function cloudFieldSampler(
  layer: CloudLayer,
  x0: number,
  y0: number,
  span: number,
  resolution: number,
) {
  const along = new Float64Array(resolution * resolution)
  const depth = new Float64Array(along.length)
  const values = new Float32Array(along.length)
  const angle = (layer.direction_degrees * Math.PI) / 180,
    c = Math.cos(angle),
    s = Math.sin(angle)
  for (let row = 0; row < resolution; row++)
    for (let col = 0; col < resolution; col++) {
      const x = x0 + ((col + 0.5) / resolution) * span,
        y = y0 + (1 - (row + 0.5) / resolution) * span
      const i = row * resolution + col
      along[i] = x * c + y * s
      depth[i] =
        layer.shadow.optical_depth *
        Math.exp(-0.5 * ((-x * s + y * c) / layer.crosswind_width_m) ** 2)
    }
  const half = layer.shadow.half_width_m,
    frequency = Math.PI / (2 * half)
  return (time: number) => {
    const center = layer.shadow.speed_m_s * (time - layer.shadow.center_s)
    for (let i = 0; i < values.length; i++) {
      const d = center - along[i]!
      values[i] =
        Math.abs(d) >= half
          ? 1
          : Math.exp(-depth[i]! * Math.cos(frequency * d) ** 2)
    }
    return values
  }
}

export function projection(
  sites: { x_m?: number | null; y_m?: number | null }[],
) {
  const xs = sites.flatMap((s) => (s.x_m == null ? [] : [s.x_m]))
  const ys = sites.flatMap((s) => (s.y_m == null ? [] : [s.y_m]))
  const lowX = Math.min(0, ...xs),
    highX = Math.max(0, ...xs)
  const lowY = Math.min(0, ...ys),
    highY = Math.max(0, ...ys)
  const span = Math.max(200, highX - lowX, highY - lowY)
  const padding = span * 0.25
  const scale = Math.min(
    800 / (highX - lowX + 2 * padding),
    280 / (highY - lowY + 2 * padding),
  )
  const centerX = (lowX + highX) / 2,
    centerY = (lowY + highY) / 2
  return {
    x: (x: number) => 450 + (x - centerX) * scale,
    y: (y: number) => 180 - (y - centerY) * scale,
    worldX: (x: number) => centerX + (x - 450) / scale,
    worldY: (y: number) => centerY - (y - 180) / scale,
  }
}
