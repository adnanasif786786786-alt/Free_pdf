"use client";

import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";

import { fitRatio, fractionRatio, moveBox, resizeBox, round, type CropBox } from "@/lib/crop";
import { useI18n } from "@/i18n/client";

type Drag = { kind: "move" | "resize"; startX: number; startY: number; box: CropBox };

/** Touch-friendly crop box over an image: drag to move, corner to resize. */
export function Cropper({
  src,
  value,
  ratio,
  disabled = false,
  onChange,
}: {
  src: string | null;
  value: CropBox;
  ratio: string;
  disabled?: boolean;
  onChange: (box: CropBox) => void;
}) {
  const { t } = useI18n();
  const [aspect, setAspect] = useState(1);
  const frameRef = useRef<HTMLDivElement>(null);
  const drag = useRef<Drag | null>(null);
  const r = fractionRatio(ratio, aspect);

  // Re-fit when the shape preset or the image changes.
  useEffect(() => {
    if (r) onChange(round(fitRatio(value, r)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ratio, aspect]);

  function start(event: ReactPointerEvent, kind: Drag["kind"]) {
    if (disabled) return;
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { kind, startX: event.clientX, startY: event.clientY, box: value };
  }

  function move(event: ReactPointerEvent) {
    const d = drag.current;
    const frame = frameRef.current?.getBoundingClientRect();
    if (!d || !frame) return;
    const dx = (event.clientX - d.startX) / frame.width;
    const dy = (event.clientY - d.startY) / frame.height;
    onChange(round(d.kind === "move" ? moveBox(d.box, dx, dy) : resizeBox(d.box, dx, dy, r)));
  }

  const end = () => {
    drag.current = null;
  };

  const pct = (v: number) => `${v * 100}%`;
  return (
    <div className="flex flex-col gap-2">
      <div ref={frameRef} className="relative mx-auto w-full max-w-md touch-none select-none overflow-hidden rounded-card bg-surface-muted">
        {src && (
          // eslint-disable-next-line @next/next/no-img-element -- local preview
          <img
            src={src}
            alt={t("crop.image")}
            className="block w-full"
            draggable={false}
            onLoad={(e) => setAspect(e.currentTarget.naturalWidth / e.currentTarget.naturalHeight || 1)}
          />
        )}
        <div
          role="group"
          aria-label={t("crop.area")}
          onPointerDown={(e) => start(e, "move")}
          onPointerMove={move}
          onPointerUp={end}
          onPointerCancel={end}
          className="absolute cursor-move border-2 border-white shadow-[0_0_0_9999px_rgb(0_0_0/0.45)]"
          style={{ left: pct(value.x), top: pct(value.y), width: pct(value.width), height: pct(value.height) }}
        >
          <span
            aria-hidden="true"
            onPointerDown={(e) => start(e, "resize")}
            onPointerMove={move}
            onPointerUp={end}
            onPointerCancel={end}
            className="absolute -bottom-[22px] -right-[22px] grid size-touch cursor-nwse-resize place-items-center"
          >
            <span className="size-5 rounded-full border-2 border-white bg-primary" />
          </span>
        </div>
      </div>
      <p className="text-center text-sm text-muted">
        Drag the box to move it. Drag the round handle to resize.
      </p>
    </div>
  );
}
