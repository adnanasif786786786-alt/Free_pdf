import { describe, expect, it } from "vitest";

import type { FieldObj } from "./editor-state";
import { fieldFromPdfJs } from "./pdf-pages";
import { clampField, defaultSize, fieldProblems, fromSpecs, newField, nextFieldName, toSpecs } from "./form-builder";

describe("form builder helpers", () => {
  it("names new fields without clashes", () => {
    expect(nextFieldName("text", [])).toBe("Text 1");
    expect(nextFieldName("text", ["Text 1", "Text 3"])).toBe("Text 2");
    expect(nextFieldName("radio", ["Choice 1"])).toBe("Choice 2");
  });

  it("gives choices to radio and dropdown only", () => {
    expect(newField("radio", 1, 0, 0, 0.3, 0.1, []).options).toHaveLength(2);
    expect(newField("dropdown", 1, 0, 0, 0.3, 0.1, []).options).toHaveLength(2);
    expect(newField("text", 1, 0, 0, 0.3, 0.1, []).options).toEqual([]);
  });

  it("checkboxes are square on the page", () => {
    const { width, height } = defaultSize("checkbox", 612 / 792);
    expect(width * 612).toBeCloseTo(height * 792, 5);
  });

  it("keeps fields on the page", () => {
    const f = clampField({ ...newField("text", 1, 0.9, 0.98, 0.35, 0.04, []) });
    expect(f.x + f.width).toBeLessThanOrEqual(1);
    expect(f.y + f.height).toBeLessThanOrEqual(1);
  });

  it("converts to the API shape and back", () => {
    const obj: FieldObj = { ...newField("radio", 2, 0.1, 0.1, 0.3, 0.1, []), name: "Size.x", options: [" S ", "", "M", "M"] };
    const [spec] = toSpecs([obj]);
    expect(spec).toEqual({ kind: "radio", page: 2, x: 0.1, y: 0.1, width: 0.3, height: 0.1, name: "Size x", options: ["S", "M"], value: "", multiline: false });
    expect("type" in spec!).toBe(false);
    expect(fromSpecs([spec!])[0]!.type).toBe("field");
  });

  it("reports problems the server would reject", () => {
    const a = toSpecs([{ ...newField("radio", 1, 0, 0, 0.3, 0.1, []), name: "A", options: ["Only"] }]);
    const b = toSpecs([{ ...newField("text", 1, 0, 0, 0.3, 0.1, []), name: "A" }]);
    const problems = fieldProblems([...a, ...b]);
    expect(problems).toHaveLength(2);
    expect(fieldProblems(toSpecs([newField("dropdown", 1, 0, 0, 0.3, 0.1, [])]))).toEqual([]);
  });
});

describe("fieldFromPdfJs", () => {
  it("reads radio groups from pdf.js widgets", () => {
    const widgets = [
      { type: "radiobutton", value: "Medium", exportValues: "Small" },
      { type: "radiobutton", value: "Medium", exportValues: "Medium" },
      { type: "radiobutton", value: "Medium", exportValues: "Large" },
    ];
    expect(fieldFromPdfJs("Size", widgets)).toEqual({ name: "Size", type: "radio", value: "Medium", options: ["Small", "Medium", "Large"] });
    expect(fieldFromPdfJs("Size", widgets.map((w) => ({ ...w, value: "Off" }))).value).toBe("");
    // real pdf.js output for a form made by Create PDF form: parent first, type ""
    const withParent = [{ type: "" }, ...widgets.map((w) => ({ ...w, value: "Off" }))];
    expect(fieldFromPdfJs("Size", withParent)).toEqual({ name: "Size", type: "radio", value: "", options: ["Small", "Medium", "Large"] });
  });
  it("keeps the other kinds as before", () => {
    expect(fieldFromPdfJs("A", [{ type: "checkbox", value: "Yes" }]).value).toBe(true);
    expect(fieldFromPdfJs("B", [{ type: "combobox", value: "x", items: [{ displayValue: "x" }] }])).toMatchObject({ type: "choice", options: ["x"] });
    expect(fieldFromPdfJs("C", [{ type: "text", value: "hi" }])).toMatchObject({ type: "text", value: "hi" });
  });
});

