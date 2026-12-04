import { FIELD } from './cloudGeometry'
import { squareProjection } from './dualScaleGeometry'

export type Viewport = { x0: number; y0: number; span: number }
export function zoomViewport(
  view: Viewport,
  px: number,
  py: number,
  factor: number,
) {
  const span = Math.max(0.5, Math.min(10000, view.span * factor))
  const map = squareProjection(view.x0, view.y0, view.span)
  const fx = (px - FIELD.left) / FIELD.size
  const fy = (FIELD.top + FIELD.size - py) / FIELD.size
  return {
    x0: map.worldX(px) - fx * span,
    y0: map.worldY(py) - fy * span,
    span,
  }
}
export function panViewport(view: Viewport, dx: number, dy: number): Viewport {
  return {
    x0: view.x0 - (dx * view.span) / FIELD.size,
    y0: view.y0 + (dy * view.span) / FIELD.size,
    span: view.span,
  }
}
export function scaleBar(span: number) {
  const target = span / 4
  const magnitude = 10 ** Math.floor(Math.log10(target))
  const meters =
    [5, 2, 1].map((v) => v * magnitude).find((v) => v <= target) ??
    magnitude / 2
  return {
    meters,
    pixels: (meters / span) * FIELD.size,
    label:
      meters >= 1000
        ? `${meters / 1000} km`
        : `${Number(meters.toPrecision(3))} m`,
  }
}
