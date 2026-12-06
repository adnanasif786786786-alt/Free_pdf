import { describe, expect, it } from "vitest";

import { defaultValues, fieldsFromSchema, isVisible, localizeFields, visibleValues } from "./options-schema";

const rotateSchema = {
  type: "object",
  properties: {
    angle: {
      enum: [90, 180, 270], type: "integer", default: 90, title: "Rotation",
      "x-choice-labels": { "90": "Right 90°", "270": "Left 90°" },
    },
    pages: { type: "string", default: "all", title: "Pages", maxLength: 500 },
    flatten: { type: "boolean", default: true },
    quality: { type: "integer", minimum: 1, maximum: 100, default: 80, title: "Quality" },
    secret: { type: "string", "x-widget": "hidden" },
  },
};

describe("fieldsFromSchema", () => {
  it("maps Pydantic schema properties to fields", () => {
    const fields = fieldsFromSchema(rotateSchema);
    expect(fields.map((f) => [f.kind, f.name])).toEqual([
      ["choice", "angle"],
      ["text", "pages"],
      ["boolean", "flatten"],
      ["number", "quality"],
    ]);
    expect(fields[0]).toMatchObject({ label: "Rotation", default: 90 });
    expect(fields[0]?.kind === "choice" && fields[0].choices).toEqual([
      { value: 90, label: "Right 90°" },
      { value: 180, label: "180" },
      { value: 270, label: "Left 90°" },
    ]);
    expect(fields[2]).toMatchObject({ label: "Flatten" });
    expect(fields[3]).toMatchObject({ min: 1, max: 100, step: 1 });
    expect(defaultValues(fields)).toEqual({ angle: 90, pages: "all", flatten: true, quality: 80 });
  });

  it("handles tools without options", () => {
    expect(fieldsFromSchema({ type: "object", properties: {} })).toEqual([]);
  });
});

describe("widgets and conditional fields", () => {
  const schema = {
    properties: {
      mode: { enum: ["ranges", "every"], default: "ranges", type: "string" },
      ranges: { type: "string", default: "1", "x-show-if": { mode: "ranges" }, "x-widget": "page-select" },
      every: { type: "integer", default: 2, "x-show-if": { mode: "every" } },
      order: { type: "array", "x-widget": "page-order" },
    },
  };

  it("maps page widgets", () => {
    const kinds = fieldsFromSchema(schema).map((f) => f.kind);
    expect(kinds).toEqual(["choice", "pages", "number", "page-order"]);
  });

  it("shows and sends only matching fields", () => {
    const fields = fieldsFromSchema(schema);
    const values = { ...defaultValues(fields), mode: "every" };
    expect(fields.filter((f) => isVisible(f, values)).map((f) => f.name)).toEqual(["mode", "every", "order"]);
    expect(visibleValues(fields, values)).toEqual({ mode: "every", every: 2, order: [] });
  });
});

describe("image widgets", () => {
  it("maps slider, color and cropper", () => {
    const fields = fieldsFromSchema({
      properties: {
        quality: { type: "integer", minimum: 1, maximum: 100, default: 75, "x-widget": "slider" },
        background: { type: "string", default: "#ffffff", "x-widget": "color" },
        box: { $ref: "#/$defs/CropBox", "x-widget": "cropper" },
      },
    });
    expect(fields.map((f) => f.kind)).toEqual(["slider", "color", "cropper"]);
    expect(fields[0]).toMatchObject({ min: 1, max: 100, default: 75 });
    expect(defaultValues(fields).box).toEqual({ x: 0, y: 0, width: 1, height: 1 });
  });
});

describe("localizeFields", () => {
  it("translates labels, help and choice labels but keeps values", () => {
    const fields = [
      { kind: "choice", name: "angle", label: "Rotation", help: "Turn pages", default: 90, choices: [{ value: 90, label: "Right 90°" }] },
      { kind: "boolean", name: "x", label: "Keep layout", default: false },
    ] as const;
    const out = localizeFields([...fields] as never, (s) => `UR:${s}`);
    expect(out[0]).toMatchObject({ label: "UR:Rotation", help: "UR:Turn pages", choices: [{ value: 90, label: "UR:Right 90°" }] });
    expect(out[1]).toMatchObject({ label: "UR:Keep layout", help: undefined, default: false });
  });
});

