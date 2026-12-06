import { describe, expect, it } from "vitest";

import { FULL, fitRatio, fractionRatio, moveBox, resizeBox } from "./crop";

const close = (a: number, b: number) => expect(Math.abs(a - b)).toBeLessThan(1e-9);

describe("crop math", () => {
  it("converts pixel ratios to fraction ratios", () => {
    expect(fractionRatio("1:1", 2)).toBe(0.5); // square on a 2:1 image is half as wide (in fractions)
    expect(fractionRatio("free", 1)).toBeNull();
  });

  it("fits a square in a landscape image, centered", () => {
    const box = fitRatio(FULL, fractionRatio("1:1", 4 / 3));
    close(box.height, 1);
    close(box.width, 0.75);
    close(box.x, 0.125);
  });

  it("moves inside the image only", () => {
    const box = moveBox({ x: 0.5, y: 0.5, width: 0.4, height: 0.4 }, 0.5, -1);
    expect(box).toEqual({ x: 0.6, y: 0, width: 0.4, height: 0.4 });
  });

  it("resizes with a minimum and keeps ratio", () => {
    expect(resizeBox({ x: 0, y: 0, width: 0.5, height: 0.5 }, -1, -1, null).width).toBe(0.05);
    const kept = resizeBox({ x: 0, y: 0.5, width: 0.2, height: 0.2 }, 0.6, 0, 1);
    close(kept.width, 0.5);
    close(kept.height, 0.5);
  });
});
