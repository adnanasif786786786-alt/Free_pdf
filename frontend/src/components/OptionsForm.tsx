"use client";

import { useId } from "react";

import type { CropBox } from "@/lib/crop";
import type { OrderedPage } from "@/lib/page-grid";
import { isVisible, type FieldSpec, type OptionValue, type OptionValues } from "@/lib/options-schema";

import type { EditObj, FieldObj } from "@/lib/editor-state";
import type { RedactArea } from "@/lib/options-schema";

import { Cropper } from "./Cropper";
import { FormFieldsInput, ImageDataInput, PasswordInput, PdfCropper, useObjectUrl } from "./OptionWidgets";
import { PdfEditor } from "./PdfEditor";
import { PageOrderGrid, PageSelectGrid } from "./PageGrid";
import { useI18n } from "@/i18n/client";
import { fieldProblems, fromSpecs, toSpecs, type FormFieldSpec } from "@/lib/form-builder";

export type { OptionValues };

/** Text range input + tappable page grid, kept in sync. */
function PagesField({
  id,
  label,
  help,
  value,
  file,
  disabled,
  maxLength,
  onChange,
}: {
  id: string;
  label: string;
  help?: string;
  value: string;
  file: File | null;
  disabled: boolean;
  maxLength?: number;
  onChange: (value: string) => void;
}) {
  const { t } = useI18n();
  const helpId = help ? `${id}-help` : undefined;
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      <input
        id={id}
        type="text"
        inputMode="numeric"
        value={value}
        maxLength={maxLength}
        disabled={disabled}
        aria-describedby={helpId}
        onChange={(event) => onChange(event.target.value)}
        className="min-h-touch rounded-card border border-border bg-surface px-3 text-base"
      />
      {help && (
        <p id={helpId} className="text-sm text-muted">
          {help} {t("opt.orTap")}
        </p>
      )}
      {file && (
        <PageSelectGrid file={file} value={value} disabled={disabled} onChange={onChange} />
      )}
    </div>
  );
}

