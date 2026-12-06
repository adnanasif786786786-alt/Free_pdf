"use client";

import {
  ChevronLeft, ChevronRight, Circle, CircleDot, Highlighter, ImagePlus, List, MousePointer2, PenTool, Redo2,
  Signature, Square, SquareCheck, TextCursorInput, Trash2, Type, Undo2, ZoomIn, ZoomOut, type LucideIcon,
} from "lucide-react";
import { useEffect, useReducer, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";

import {
  bounds, editorReducer, emptyEditor, moved, rectFrom,
  type BoxObj, type EditObj, type EditTool, type FieldKind, type FieldObj,
} from "@/lib/editor-state";
import { clampField, defaultSize, newField } from "@/lib/form-builder";

import { usePdf } from "./PageGrid";
import { SignaturePad } from "./SignaturePad";
import { useI18n } from "@/i18n/client";
import type { MessageKey } from "@/i18n";

export type EditorMode = "edit" | "sign" | "redact" | "form";

const TOOLS: Record<EditorMode, { tool: EditTool | "signature"; icon: LucideIcon; label: MessageKey }[]> = {
  edit: [
    { tool: "select", icon: MousePointer2, label: "editor.select" },
    { tool: "text", icon: Type, label: "editor.text" },
    { tool: "rect", icon: Square, label: "editor.rect" },
    { tool: "ellipse", icon: Circle, label: "editor.ellipse" },
    { tool: "highlight", icon: Highlighter, label: "editor.highlight" },
    { tool: "draw", icon: PenTool, label: "editor.draw" },
    { tool: "image", icon: ImagePlus, label: "editor.image" },
    { tool: "signature", icon: Signature, label: "editor.signature" },
  ],
  sign: [
    { tool: "select", icon: MousePointer2, label: "editor.select" },
    { tool: "signature", icon: Signature, label: "editor.signature" },
    { tool: "text", icon: Type, label: "editor.textSign" },
  ],
  redact: [
    { tool: "select", icon: MousePointer2, label: "editor.select" },
    { tool: "rect", icon: Square, label: "editor.redactBox" },
  ],
  form: [
    { tool: "select", icon: MousePointer2, label: "editor.select" },
    { tool: "field-text", icon: TextCursorInput, label: "field.text" },
    { tool: "field-checkbox", icon: SquareCheck, label: "field.checkbox" },
    { tool: "field-radio", icon: CircleDot, label: "field.radio" },
    { tool: "field-dropdown", icon: List, label: "field.dropdown" },
  ],
};

const FIELD_TOOLS: Partial<Record<EditTool, FieldKind>> = {
  "field-text": "text", "field-checkbox": "checkbox", "field-radio": "radio", "field-dropdown": "dropdown",
};

type Gesture =
  | { kind: "create"; x0: number; y0: number; index: number }
  | { kind: "draw"; index: number }
  | { kind: "move"; index: number; x0: number; y0: number; start: EditObj; committed: boolean }
  | { kind: "resize"; index: number; x0: number; y0: number; start: BoxObj };

function readImage(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    if (!/^image\/(png|jpeg)$/.test(file.type)) return reject(new Error("Choose a PNG or JPG image."));
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("The image couldn't be read."));
    reader.readAsDataURL(file);
  });
}

