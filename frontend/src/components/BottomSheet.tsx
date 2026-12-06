"use client";

import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { useI18n } from "@/i18n/client";

/** Mobile settings sheet using the native <dialog> (focus trap, Esc, inert background). */
export function BottomSheet({ open, title, onClose, children }: {
  open: boolean; title: string; onClose: () => void; children: ReactNode;
}) {
  const { t } = useI18n();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      className="fp-sheet m-0 mt-auto max-h-[85dvh] w-full max-w-none rounded-t-panel bg-surface p-0 text-text backdrop:bg-black/50"
    >
      <div className="sticky top-0 flex items-center justify-between border-b border-border bg-surface px-4 py-2">
        <span aria-hidden="true" className="absolute left-1/2 top-1.5 h-1 w-10 -translate-x-1/2 rounded-full bg-border" />
        <h2 className="pt-2 text-lg font-bold">{title}</h2>
        <button type="button" onClick={onClose} aria-label={t("sheet.close")} className="grid size-touch place-items-center rounded-card hover:bg-surface-muted">
          <X aria-hidden="true" className="size-5" />
        </button>
      </div>
      <div className="p-4 pb-8">{children}</div>
    </dialog>
  );
}
