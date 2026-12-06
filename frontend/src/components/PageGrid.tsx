"use client";

import { ArrowLeft, ArrowRight, GripVertical, RotateCw, Trash2 } from "lucide-react";
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";

import { moveItem } from "@/lib/files";
import { indicesToRange, initialOrder, removeAt, rotateAt, selectionFromRange, toggle, type OrderedPage } from "@/lib/page-grid";
import { loadPdf, PdfLoadError, type LoadedPdf } from "@/lib/pdf-pages";
import { useI18n } from "@/i18n/client";

const THUMB_WIDTH = 120;

/** Loads the PDF once (shared by the page grid, editor and form filler). */
export function usePdf(file: File | null) {
  const i18n = useI18n();
  const [pdf, setPdf] = useState<LoadedPdf | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!file) return;
    let active = true;
    let loaded: LoadedPdf | null = null;
    setPdf(null);
    setError(null);
    loadPdf(file)
      .then((result) => {
        loaded = result;
        if (active) setPdf(result);
        else void result.close();
      })
      .catch((e: unknown) => {
        if (active) setError(e instanceof PdfLoadError ? i18n.phrase(e.message) : i18n.t("grid.previewFailed"));
      });
    return () => {
      active = false;
      void loaded?.close();
    };
  }, [file]);
  return { pdf, error };
}

function PageImage({ pdf, index, rotate = 0 }: { pdf: LoadedPdf; index: number; rotate?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    let active = true;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          observer.disconnect();
          void pdf.render(index, THUMB_WIDTH).then((url) => active && setSrc(url), () => undefined);
        }
      },
      { rootMargin: "200px" },
    );
    observer.observe(node);
    return () => {
      active = false;
      observer.disconnect();
    };
  }, [pdf, index]);
  return (
    <div ref={ref} className="grid aspect-[3/4] w-full place-items-center overflow-hidden rounded-sm bg-surface-muted">
      {src && (
        // eslint-disable-next-line @next/next/no-img-element -- rendered page preview
        <img
          src={src}
          alt=""
          className="max-h-full max-w-full object-contain transition-transform"
          // Sideways pages must fit the portrait frame: shrink by its 3:4 ratio.
          style={{ transform: `rotate(${rotate}deg)${rotate % 180 ? " scale(0.75)" : ""}` }}
        />
      )}
    </div>
  );
}

function Status({ text, tone = "muted" }: { text: string; tone?: "muted" | "danger" }) {
  return (
    <p role={tone === "danger" ? "alert" : "status"} className={`text-sm ${tone === "danger" ? "text-danger" : "text-muted"}`}>
      {text}
    </p>
  );
}