export function PdfEditor({
  file,
  mode,
  initial,
  disabled = false,
  onChange,
}: {
  file: File;
  mode: EditorMode;
  initial: EditObj[];
  disabled?: boolean;
  onChange: (objects: EditObj[]) => void;
}) {
  const i18n = useI18n();
  const tr = i18n.t;
  const { pdf, error } = usePdf(file);
  const [state, dispatch] = useReducer(editorReducer, { ...emptyEditor, objects: initial });
  const [tool, setTool] = useState<EditTool>("select");
  const [page, setPage] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [src, setSrc] = useState<string | null>(null);
  const [aspect, setAspect] = useState(0.7);
  const [signing, setSigning] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const overlay = useRef<HTMLDivElement>(null);
  const imageInput = useRef<HTMLInputElement>(null);
  const gesture = useRef<Gesture | null>(null);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef<{ distance: number; zoom: number } | null>(null);

  // Report changes; the callback lives in a ref so a new parent callback doesn't re-fire it.
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;
  useEffect(() => onChangeRef.current(state.objects), [state.objects]);

  // Render the current page; re-render sharper when zoomed in.
  useEffect(() => {
    if (!pdf) return;
    let active = true;
    const width = Math.min(1600, Math.round((overlay.current?.parentElement?.clientWidth ?? 600) * zoom));
    void Promise.all([pdf.render(page, width), pdf.aspect(page)]).then(([url, a]) => {
      if (active) { setSrc(url); setAspect(a); }
    });
    return () => { active = false; };
  }, [pdf, page, zoom]);

  if (error) return <p role="alert" className="text-sm text-danger">{error}</p>;
  if (!pdf) return <p role="status" className="text-sm text-muted">{tr("editor.loading")}</p>;

  const pageObjects = state.objects.map((o, i) => [o, i] as const).filter(([o]) => o.page === page + 1);
  const color = mode === "redact" ? "#000000" : "#1d4ed8";

  function frac(e: ReactPointerEvent) {
    const r = overlay.current!.getBoundingClientRect();
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height] as const;
  }

  function hit(x: number, y: number): number | null {
    for (let k = pageObjects.length - 1; k >= 0; k--) {
      const [o, i] = pageObjects[k]!;
      const b = bounds(o);
      const pad = 0.015;
      if (x >= b.x - pad && x <= b.x + b.width + pad && y >= b.y - pad && y <= b.y + b.height + pad) return i;
    }
    return null;
  }

  function addBox(type: BoxObj["type"], x: number, y: number, width: number, height: number, data?: string) {
    const box: BoxObj = {
      type, page: page + 1, x, y, width, height,
      color: type === "highlight" ? "#facc15" : color,
      fill: type === "highlight" ? "#facc15" : mode === "redact" ? "#000000" : null,
      stroke_width: type === "highlight" || type === "image" ? 0 : 2,
      opacity: type === "highlight" ? 0.4 : 1,
      data: data ?? null,
    };
    dispatch({ type: "add", object: box });
  }

  async function placeImage(dataUrl: string, signature: boolean) {
    const img = new Image();
    img.src = dataUrl;
    await img.decode();
    const width = signature ? 0.3 : 0.4;
    const height = Math.min(0.5, (width * img.height * aspect) / img.width);
    addBox("image", 0.5 - width / 2, signature ? 0.75 : 0.5 - height / 2, width, height, dataUrl);
    setTool("select");
  }

  function onDown(e: ReactPointerEvent<HTMLDivElement>) {
    if (disabled) return;
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      pinch.current = { distance: Math.hypot(a!.x - b!.x, a!.y - b!.y), zoom };
      gesture.current = null;
      return;
    }
    e.currentTarget.setPointerCapture(e.pointerId);
    const [x, y] = frac(e);
    if (tool === "select") {
      const index = hit(x, y);
      dispatch({ type: "select", index });
      if (index !== null) gesture.current = { kind: "move", index, x0: x, y0: y, start: state.objects[index]!, committed: false };
    } else if (tool === "text") {
      dispatch({ type: "add", object: { type: "text", page: page + 1, x, y, text: "Text", size: 16, color, font: "sans" } });
      setTool("select");
    } else if (tool === "draw") {
      dispatch({ type: "add", object: { type: "path", page: page + 1, points: [[x, y], [x, y]], color, stroke_width: 2 } });
      gesture.current = { kind: "draw", index: state.objects.length };
    } else if (tool === "rect" || tool === "ellipse" || tool === "highlight") {
      addBox(tool, x, y, 0.001, 0.001);
      gesture.current = { kind: "create", x0: x, y0: y, index: state.objects.length };
    } else if (FIELD_TOOLS[tool]) {
      const names = state.objects.flatMap((o) => (o.type === "field" ? [o.name] : []));
      dispatch({ type: "add", object: newField(FIELD_TOOLS[tool]!, page + 1, x, y, 0.001, 0.001, names) });
      gesture.current = { kind: "create", x0: x, y0: y, index: state.objects.length };
    }
  }

  function onMove(e: ReactPointerEvent<HTMLDivElement>) {
    if (pointers.current.has(e.pointerId)) pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch.current && pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      const distance = Math.hypot(a!.x - b!.x, a!.y - b!.y);
      setZoom(Math.min(3, Math.max(1, (pinch.current.zoom * distance) / pinch.current.distance)));
      return;
    }
    const g = gesture.current;
    if (!g) return;
    const [x, y] = frac(e);
    if (g.kind === "create") {
      dispatch({ type: "update", index: g.index, patch: rectFrom(g.x0, g.y0, x, y) });
    } else if (g.kind === "draw") {
      const path = state.objects[g.index];
      if (path?.type === "path") dispatch({ type: "update", index: g.index, patch: { points: [...path.points, [x, y]] } });
    } else if (g.kind === "move") {
      // The first real movement of a drag creates one undo step; a plain tap creates none.
      dispatch({ type: "update", index: g.index, patch: moved(g.start, x - g.x0, y - g.y0), commit: !g.committed });
      g.committed = true;
    } else if (g.kind === "resize") {
      dispatch({ type: "update", index: g.index, patch: {
        width: Math.max(0.02, Math.min(1 - g.start.x, g.start.width + x - g.x0)),
        height: Math.max(0.02, Math.min(1 - g.start.y, g.start.height + y - g.y0)),
      } });
    }
  }

  function onUp(e: ReactPointerEvent<HTMLDivElement>) {
    pointers.current.delete(e.pointerId);
    if (pointers.current.size < 2) pinch.current = null;
    const g = gesture.current;
    gesture.current = null;
    if (g?.kind === "create") {
      const o = state.objects[g.index];
      if (o?.type === "field") {
        // A tap places the field at its usual size; a drag keeps the drawn box.
        const tiny = o.width < 0.02 || o.height < 0.01;
        const size = tiny ? defaultSize(o.kind, aspect) : { width: o.width, height: o.height };
        dispatch({ type: "update", index: g.index, patch: clampField({ ...o, ...size }) });
        dispatch({ type: "select", index: g.index });
      } else if (o && o.type !== "text" && o.type !== "path" && (o.width < 0.01 || o.height < 0.005)) dispatch({ type: "delete", index: g.index });
      setTool("select");
    }
  }

  const selected = state.selected !== null ? state.objects[state.selected] : undefined;
  const pct = (v: number) => `${v * 100}%`;
  const iconBtn = "grid size-touch shrink-0 place-items-center rounded-card text-text hover:bg-surface-muted disabled:opacity-30";

  return (
    <div className="flex flex-col gap-3">
      <div role="toolbar" aria-label={tr("editor.tools")} className="flex flex-wrap items-center gap-1 rounded-card border border-border bg-surface p-1">
        {TOOLS[mode].map(({ tool: t, icon: Icon, label }) => (
          <button key={t} type="button" aria-label={tr(label)} title={tr(label)} disabled={disabled}
            aria-pressed={t !== "signature" && t !== "image" ? tool === t : undefined}
            onClick={() => {
              if (t === "signature") setSigning(true);
              else if (t === "image") imageInput.current?.click();
              else setTool(t);
            }}
            className={`${iconBtn} ${tool === t ? "bg-primary text-on-primary hover:bg-primary" : ""}`}>
            <Icon aria-hidden="true" className="size-5" />
          </button>
        ))}
        <span className="mx-1 h-6 w-px bg-border" aria-hidden="true" />
        <button type="button" className={iconBtn} aria-label={tr("editor.undo")} disabled={!state.past.length} onClick={() => dispatch({ type: "undo" })}><Undo2 aria-hidden="true" className="size-5" /></button>
        <button type="button" className={iconBtn} aria-label={tr("editor.redo")} disabled={!state.future.length} onClick={() => dispatch({ type: "redo" })}><Redo2 aria-hidden="true" className="size-5" /></button>
        <button type="button" className={iconBtn} aria-label={tr("editor.delete")} disabled={state.selected === null}
          onClick={() => state.selected !== null && dispatch({ type: "delete", index: state.selected })}><Trash2 aria-hidden="true" className="size-5" /></button>
        <span className="mx-1 h-6 w-px bg-border" aria-hidden="true" />
        <button type="button" className={iconBtn} aria-label={tr("editor.zoomOut")} disabled={zoom <= 1} onClick={() => setZoom((z) => Math.max(1, z - 0.5))}><ZoomOut aria-hidden="true" className="size-5" /></button>
        <button type="button" className={iconBtn} aria-label={tr("editor.zoomIn")} disabled={zoom >= 3} onClick={() => setZoom((z) => Math.min(3, z + 0.5))}><ZoomIn aria-hidden="true" className="size-5" /></button>
        <input ref={imageInput} type="file" accept="image/png,image/jpeg" className="sr-only" tabIndex={-1}
          onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (!f) return;
            try { await placeImage(await readImage(f), false); setProblem(null); } catch (err) { setProblem(i18n.phrase((err as Error).message)); }
          }} />
      </div>

      {signing && (
        <SignaturePad onCancel={() => setSigning(false)} onDone={(url) => { setSigning(false); void placeImage(url, true); }} />
      )}
      {problem && <p role="alert" className="text-sm text-danger">{problem}</p>}

      <div className="overflow-auto rounded-card border border-border bg-surface-muted">
        <div className="relative mx-auto" style={{ width: pct(zoom), aspectRatio: String(aspect), containerType: "inline-size" }}>
          {src && (
            // eslint-disable-next-line @next/next/no-img-element -- rendered page
            <img src={src} alt={tr("grid.page", { n: page + 1 })} className="absolute inset-0 h-full w-full select-none bg-white" draggable={false} />
          )}
          <div
            ref={overlay}
            data-testid="editor-page"
            onPointerDown={onDown}
            onPointerMove={onMove}
            onPointerUp={onUp}
            onPointerCancel={onUp}
            className={`absolute inset-0 touch-none ${tool === "select" ? "cursor-default" : "cursor-crosshair"}`}
          >
            <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
              {pageObjects.map(([o, i]) => {
                if (o.type === "path") return <polyline key={i} points={o.points.map((p) => p.join(",")).join(" ")} fill="none" stroke={o.color} strokeWidth={o.stroke_width} vectorEffect="non-scaling-stroke" strokeLinecap="round" strokeLinejoin="round" />;
                if (o.type === "rect" || o.type === "highlight") return <rect key={i} x={o.x} y={o.y} width={o.width} height={o.height} fill={o.fill ?? "none"} fillOpacity={o.opacity} stroke={o.stroke_width ? o.color : "none"} strokeWidth={o.stroke_width} vectorEffect="non-scaling-stroke" />;
                if (o.type === "field") return <rect key={i} x={o.x} y={o.y} width={o.width} height={o.height} fill="#2563eb" fillOpacity={0.08} stroke="#2563eb" strokeWidth={1.5} strokeDasharray="4 3" vectorEffect="non-scaling-stroke" />;
                if (o.type === "ellipse") return <ellipse key={i} cx={o.x + o.width / 2} cy={o.y + o.height / 2} rx={o.width / 2} ry={o.height / 2} fill={o.fill ?? "none"} stroke={o.color} strokeWidth={o.stroke_width} vectorEffect="non-scaling-stroke" />;
                return null;
              })}
            </svg>
            {pageObjects.map(([o, i]) => {
              if (o.type === "image" && o.data) {
                // eslint-disable-next-line @next/next/no-img-element -- user image
                return <img key={i} src={o.data} alt="" draggable={false} className="pointer-events-none absolute object-contain" style={{ left: pct(o.x), top: pct(o.y), width: pct(o.width), height: pct(o.height) }} />;
              }
              if (o.type === "field") return <FieldPreview key={i} field={o} />;
              if (o.type === "text") {
                return <div key={i} className="pointer-events-none absolute whitespace-pre leading-[1.2]"
                  style={{ left: pct(o.x), top: pct(o.y), color: o.color, fontSize: `calc(${o.size} / 600 * 100cqw)`,
                    fontFamily: o.font === "serif" ? "serif" : o.font === "mono" ? "monospace" : "sans-serif" }}>{o.text}</div>;
              }
              return null;
            })}
            {selected && selected.page === page + 1 && (() => {
              const b = bounds(selected);
              return (
                <div className="pointer-events-none absolute outline outline-2 outline-offset-2 outline-[var(--fp-focus)]"
                  style={{ left: pct(b.x), top: pct(b.y), width: pct(b.width), height: pct(b.height) }}>
                  {selected.type !== "text" && selected.type !== "path" && (
                    <span aria-label={tr("editor.resize")} role="button" tabIndex={-1}
                      onPointerDown={(e) => {
                        e.stopPropagation();
                        overlay.current?.setPointerCapture(e.pointerId);
                        const [x, y] = frac(e);
                        dispatch({ type: "update", index: state.selected!, patch: {}, commit: true });
                        gesture.current = { kind: "resize", index: state.selected!, x0: x, y0: y, start: selected };
                      }}
                      className="pointer-events-auto absolute -bottom-[22px] -right-[22px] grid size-touch cursor-nwse-resize place-items-center">
                      <span className="size-4 rounded-full border-2 border-white bg-primary" />
                    </span>
                  )}
                </div>
              );
            })()}
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between gap-2">
        <button type="button" className={iconBtn} aria-label={tr("editor.prev")} disabled={page === 0} onClick={() => setPage((p) => p - 1)}><ChevronLeft aria-hidden="true" className="size-5 rtl:-scale-x-100" /></button>
        <span className="text-sm text-muted">{tr("editor.pageOf", { n: page + 1, total: pdf.pageCount })}</span>
        <button type="button" className={iconBtn} aria-label={tr("editor.next")} disabled={page >= pdf.pageCount - 1} onClick={() => setPage((p) => p + 1)}><ChevronRight aria-hidden="true" className="size-5 rtl:-scale-x-100" /></button>
      </div>

      {selected?.type === "field" && state.selected !== null && (
        <FieldPanel field={selected} disabled={disabled} tr={tr}
          onChange={(patch) => dispatch({ type: "update", index: state.selected!, patch, commit: true })} />
      )}

      {selected?.type === "text" && state.selected !== null && (
        <div className="flex flex-col gap-2 rounded-card border border-border bg-surface p-3">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            {tr("editor.textLabel")}
            <textarea rows={2} value={selected.text} disabled={disabled}
              onChange={(e) => dispatch({ type: "update", index: state.selected!, patch: { text: e.target.value } })}
              className="rounded-card border border-border bg-surface p-2 text-base font-normal" />
          </label>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <label className="flex items-center gap-2">{tr("editor.size")}
              <input type="number" min={6} max={96} value={selected.size} className="min-h-touch w-20 rounded-card border border-border bg-surface px-2"
                onChange={(e) => dispatch({ type: "update", index: state.selected!, patch: { size: Number(e.target.value) || 16 } })} />
            </label>
            <label className="flex items-center gap-2">{tr("editor.color")}
              <input type="color" value={selected.color} className="h-touch w-12 rounded-card border border-border"
                onChange={(e) => dispatch({ type: "update", index: state.selected!, patch: { color: e.target.value } })} />
            </label>
          </div>
        </div>
      )}
      <p className="text-sm text-muted">
        {mode === "redact" ? tr("editor.hintRedact") : mode === "form" ? tr("editor.hintForm") : tr("editor.hint")}
      </p>
    </div>
  );
}

