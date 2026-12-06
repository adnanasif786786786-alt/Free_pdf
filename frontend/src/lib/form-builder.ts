/** Helpers for Create PDF form: defaults for new fields and the shape the API expects. */
import type { FieldKind, FieldObj } from "./editor-state";

/** What the server's CreateFormOptions.fields items look like. */
export interface FormFieldSpec {
  kind: FieldKind;
  page: number; x: number; y: number; width: number; height: number;
  name: string; options: string[]; value: string; multiline: boolean;
}

const BASE_NAMES: Record<FieldKind, string> = { text: "Text", checkbox: "Checkbox", radio: "Choice", dropdown: "Dropdown" };

/** "Text 1", "Text 2"… skipping names already used. */
export function nextFieldName(kind: FieldKind, existing: string[]): string {
  const used = new Set(existing);
  for (let n = 1; ; n++) {
    const name = `${BASE_NAMES[kind]} ${n}`;
    if (!used.has(name)) return name;
  }
}

/** Size used when a field is placed with a tap instead of a drag. `aspect` = page width / height. */
export function defaultSize(kind: FieldKind, aspect: number): { width: number; height: number } {
  switch (kind) {
    case "checkbox": return { width: 0.04, height: 0.04 * aspect };
    case "radio": return { width: 0.3, height: 0.09 };
    case "dropdown": return { width: 0.3, height: 0.035 };
    default: return { width: 0.35, height: 0.035 };
  }
}

export function newField(kind: FieldKind, page: number, x: number, y: number, width: number, height: number, existingNames: string[]): FieldObj {
  return {
    type: "field", kind, page, x, y, width, height,
    name: nextFieldName(kind, existingNames),
    options: kind === "radio" || kind === "dropdown" ? ["Option 1", "Option 2"] : [],
    value: "", multiline: false,
  };
}

/** Keep a field on the page (fractions 0..1). */
export function clampField(f: FieldObj): FieldObj {
  const width = Math.min(Math.max(f.width, 0.01), 1);
  const height = Math.min(Math.max(f.height, 0.01), 1);
  return { ...f, width, height, x: Math.min(Math.max(f.x, 0), 1 - width), y: Math.min(Math.max(f.y, 0), 1 - height) };
}

export function toSpecs(objects: FieldObj[]): FormFieldSpec[] {
  return objects.map(({ type: _type, ...rest }) => {
    const f = clampField({ type: "field", ...rest });
    const options = f.options.map((o) => o.trim()).filter(Boolean);
    return {
      kind: f.kind, page: f.page, x: f.x, y: f.y, width: f.width, height: f.height,
      name: f.name.trim().replace(/\./g, " ") || nextFieldName(f.kind, []),
      options: [...new Set(options)],
      value: f.value, multiline: f.multiline,
    };
  });
}

export function fromSpecs(specs: FormFieldSpec[]): FieldObj[] {
  return specs.map((s) => ({ type: "field", ...s }));
}

/** Problems to fix before sending (the server checks the same rules). */
export function fieldProblems(specs: FormFieldSpec[]): string[] {
  const problems: string[] = [];
  const seen = new Set<string>();
  for (const s of specs) {
    if (seen.has(s.name)) problems.push(`Two fields are called "${s.name}". Give each field its own name.`);
    seen.add(s.name);
    if (s.kind === "radio" && s.options.length < 2) problems.push(`"${s.name}" needs at least two choices.`);
    if (s.kind === "dropdown" && s.options.length < 1) problems.push(`"${s.name}" needs at least one choice.`);
  }
  return problems;
}
