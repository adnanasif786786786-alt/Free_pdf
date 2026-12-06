/** Crop-box math in fractions of the image (0..1). Pure, unit tested. */

export interface CropBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const FULL: CropBox = { x: 0, y: 0, width: 1, height: 1 };
const MIN = 0.05;
const RATIOS: Record<string, number> = { "1:1": 1, "4:3": 4 / 3, "16:9": 16 / 9 };

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** Target width/height ratio in fraction space for a pixel ratio, given image w/h. */
export function fractionRatio(ratio: string, imageAspect: number): number | null {
  const r = RATIOS[ratio];
  return r ? r / imageAspect : null;
}

/** Largest box of the ratio, centered on the current box, inside the image. */
export function fitRatio(box: CropBox, ratio: number | null): CropBox {
  if (!ratio) return box;
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  let width = Math.min(1, box.width);
  let height = width / ratio;
  if (height > 1) {
    height = 1;
    width = height * ratio;
  }
  if (height < box.height && width / ratio <= 1) {
    // grow to fill the old height if possible
    height = Math.min(1, box.height);
    width = height * ratio;
    if (width > 1) {
      width = 1;
      height = width / ratio;
    }
  }
  return {
    x: clamp(cx - width / 2, 0, 1 - width),
    y: clamp(cy - height / 2, 0, 1 - height),
    width,
    height,
  };
}

export function moveBox(box: CropBox, dx: number, dy: number): CropBox {
  return { ...box, x: clamp(box.x + dx, 0, 1 - box.width), y: clamp(box.y + dy, 0, 1 - box.height) };
}

/** Drag the bottom-right corner; keeps the ratio if one is set. */
export function resizeBox(box: CropBox, dx: number, dy: number, ratio: number | null): CropBox {
  let width = clamp(box.width + dx, MIN, 1 - box.x);
  let height = clamp(box.height + dy, MIN, 1 - box.y);
  if (ratio) {
    height = width / ratio;
    if (box.y + height > 1) {
      height = 1 - box.y;
      width = height * ratio;
    }
  }
  return { ...box, width, height };
}

export function round(box: CropBox): CropBox {
  const r = (v: number) => Math.round(v * 10000) / 10000;
  return { x: r(box.x), y: r(box.y), width: r(box.width), height: r(box.height) };
}