const pctOf = (v: number) => `${v * 100}%`;

/** How a field looks while you build the form (the PDF gets real form fields). */
function FieldPreview({ field }: { field: FieldObj }) {
  const box = { left: pctOf(field.x), top: pctOf(field.y), width: pctOf(field.width), height: pctOf(field.height) };
  const rows = field.kind === "radio" ? field.options : [];
  return (
    <div dir="ltr" className="pointer-events-none absolute overflow-hidden text-[#1e40af]" style={box}>
      {field.kind === "radio" ? (
        <div className="flex h-full flex-col">
          {rows.map((option, k) => (
            <div key={k} className="flex min-h-0 flex-1 items-center gap-1 text-[clamp(7px,1.6cqw,12px)] leading-none">
              <span className="aspect-square h-[70%] max-h-3.5 shrink-0 rounded-full border border-current bg-white" />
              <span className="truncate">{option}</span>
            </div>
          ))}
        </div>
      ) : (
        <span className="absolute start-0.5 top-0 truncate text-[clamp(7px,1.4cqw,11px)] font-semibold leading-tight">
          {field.kind === "checkbox" ? "" : field.name}{field.kind === "dropdown" ? " ▾" : ""}
        </span>
      )}
    </div>
  );
}

function FieldPanel({ field, disabled, tr, onChange }: {
  field: FieldObj; disabled: boolean; tr: (key: MessageKey) => string; onChange: (patch: Partial<FieldObj>) => void;
}) {
  const input = "min-h-touch rounded-card border border-border bg-surface px-3 text-base font-normal";
  const hasChoices = field.kind === "radio" || field.kind === "dropdown";
  return (
    <div className="flex flex-col gap-3 rounded-card border border-border bg-surface p-3 text-sm" aria-label={tr("field.panel")}>
      <label className="flex flex-col gap-1 font-semibold">
        {tr("field.name")}
        <input className={input} value={field.name} maxLength={60} disabled={disabled}
          onChange={(e) => onChange({ name: e.target.value.replace(/\./g, " ") })} />
      </label>
      {hasChoices && (
        <label className="flex flex-col gap-1 font-semibold">
          {tr("field.options")}
          <textarea rows={3} className="rounded-card border border-border bg-surface p-2 text-base font-normal" disabled={disabled}
            value={field.options.join("\n")} onChange={(e) => onChange({ options: e.target.value.split("\n").slice(0, 20) })} />
        </label>
      )}
      {field.kind === "text" && (
        <>
          <label className="flex flex-col gap-1 font-semibold">
            {tr("field.value")}
            <input className={input} value={field.value} maxLength={500} disabled={disabled} onChange={(e) => onChange({ value: e.target.value })} />
          </label>
          <label className="flex min-h-touch items-center gap-2">
            <input type="checkbox" className="size-5" checked={field.multiline} disabled={disabled} onChange={(e) => onChange({ multiline: e.target.checked })} />
            {tr("field.multiline")}
          </label>
        </>
      )}
      {field.kind === "checkbox" && (
        <label className="flex min-h-touch items-center gap-2">
          <input type="checkbox" className="size-5" checked={field.value === "yes"} disabled={disabled}
            onChange={(e) => onChange({ value: e.target.checked ? "yes" : "" })} />
          {tr("field.checked")}
        </label>
      )}
      {hasChoices && (
        <label className="flex flex-col gap-1 font-semibold">
          {tr("field.value")}
          <select className={input} value={field.value} disabled={disabled} onChange={(e) => onChange({ value: e.target.value })}>
            <option value="">{tr("field.none")}</option>
            {field.options.filter((o) => o.trim()).map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
        </label>
      )}
    </div>
  );
}