export function OptionsForm({
  fields,
  values,
  file,
  disabled = false,
  onChange,
}: {
  fields: FieldSpec[];
  values: OptionValues;
  file: File | null;
  disabled?: boolean;
  onChange: (name: string, value: OptionValue) => void;
}) {
  const { t, phrase } = useI18n();
  const baseId = useId();
  const imageUrl = useObjectUrl(file && file.type.startsWith("image/") ? file : null);
  const visible = fields.filter((field) => isVisible(field, values));
  if (visible.length === 0) {
    return <p className="text-sm text-muted">{t("opt.none")}</p>;
  }
  return (
    <div className="flex flex-col gap-5">
      {visible.map((field) => {
        const id = `${baseId}-${field.name}`;
        const helpId = field.help ? `${id}-help` : undefined;
        const help = field.help && (
          <p id={helpId} className="text-sm text-muted">
            {field.help}
          </p>
        );
        if (field.kind === "pages") {
          return (
            <PagesField
              key={field.name}
              id={id}
              label={field.label}
              help={field.help}
              value={String(values[field.name] ?? "")}
              file={file}
              disabled={disabled}
              maxLength={field.maxLength}
              onChange={(value) => onChange(field.name, value)}
            />
          );
        }
        if (field.kind === "cropper") {
          return (
            <div key={field.name} className="flex flex-col gap-2">
              <p className="font-semibold">{field.label}</p>
              {file && (
                <Cropper
                  src={imageUrl}
                  value={values[field.name] as CropBox}
                  ratio={String(values.ratio ?? "free")}
                  disabled={disabled}
                  onChange={(box) => onChange(field.name, box)}
                />
              )}
            </div>
          );
        }
        if (field.kind === "form-builder") {
          const specs = (values[field.name] as FormFieldSpec[]) ?? [];
          const problems = fieldProblems(specs).map(phrase);
          return (
            <div key={field.name} className="flex flex-col gap-2">
              {file && (
                <PdfEditor
                  key={file.name + file.size}
                  file={file}
                  mode="form"
                  initial={fromSpecs(specs)}
                  disabled={disabled}
                  onChange={(objects) => onChange(field.name, toSpecs(objects.filter((o): o is FieldObj => o.type === "field")))}
                />
              )}
              <p className="text-sm text-muted">{t("field.count", { n: specs.length })}</p>
              {problems.length > 0 && (
                <ul role="alert" className="flex flex-col gap-1 text-sm text-danger">
                  {problems.map((p) => <li key={p}>{p}</li>)}
                </ul>
              )}
            </div>
          );
        }
        if (field.kind === "pdf-editor" || field.kind === "redact-areas") {
          const redact = field.kind === "redact-areas";
          const initial = redact
            ? ((values[field.name] as RedactArea[]) ?? []).map((a): EditObj => ({ type: "rect", ...a, color: "#000000", fill: "#000000", stroke_width: 2, opacity: 1 }))
            : ((values[field.name] as EditObj[]) ?? []);
          return (
            <div key={field.name} className="flex flex-col gap-2">
              {redact && <p className="font-semibold">{t("opt.orDraw")}</p>}
              {file && (
                <PdfEditor
                  key={file.name + file.size}
                  file={file}
                  mode={redact ? "redact" : field.mode}
                  initial={initial}
                  disabled={disabled}
                  onChange={(objects) =>
                    onChange(field.name, redact
                      ? objects.filter((o) => o.type === "rect").map((o) => ({ page: o.page, x: o.x, y: o.y, width: o.width, height: o.height }))
                      : objects)
                  }
                />
              )}
            </div>
          );
        }
        if (field.kind === "form-fields") {
          return (
            <div key={field.name} className="flex flex-col gap-2">
              <p className="font-semibold">{t("opt.formFields")}</p>
              {file && (
                <FormFieldsInput file={file} value={(values[field.name] as Record<string, string | boolean>) ?? {}}
                  disabled={disabled} onChange={(next) => onChange(field.name, next)} />
              )}
            </div>
          );
        }
        if (field.kind === "pdf-cropper") {
          return (
            <div key={field.name} className="flex flex-col gap-2">
              <p className="font-semibold">{field.label}</p>
              {file && <PdfCropper file={file} value={values[field.name] as CropBox} disabled={disabled} onChange={(box) => onChange(field.name, box)} />}
            </div>
          );
        }
        if (field.kind === "image-data" || field.kind === "password") {
          return (
            <div key={field.name} className="flex flex-col gap-1">
              <label htmlFor={id} className="font-semibold">{field.label}</label>
              {field.kind === "image-data" ? (
                <ImageDataInput id={id} value={String(values[field.name] ?? "")} disabled={disabled} onChange={(v) => onChange(field.name, v)} />
              ) : (
                <PasswordInput id={id} value={String(values[field.name] ?? "")} disabled={disabled} newPassword={field.newPassword}
                  describedBy={helpId} onChange={(v) => onChange(field.name, v)} />
              )}
              {help}
            </div>
          );
        }
        if (field.kind === "slider") {
          return (
            <div key={field.name} className="flex flex-col gap-1">
              <label htmlFor={id} className="flex justify-between font-semibold">
                <span>{field.label}</span>
                <span className="text-primary">{String(values[field.name])}</span>
              </label>
              <input
                id={id}
                type="range"
                min={field.min}
                max={field.max}
                value={Number(values[field.name])}
                disabled={disabled}
                aria-describedby={helpId}
                onChange={(event) => onChange(field.name, Number(event.target.value))}
                className="h-touch w-full accent-[var(--fp-primary)]"
              />
              {help}
            </div>
          );
        }
        if (field.kind === "color") {
          return (
            <div key={field.name} className="flex flex-col gap-1">
              <label htmlFor={id} className="font-semibold">
                {field.label}
              </label>
              <div className="flex items-center gap-3">
                <input
                  id={id}
                  type="color"
                  value={String(values[field.name])}
                  disabled={disabled}
                  aria-describedby={helpId}
                  onChange={(event) => onChange(field.name, event.target.value)}
                  className="h-touch w-16 cursor-pointer rounded-card border border-border bg-surface"
                />
                <span className="font-mono text-sm text-muted">{String(values[field.name])}</span>
              </div>
              {help}
            </div>
          );
        }
        if (field.kind === "page-order") {
          return (
            <div key={field.name} className="flex flex-col gap-2">
              <p className="font-semibold">{field.label}</p>
              {help}
              {file && (
                <PageOrderGrid
                  file={file}
                  value={(values[field.name] as OrderedPage[] | undefined) ?? []}
                  disabled={disabled}
                  onChange={(next) => onChange(field.name, next)}
                />
              )}
            </div>
          );
        }
        if (field.kind === "choice" && field.choices.length > 6) {
          return (
            <div key={field.name} className="flex flex-col gap-1">
              <label htmlFor={id} className="font-semibold">
                {field.label}
              </label>
              <select
                id={id}
                value={String(values[field.name])}
                disabled={disabled}
                aria-describedby={helpId}
                onChange={(event) => {
                  const choice = field.choices.find((c) => String(c.value) === event.target.value);
                  if (choice) onChange(field.name, choice.value);
                }}
                className="min-h-touch rounded-card border border-border bg-surface px-3 text-base"
              >
                {field.choices.map((choice) => (
                  <option key={String(choice.value)} value={String(choice.value)}>
                    {choice.label}
                  </option>
                ))}
              </select>
              {help}
            </div>
          );
        }
        if (field.kind === "choice") {
          return (
            <fieldset key={field.name} disabled={disabled} aria-describedby={helpId}>
              <legend className="mb-2 font-semibold">{field.label}</legend>
              <div className="flex flex-wrap gap-2">
                {field.choices.map((choice) => {
                  const checked = values[field.name] === choice.value;
                  return (
                    <label
                      key={String(choice.value)}
                      className={`inline-flex min-h-touch cursor-pointer items-center rounded-card border px-4 font-medium has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--fp-focus)] ${
                        checked ? "border-primary bg-primary text-on-primary" : "border-border bg-surface"
                      }`}
                    >
                      <input
                        type="radio"
                        name={id}
                        className="sr-only"
                        checked={checked}
                        onChange={() => onChange(field.name, choice.value)}
                      />
                      {choice.label}
                    </label>
                  );
                })}
              </div>
              {help}
            </fieldset>
          );
        }
        if (field.kind === "boolean") {
          return (
            <div key={field.name}>
              <label htmlFor={id} className="flex min-h-touch cursor-pointer items-center gap-3 font-semibold">
                <input
                  id={id}
                  type="checkbox"
                  className="size-5 accent-[var(--fp-primary)]"
                  checked={Boolean(values[field.name])}
                  disabled={disabled}
                  aria-describedby={helpId}
                  onChange={(event) => onChange(field.name, event.target.checked)}
                />
                {field.label}
              </label>
              {help}
            </div>
          );
        }
        return (
          <div key={field.name} className="flex flex-col gap-1">
            <label htmlFor={id} className="font-semibold">
              {field.label}
            </label>
            <input
              id={id}
              type={field.kind === "number" ? "number" : "text"}
              inputMode={field.kind === "number" ? "decimal" : undefined}
              min={field.kind === "number" ? field.min : undefined}
              max={field.kind === "number" ? field.max : undefined}
              step={field.kind === "number" ? field.step : undefined}
              maxLength={field.kind === "text" ? field.maxLength : undefined}
              value={String(values[field.name] ?? "")}
              disabled={disabled}
              aria-describedby={helpId}
              onChange={(event) =>
                onChange(
                  field.name,
                  field.kind === "number" ? Number(event.target.value) : event.target.value,
                )
              }
              className="min-h-touch rounded-card border border-border bg-surface px-3 text-base"
            />
            {help}
          </div>
        );
      })}
    </div>
  );
}
