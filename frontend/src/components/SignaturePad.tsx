"use client";

import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";

import { Button } from "./Button";
import { useI18n } from "@/i18n/client";

type Mode = "draw" | "type" | "upload";

/** Crop a canvas to its drawn content and return a PNG data URL (or null if empty). */
function trimmed(canvas: HTMLCanvasElement): string | null {
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const { width, height } = canvas;
  const data = ctx.getImageData(0, 0, width, height).data;
  let [minX, minY, maxX, maxY] = [width, height, -1, -1];
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (data[(y * width + x) * 4 + 3]! > 0) {
        minX = Math.min(minX, x); maxX = Math.max(maxX, x);
        minY = Math.min(minY, y); maxY = Math.max(maxY, y);
      }
    }
  }
  if (maxX < 0) return null;
  const out = document.createElement("canvas");
  out.width = maxX - minX + 8;
  out.height = maxY - minY + 8;
  out.getContext("2d")?.drawImage(canvas, minX - 4, minY - 4, out.width, out.height, 0, 0, out.width, out.height);
  return out.toDataURL("image/png");
}

export function SignaturePad({ onDone, onCancel }: { onDone: (dataUrl: string) => void; onCancel: () => void }) {
  const { t } = useI18n();
  const [mode, setMode] = useState<Mode>("draw");
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<string | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (mode === "type" && typed) {
      ctx.fillStyle = "#111";
      ctx.font = "italic 72px 'Segoe Script', 'Brush Script MT', 'Snell Roundhand', cursive";
      ctx.textBaseline = "middle";
      ctx.fillText(typed, 20, canvas.height / 2);
    }
  }, [mode, typed]);

  function point(e: ReactPointerEvent<HTMLCanvasElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * e.currentTarget.width, ((e.clientY - r.top) / r.height) * e.currentTarget.height] as const;
  }

  function down(e: ReactPointerEvent<HTMLCanvasElement>) {
    const ctx = e.currentTarget.getContext("2d");
    if (!ctx) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drawing.current = true;
    ctx.lineWidth = 5; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = "#111";
    ctx.beginPath();
    ctx.moveTo(...point(e));
  }

  function move(e: ReactPointerEvent<HTMLCanvasElement>) {
    if (!drawing.current) return;
    const ctx = e.currentTarget.getContext("2d");
    ctx?.lineTo(...point(e));
    ctx?.stroke();
  }

  function upload(file: File) {
    if (!/^image\/(png|jpeg)$/.test(file.type)) return setError(t("opt.chooseImage"));
    const reader = new FileReader();
    reader.onload = () => onDone(String(reader.result));
    reader.readAsDataURL(file);
  }

  function done() {
    const url = canvasRef.current && trimmed(canvasRef.current);
    if (!url) return setError(mode === "type" ? t("sig.typeFirst") : t("sig.drawFirst"));
    onDone(url);
  }

  const tab = (m: Mode, label: string) => (
    <button type="button" role="tab" aria-selected={mode === m} onClick={() => { setMode(m); setError(null); }}
      className={`min-h-touch flex-1 rounded-card font-medium ${mode === m ? "bg-primary text-on-primary" : "hover:bg-surface-muted"}`}>
      {label}
    </button>
  );

  return (
    <div role="dialog" aria-label={t("sig.dialog")} className="flex flex-col gap-3 rounded-panel border border-border bg-surface p-4 shadow-card">
      <div role="tablist" className="flex gap-1 rounded-card bg-surface-muted p-1">
        {tab("draw", t("sig.draw"))}{tab("type", t("sig.type"))}{tab("upload", t("sig.upload"))}
      </div>
      {mode === "type" && (
        <label className="flex flex-col gap-1 font-semibold">
          {t("sig.name")}
          <input value={typed} onChange={(e) => setTyped(e.target.value)} maxLength={60}
            className="min-h-touch rounded-card border border-border bg-surface px-3 font-normal" />
        </label>
      )}
      {mode === "upload" ? (
        <label className="flex min-h-24 cursor-pointer items-center justify-center rounded-card border-2 border-dashed border-border p-4 text-center">
          {t("sig.chooseImage")}
          <input type="file" accept="image/png,image/jpeg" className="sr-only"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); }} />
        </label>
      ) : (
        <canvas
          ref={canvasRef}
          width={900}
          height={300}
          aria-label={mode === "draw" ? t("sig.area") : t("sig.preview")}
          onPointerDown={mode === "draw" ? down : undefined}
          onPointerMove={mode === "draw" ? move : undefined}
          onPointerUp={() => { drawing.current = false; }}
          className={`w-full touch-none rounded-card border border-border bg-white ${mode === "draw" ? "cursor-crosshair" : ""}`}
        />
      )}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
      <div className="flex gap-2">
        <Button variant="secondary" onClick={onCancel} className="flex-1">{t("sig.cancel")}</Button>
        {mode === "draw" && (
          <Button variant="ghost" onClick={() => { const c = canvasRef.current; c?.getContext("2d")?.clearRect(0, 0, c.width, c.height); }}>
            {t("sig.clear")}
          </Button>
        )}
        {mode !== "upload" && <Button onClick={done} className="flex-1">{t("sig.use")}</Button>}
      </div>
    </div>
  );
}
