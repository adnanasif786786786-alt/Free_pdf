import { describe, expect, it } from "vitest";

import { editorReducer, emptyEditor, moved, rectFrom, type EditObj } from "./editor-state";

const text: EditObj = { type: "text", page: 1, x: 0.1, y: 0.1, text: "Hi", size: 14, color: "#000000", font: "sans" };

describe("editor state", () => {
  it("adds, selects, deletes with undo/redo", () => {
    let s = editorReducer(emptyEditor, { type: "add", object: text });
    expect(s.selected).toBe(0);
    s = editorReducer(s, { type: "delete", index: 0 });
    expect(s.objects).toEqual([]);
    s = editorReducer(s, { type: "undo" });
    expect(s.objects).toEqual([text]);
    s = editorReducer(s, { type: "undo" });
    expect(s.objects).toEqual([]);
    s = editorReducer(s, { type: "redo" });
    expect(s.objects).toEqual([text]);
  });

  it("only the committing update of a drag enters history", () => {
    let s = editorReducer(emptyEditor, { type: "add", object: text });
    s = editorReducer(s, { type: "update", index: 0, patch: { x: 0.2 }, commit: true });
    s = editorReducer(s, { type: "update", index: 0, patch: { x: 0.3 } });
    s = editorReducer(s, { type: "update", index: 0, patch: { x: 0.4 } });
    expect(s.past).toHaveLength(2);
    s = editorReducer(s, { type: "undo" });
    expect((s.objects[0] as typeof text).x).toBe(0.1);
  });

  it("moves objects inside the page and normalizes drag rectangles", () => {
    expect(moved(text, 2, -1)).toEqual({ x: 1, y: 0 });
    const path: EditObj = { type: "path", page: 1, points: [[0.5, 0.5], [0.6, 0.6]], color: "#000000", stroke_width: 2 };
    expect(moved(path, 0.1, 0)).toEqual({ points: [[0.6, 0.5], [0.7, 0.6]] });
    expect(rectFrom(0.5, 0.6, 0.2, 0.1)).toEqual({ x: 0.2, y: 0.1, width: 0.3, height: 0.5 });
  });
});
