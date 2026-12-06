import { describe, expect, it } from "vitest";

import { indicesToRange, initialOrder, removeAt, rotateAt, selectionFromRange, toggle } from "./page-grid";
import { parsePageRanges } from "./page-ranges";

describe("page grid helpers", () => {
  it("compacts selections into ranges", () => {
    expect(indicesToRange([])).toBe("");
    expect(indicesToRange([0])).toBe("1");
    expect(indicesToRange([4, 0, 1, 2, 7, 8, 2])).toBe("1-3,5,8-9");
  });

  it("round-trips with the shared parser", () => {
    const picked = [0, 2, 3, 4, 9];
    expect(parsePageRanges(indicesToRange(picked), 10)).toEqual(picked);
  });

  it("builds, rotates and removes in page order", () => {
    let order = initialOrder(3);
    order = rotateAt(order, 1);
    order = rotateAt(order, 1, 270);
    order = rotateAt(order, 2, -90);
    expect(order).toEqual([
      { page: 1, rotate: 0 },
      { page: 2, rotate: 0 },
      { page: 3, rotate: 270 },
    ]);
    expect(removeAt(order, 0).map((p) => p.page)).toEqual([2, 3]);
  });

  it("toggles selection", () => {
    const s = toggle(new Set([1]), 2);
    expect([...toggle(s, 1)]).toEqual([2]);
  });
});

describe("selectionFromRange", () => {
  it("empty selects nothing, all selects every page, invalid selects nothing", () => {
    expect([...selectionFromRange("", 5)]).toEqual([]);
    expect([...selectionFromRange("all", 3)]).toEqual([0, 1, 2]);
    expect([...selectionFromRange("2,9", 5)]).toEqual([]);
    expect([...selectionFromRange("2-3", 5)]).toEqual([1, 2]);
  });
});
