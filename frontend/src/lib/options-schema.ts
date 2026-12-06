/** Turn a tool's JSON Schema (from Pydantic) into simple form field specs. */
import type { CropBox } from "./crop";
import type { EditObj } from "./editor-state";
import type { FormFieldSpec } from "./form-builder";
import type { OrderedPage } from "./page-grid";

export interface RedactArea { page: number; x: number; y: number; width: number; height: number }
export type OptionValue =
  | string | number | boolean | OrderedPage[] | CropBox | EditObj[] | RedactArea[] | FormFieldSpec[]
  | Record<string, string | boolean>;
export type OptionValues = Record<string, OptionValue>;

/** Show a field only when other fields have these values ("x-show-if"). */
export type ShowIf = Record<string, string | number | boolean>;

type BaseField = { name: string; label: string; help?: string; showIf?: ShowIf };

export type FieldSpec = BaseField & (
  | { kind: "choice"; choices: { value: string | number; label: string }[]; default: string | number }
  | { kind: "text"; default: string; maxLength?: number }
  | { kind: "pages"; default: string; maxLength?: number }
  | { kind: "page-order"; default: OrderedPage[] }
  | { kind: "number"; default: number; min?: number; max?: number; step?: number }
  | { kind: "slider"; default: number; min: number; max: number }
  | { kind: "color"; default: string }
  | { kind: "cropper"; default: CropBox }
  | { kind: "pdf-cropper"; default: CropBox }
  | { kind: "pdf-editor"; mode: "edit" | "sign"; default: EditObj[] }
  | { kind: "redact-areas"; default: RedactArea[] }
  | { kind: "form-builder"; default: FormFieldSpec[] }
  | { kind: "form-fields"; default: Record<string, string | boolean> }
  | { kind: "image-data"; default: string }
  | { kind: "password"; default: string; newPassword: boolean }
  | { kind: "boolean"; default: boolean }
);

interface SchemaProperty {
  title?: string;
  description?: string;
  type?: string;
  enum?: (string | number)[];
  const?: string | number;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  exclusiveMinimum?: number;
  exclusiveMaximum?: number;
  maxLength?: number;
  anyOf?: SchemaProperty[];
  format?: string;
  "x-widget"?: string;
  "x-choice-labels"?: Record<string, string>;
  "x-show-if"?: ShowIf;
}

function humanize(name: string): string {
  const text = name.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function fieldsFromSchema(schema: Record<string, unknown>): FieldSpec[] {
  const properties = (schema.properties ?? {}) as Record<string, SchemaProperty>;
  const fields: FieldSpec[] = [];
  for (const [name, prop] of Object.entries(properties)) {
    if (prop["x-widget"] === "hidden") continue;
    const base: BaseField = { name, label: prop.title ?? humanize(name), help: prop.description };
    if (prop["x-show-if"]) base.showIf = prop["x-show-if"];
    const widget = prop["x-widget"];
    if (prop.enum && prop.enum.length > 0) {
      const labels = prop["x-choice-labels"] ?? {};
      fields.push({
        ...base,
        kind: "choice",
        choices: prop.enum.map((value) => ({ value, label: labels[String(value)] ?? String(value) })),
        default: (prop.default as string | number | undefined) ?? prop.enum[0]!,
      });
    } else if (widget === "pdf-editor" || widget === "pdf-signer") {
      fields.push({ ...base, kind: "pdf-editor", mode: widget === "pdf-signer" ? "sign" : "edit", default: [] });
    } else if (widget === "form-builder") {
      fields.push({ ...base, kind: "form-builder", default: [] });
    } else if (widget === "redact-areas") {
      fields.push({ ...base, kind: "redact-areas", default: [] });
    } else if (widget === "form-fields") {
      fields.push({ ...base, kind: "form-fields", default: {} });
    } else if (widget === "pdf-cropper") {
      fields.push({ ...base, kind: "pdf-cropper", default: { x: 0, y: 0, width: 1, height: 1 } });
    } else if (widget === "image-data") {
      fields.push({ ...base, kind: "image-data", default: "" });
    } else if (widget === "password") {
      fields.push({ ...base, kind: "password", default: "", newPassword: /open|new|owner/i.test(base.label) });
    } else if (widget === "cropper") {
      fields.push({ ...base, kind: "cropper", default: { x: 0, y: 0, width: 1, height: 1 } });
    } else if (widget === "slider" && (prop.type === "integer" || prop.type === "number")) {
      fields.push({
        ...base,
        kind: "slider",
        default: typeof prop.default === "number" ? prop.default : 0,
        min: prop.minimum ?? 0,
        max: prop.maximum ?? 100,
      });
    } else if (widget === "color") {
      fields.push({ ...base, kind: "color", default: typeof prop.default === "string" ? prop.default : "#ffffff" });
    } else if (widget === "page-order") {
      fields.push({ ...base, kind: "page-order", default: [] });
    } else if (prop.type === "boolean") {
      fields.push({ ...base, kind: "boolean", default: Boolean(prop.default) });
    } else if (prop.type === "integer" || prop.type === "number") {
      fields.push({
        ...base,
        kind: "number",
        default: typeof prop.default === "number" ? prop.default : 0,
        min: prop.minimum ?? (prop.exclusiveMinimum !== undefined ? prop.exclusiveMinimum : undefined),
        max: prop.maximum ?? prop.exclusiveMaximum,
        step: prop.type === "integer" ? 1 : undefined,
      });
    } else if (prop.type === "string") {
      fields.push({
        ...base,
        kind: widget === "page-select" ? "pages" : "text",
        default: typeof prop.default === "string" ? prop.default : "",
        maxLength: prop.maxLength,
      });
    }
  }
  return fields;
}

export function defaultValues(fields: FieldSpec[]): OptionValues {
  return Object.fromEntries(fields.map((f) => [f.name, f.default]));
}

export function isVisible(field: FieldSpec, values: OptionValues): boolean {
  if (!field.showIf) return true;
  return Object.entries(field.showIf).every(([key, expected]) => values[key] === expected);
}

/** Only send options for visible fields; hidden ones keep server defaults. */
export function visibleValues(fields: FieldSpec[], values: OptionValues): OptionValues {
  return Object.fromEntries(
    fields.filter((f) => isVisible(f, values)).map((f) => [f.name, values[f.name] ?? f.default]),
  );
}

/** Translate labels, help and choice labels (the schema's text is English). */
export function localizeFields(fields: FieldSpec[], phrase: (english: string) => string): FieldSpec[] {
  return fields.map((field) => {
    const base = { ...field, label: phrase(field.label), help: field.help === undefined ? undefined : phrase(field.help) };
    if (base.kind === "choice") {
      return { ...base, choices: base.choices.map((c) => ({ ...c, label: phrase(c.label) })) };
    }
    return base;
  }) as FieldSpec[];
}

