"use client";

import { Upload } from "lucide-react";
import { useId, useRef, useState, type DragEvent } from "react";
import { useI18n } from "@/i18n/client";

export function FileDropzone({
  accept,
  multiple,
  hint,
  disabled = false,
  compact = false,
  onFiles,
}: {
  accept: string;
  multiple: boolean;
  hint: string;
  disabled?: boolean;
  compact?: boolean;
  onFiles: (files: File[]) => void;
}) {
  const { t } = useI18n();
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    const files = Array.from(event.dataTransfer.files);
    if (files.length) onFiles(files);
  }

  return (
    <label
      htmlFor={inputId}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      data-dragging={dragging || undefined}
      className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-panel border-2 border-dashed text-center transition-colors focus-within:outline focus-within:outline-3 focus-within:outline-offset-2 focus-within:outline-[var(--fp-focus)] ${
        compact ? "px-4 py-5" : "px-6 py-12"
      } ${dragging ? "border-primary bg-primary/10" : "border-border bg-surface hover:border-primary"} ${
        disabled ? "pointer-events-none opacity-50" : ""
      }`}
    >
      <Upload aria-hidden="true" className={compact ? "size-6 text-primary" : "size-10 text-primary"} />
      <span className={compact ? "font-semibold" : "text-lg font-semibold"}>
        {compact ? t("drop.addMore") : multiple ? t("drop.chooseFiles") : t("drop.chooseFile")}
      </span>
      {!compact && <span className="text-sm text-muted">{multiple ? t("drop.dropThem") : t("drop.dropIt")}</span>}
      <span className="text-xs text-muted">{hint}</span>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        className="sr-only"
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          event.target.value = ""; // allow choosing the same file again
          if (files.length) onFiles(files);
        }}
      />
    </label>
  );
}
