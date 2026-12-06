"use client";

import { Eye, EyeOff } from "lucide-react";
import { useEffect, useState } from "react";

import type { CropBox } from "@/lib/crop";
import { loadPdf, type FormField } from "@/lib/pdf-pages";

import { Cropper } from "./Cropper";
import { usePdf } from "./PageGrid";
import { useI18n } from "@/i18n/client";

export function useObjectUrl(file: File | null): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!file) return setUrl(null);
    const created = URL.createObjectURL(file);
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [file]);
  return url;
}

/** Crop area over page 1 of a PDF (same box applies to the chosen pages). */
export function PdfCropper({ file, value, disabled, onChange }: {
  file: File; value: CropBox; disabled: boolean; onChange: (box: CropBox) => void;
}) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    void loadPdf(file).then(async (pdf) => {
      const url = await pdf.render(0, 500);
      await pdf.close();
      if (active) setSrc(url);
    }, () => undefined);
    return () => { active = false; };
  }, [file]);
  return <Cropper src={src} value={value} ratio="free" disabled={disabled} onChange={onChange} />;
}

/** Inputs for each AcroForm field found by pdf.js. */
export function FormFieldsInput({ file, value, disabled, onChange }: {
  file: File; value: Record<string, string | boolean>; disabled: boolean;
  onChange: (next: Record<string, string | boolean>) => void;
}) {
  const { t } = useI18n();
  const { pdf, error } = usePdf(file);
  const [fields, setFields] = useState<FormField[] | null>(null);
  useEffect(() => {
    if (!pdf) return;
    void pdf.fields().then(setFields, () => setFields([]));
  }, [pdf]);
  if (error) return <p role="alert" className="text-sm text-danger">{error}</p>;
  if (!fields) return <p role="status" className="text-sm text-muted">{t("opt.findingFields")}</p>;
  const usable = fields.filter((f) => f.type !== "other");
  if (usable.length === 0) return <p role="alert" className="text-sm text-danger">{t("opt.noFields")}</p>;
  return (
    <div className="flex flex-col gap-3">
      {usable.map((field) => {
        const id = `field-${field.name}`;
        const current = value[field.name] ?? field.value;
        if (field.type === "checkbox") {
          return (
            <label key={field.name} htmlFor={id} className="flex min-h-touch items-center gap-3">
              <input id={id} type="checkbox" className="size-5 accent-[var(--fp-primary)]" checked={Boolean(current)}
                disabled={disabled} onChange={(e) => onChange({ ...value, [field.name]: e.target.checked })} />
              {field.name}
            </label>
          );
        }
        if (field.type === "radio") {
          return (
            <fieldset key={field.name} className="flex flex-col gap-1">
              <legend className="font-medium">{field.name}</legend>
              {field.options.map((option) => (
                <label key={option} className="flex min-h-touch items-center gap-3">
                  <input type="radio" name={id} value={option} className="size-5 accent-[var(--fp-primary)]"
                    checked={String(current) === option} disabled={disabled}
                    onChange={() => onChange({ ...value, [field.name]: option })} />
                  {option}
                </label>
              ))}
            </fieldset>
          );
        }
        return (
          <label key={field.name} htmlFor={id} className="flex flex-col gap-1 font-medium">
            {field.name}
            {field.type === "choice" && field.options.length ? (
              <select id={id} value={String(current)} disabled={disabled}
                onChange={(e) => onChange({ ...value, [field.name]: e.target.value })}
                className="min-h-touch rounded-card border border-border bg-surface px-3 font-normal">
                {field.options.map((o) => <option key={o}>{o}</option>)}
              </select>
            ) : (
              <input id={id} value={String(current)} disabled={disabled}
                onChange={(e) => onChange({ ...value, [field.name]: e.target.value })}
                className="min-h-touch rounded-card border border-border bg-surface px-3 font-normal" />
            )}
          </label>
        );
      })}
    </div>
  );
}

/** PNG/JPG picker that stores the image as a data URL (e.g. watermark image). */
export function ImageDataInput({ id, value, disabled, onChange }: {
  id: string; value: string; disabled: boolean; onChange: (dataUrl: string) => void;
}) {
  const { t } = useI18n();
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-2">
      <input id={id} type="file" accept="image/png,image/jpeg" disabled={disabled}
        className="min-h-touch text-sm file:me-3 file:min-h-touch file:rounded-card file:border-0 file:bg-surface-muted file:px-4 file:font-semibold"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (!f) return;
          if (!/^image\/(png|jpeg)$/.test(f.type)) return setError(t("opt.chooseImage"));
          if (f.size > 4 * 1024 * 1024) return setError(t("opt.imageTooBig"));
          setError(null);
          const reader = new FileReader();
          reader.onload = () => onChange(String(reader.result));
          reader.readAsDataURL(f);
        }} />
      {value && (
        // eslint-disable-next-line @next/next/no-img-element -- local preview
        <img src={value} alt={t("opt.chosenWatermark")} className="max-h-24 w-fit rounded-card border border-border bg-white p-1" />
      )}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    </div>
  );
}

/** Masked password field with a show/hide toggle. Never stored by the browser form. */
export function PasswordInput({ id, value, disabled, newPassword, describedBy, onChange }: {
  id: string; value: string; disabled: boolean; newPassword: boolean; describedBy?: string;
  onChange: (value: string) => void;
}) {
  const { t } = useI18n();
  const [visible, setVisible] = useState(false);
  return (
    <div className="flex gap-2">
      <input id={id} type={visible ? "text" : "password"} value={value} disabled={disabled}
        autoComplete={newPassword ? "new-password" : "current-password"} spellCheck={false}
        aria-describedby={describedBy} onChange={(e) => onChange(e.target.value)}
        className="min-h-touch flex-1 rounded-card border border-border bg-surface px-3 text-base" />
      <button type="button" onClick={() => setVisible((v) => !v)} aria-label={visible ? t("opt.hidePassword") : t("opt.showPassword")}
        className="grid size-touch place-items-center rounded-card border border-border bg-surface">
        {visible ? <EyeOff aria-hidden="true" className="size-5" /> : <Eye aria-hidden="true" className="size-5" />}
      </button>
    </div>
  );
}
