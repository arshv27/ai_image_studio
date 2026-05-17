/**
 * Pure-math helpers for the canvas viewport.
 *
 * Three coordinate spaces:
 *   - "image" coords     : 0..W, 0..H of the source image (what the server sees)
 *   - "normalized" coords: 0..1, what API endpoints accept
 *   - "screen" coords    : pixels inside the canvas <canvas> element
 *
 * A `View` is the affine transform mapping image → screen:
 *   screen = imagePoint * scale + offset
 */

export interface View {
  scale: number;
  offsetX: number;
  offsetY: number;
}

export function imageToScreen(view: View, x: number, y: number) {
  return { x: x * view.scale + view.offsetX, y: y * view.scale + view.offsetY };
}

export function screenToImage(view: View, sx: number, sy: number) {
  return { x: (sx - view.offsetX) / view.scale, y: (sy - view.offsetY) / view.scale };
}

export function fitView(
  containerW: number,
  containerH: number,
  imgW: number,
  imgH: number,
  padding = 24,
): View {
  const availW = Math.max(1, containerW - padding * 2);
  const availH = Math.max(1, containerH - padding * 2);
  const scale = Math.min(availW / imgW, availH / imgH, 1);
  const offsetX = (containerW - imgW * scale) / 2;
  const offsetY = (containerH - imgH * scale) / 2;
  return { scale, offsetX, offsetY };
}

export function zoomView(view: View, anchorX: number, anchorY: number, factor: number): View {
  const newScale = Math.max(0.05, Math.min(10, view.scale * factor));
  const k = newScale / view.scale;
  // Keep the pixel under (anchorX, anchorY) fixed.
  return {
    scale: newScale,
    offsetX: anchorX - (anchorX - view.offsetX) * k,
    offsetY: anchorY - (anchorY - view.offsetY) * k,
  };
}