/** Tap pages to pick them; reads and writes the same text range as the input. */
export function PageSelectGrid({
  file,
  value,
  onChange,
  disabled = false,
}: {
  file: File;
  value: string;
  onChange: (range: string) => void;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const { pdf, error } = usePdf(file);
  if (error) return <Status text={error} tone="danger" />;
  if (!pdf) return <Status text={t("grid.loading")} />;
  const selected = selectionFromRange(value, pdf.pageCount);
  const set = (next: Set<number>) => onChange(indicesToRange(next));
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted">
          {t("grid.selected", { n: selected.size, total: pdf.pageCount })}
        </span>
        <button type="button" disabled={disabled} className="min-h-touch rounded-card px-3 font-medium text-primary hover:bg-surface-muted"
          onClick={() => onChange("all")}>
          {t("grid.selectAll")}
        </button>
        <button type="button" disabled={disabled} className="min-h-touch rounded-card px-3 font-medium text-primary hover:bg-surface-muted"
          onClick={() => set(new Set())}>
          {t("grid.clear")}
        </button>
      </div>
      <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4 md:grid-cols-6">
        {Array.from({ length: pdf.pageCount }, (_, index) => {
          const isOn = selected.has(index);
          return (
            <li key={index}>
              <button
                type="button"
                disabled={disabled}
                aria-pressed={isOn}
                aria-label={t("grid.page", { n: index + 1 })}
                onClick={() => set(toggle(selected, index))}
                className={`flex w-full flex-col items-center gap-1 rounded-card border-2 p-1.5 ${
                  isOn ? "border-primary bg-primary/10" : "border-transparent hover:border-border"
                }`}
              >
                <PageImage pdf={pdf} index={index} />
                <span className={`text-xs font-medium ${isOn ? "text-primary" : "text-muted"}`}>{index + 1}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Reorder (drag or buttons), rotate and remove pages. */
export function PageOrderGrid({
  file,
  value,
  onChange,
  disabled = false,
}: {
  file: File;
  value: OrderedPage[];
  onChange: (next: OrderedPage[]) => void;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const { pdf, error } = usePdf(file);
  const [dragFrom, setDragFrom] = useState<number | null>(null);
  const listRef = useRef<HTMLUListElement>(null);

  useEffect(() => {
    if (pdf && value.length === 0) onChange(initialOrder(pdf.pageCount));
    // Only when a new document loads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pdf]);

  if (error) return <Status text={error} tone="danger" />;
  if (!pdf) return <Status text={t("grid.loading")} />;

  function indexAt(x: number, y: number): number | null {
    const el = document.elementFromPoint(x, y)?.closest<HTMLElement>("[data-order-index]");
    return el && listRef.current?.contains(el) ? Number(el.dataset.orderIndex) : null;
  }

  function onPointerDown(event: ReactPointerEvent, index: number) {
    if (disabled) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragFrom(index);
  }

  function onPointerMove(event: ReactPointerEvent) {
    if (dragFrom === null) return;
    const over = indexAt(event.clientX, event.clientY);
    if (over !== null && over !== dragFrom) {
      onChange(moveItem(value, dragFrom, over));
      setDragFrom(over);
    }
  }

  const iconButton =
    "grid size-touch shrink-0 place-items-center rounded-card text-muted hover:bg-surface-muted hover:text-text disabled:opacity-30";

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted">
          {value.length} of {pdf.pageCount} pages kept
        </span>
        <button type="button" disabled={disabled} className="min-h-touch rounded-card px-3 font-medium text-primary hover:bg-surface-muted"
          onClick={() => onChange(initialOrder(pdf.pageCount))}>
          Reset
        </button>
      </div>
      <ul ref={listRef} aria-label={t("grid.order")} className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
        {value.map((item, index) => (
          <li
            key={`${item.page}-${index}`}
            data-order-index={index}
            className={`flex flex-col gap-1 rounded-card border bg-surface p-2 ${
              dragFrom === index ? "border-primary shadow-card" : "border-border"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-muted">Page {item.page}</span>
              <span
                role="button"
                tabIndex={-1}
                aria-label={t("grid.drag", { n: item.page })}
                onPointerDown={(e) => onPointerDown(e, index)}
                onPointerMove={onPointerMove}
                onPointerUp={() => setDragFrom(null)}
                onPointerCancel={() => setDragFrom(null)}
                className="grid size-touch cursor-grab touch-none place-items-center text-muted active:cursor-grabbing"
              >
                <GripVertical aria-hidden="true" className="size-5" />
              </span>
            </div>
            <PageImage pdf={pdf} index={item.page - 1} rotate={item.rotate} />
            {/* 2×2 so every button keeps a full 44px touch target, even on narrow cards. */}
            <div className="grid grid-cols-2 place-items-center gap-1">
              <button type="button" className={iconButton} disabled={disabled || index === 0}
                aria-label={t("grid.earlier", { n: item.page })} onClick={() => onChange(moveItem(value, index, index - 1))}>
                <ArrowLeft aria-hidden="true" className="size-5 rtl:-scale-x-100" />
              </button>
              <button type="button" className={iconButton} disabled={disabled}
                aria-label={t("grid.rotate", { n: item.page })} onClick={() => onChange(rotateAt(value, index))}>
                <RotateCw aria-hidden="true" className="size-5" />
              </button>
              <button type="button" className={iconButton} disabled={disabled || value.length === 1}
                aria-label={t("grid.remove", { n: item.page })} onClick={() => onChange(removeAt(value, index))}>
                <Trash2 aria-hidden="true" className="size-5" />
              </button>
              <button type="button" className={iconButton} disabled={disabled || index === value.length - 1}
                aria-label={t("grid.later", { n: item.page })} onClick={() => onChange(moveItem(value, index, index + 1))}>
                <ArrowRight aria-hidden="true" className="size-5 rtl:-scale-x-100" />
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
