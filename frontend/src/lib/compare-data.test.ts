import { describe, expect, it } from "vitest";

import { boxesOnPage, isCompareData, pagesFor, type CompareData } from "./compare-data";

const data: CompareData = {
  version: 1, method: "words", truncated: false,
  counts: { added: 1, removed: 0, changed: 1 },
  pages: { old: [[600, 800], [600, 800]], new: [[600, 800], [600, 800], [600, 800]] },
  changes: [
    { id: 1, type: "changed", old: { text: "30", page: 1, boxes: [[1, 0.1, 0.1, 0.2, 0.12]] }, new: { text: "45", page: 1, boxes: [[1, 0.1, 0.1, 0.2, 0.12]] } },
    { id: 2, type: "added", old: { text: "", page: null, boxes: [] }, new: { text: "Late fee", page: 3, boxes: [[3, 0.1, 0.5, 0.4, 0.52]] } },
  ],
};

describe("compare data", () => {
  it("recognizes the format", () => {
    expect(isCompareData(data)).toBe(true);
    expect(isCompareData({ version: 2 })).toBe(false);
    expect(isCompareData(null)).toBe(false);
  });

  it("lists boxes per side and page", () => {
    expect(boxesOnPage(data, "old", 1).map((b) => b.id)).toEqual([1]);
    expect(boxesOnPage(data, "new", 3)).toEqual([{ id: 2, type: "added", box: [3, 0.1, 0.5, 0.4, 0.52] }]);
    expect(boxesOnPage(data, "old", 3)).toEqual([]);
  });

  it("picks pages for a change, clamped to each document", () => {
    const counts = { old: 2, new: 3 };
    expect(pagesFor(data.changes[0], { old: 2, new: 2 }, counts)).toEqual({ old: 1, new: 1 });
    // addition on new page 3: old side follows but old has only 2 pages
    expect(pagesFor(data.changes[1], { old: 1, new: 1 }, counts)).toEqual({ old: 2, new: 3 });
    expect(pagesFor(undefined, { old: 2, new: 1 }, counts)).toEqual({ old: 2, new: 1 });
  });
});
