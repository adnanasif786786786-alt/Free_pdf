"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { useI18n } from "@/i18n/client";
import { boxesOnPage, isCompareData, pagesFor, type ChangeType, type CompareData } from "@/lib/compare-data";

import { usePdf } from "./PageGrid";

const COLORS: Record<ChangeType, string> = { added: "#16a34a", removed: "#dc2626", changed: "#d97706" };

function PageWithBoxes({ file, page, data, side, current, label }: {
  file: File; page: number; data: CompareData; side: "old" | "new"; current: number | null; label: string;
}) {
  const { t } = useI18n();
  const { pdf } = usePdf(file);
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    if (!pdf || page > pdf.pageCount) return;
    let active = true;
    void pdf.render(page - 1, 600).then((url) => active && setSrc(url));
    return () => { active = false; };
  }, [pdf, page]);
  const size = data.pages[side][page - 1];
  const boxes = boxesOnPage(data, side, page);
  return (
    <figure className="flex min-w-0 flex-col gap-1">
      <figcaption className="text-sm font-semibold">{label} · {t("compare.page", { n: page })}</figcaption>
      <div className="relative w-full overflow-hidden rounded-card border border-border bg-white"
        style={{ aspectRatio: size ? `${size[0]} / ${size[1]}` : "3 / 4" }}>
        {src && (
          // eslint-disable-next-line @next/next/no-img-element -- rendered page
          <img src={src} alt={`${label}, ${t("compare.page", { n: page })}`} className="absolute inset-0 h-full w-full" />
        )}
        {boxes.map(({ id, type, box: [, x0, top, x1, bottom] }, k) => (
          <span key={`${id}-${k}`} aria-hidden="true" data-change={id}
            className="absolute rounded-sm"
            style={{
              left: `${x0 * 100}%`, top: `${top * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(bottom - top) * 100}%`,
              background: `${COLORS[type]}40`,
              outline: `${id === current ? 3 : 1}px solid ${COLORS[type]}`, outlineOffset: id === current ? 2 : 0,
            }} />
        ))}
      </div>
    </figure>
  );
}

/** Side-by-side old/new pages with each change highlighted; step through changes. */
export function CompareView({ dataUrl, oldFile, newFile }: { dataUrl: string; oldFile: File; newFile: File }) {
  const { t } = useI18n();
  const [data, setData] = useState<CompareData | null>(null);
  const [failed, setFailed] = useState(false);
  const [index, setIndex] = useState(0);
  const [pages, setPages] = useState({ old: 1, new: 1 });

  useEffect(() => {
    let active = true;
    fetch(dataUrl).then((r) => r.json()).then(
      (json: unknown) => { if (active) { if (isCompareData(json)) setData(json); else setFailed(true); } },
      () => active && setFailed(true),
    );
    return () => { active = false; };
  }, [dataUrl]);

  const counts = useMemo(() => ({ old: data?.pages.old.length ?? 1, new: data?.pages.new.length ?? 1 }), [data]);
  const change = data?.changes[index];
  useEffect(() => {
    setPages((current) => pagesFor(change, current, counts));
  }, [change, counts]);

  if (failed) return null;
  if (!data) return <p role="status" className="text-sm text-muted">{t("compare.loading")}</p>;
  const total = data.changes.length;
  const label = (type: ChangeType) => t(`compare.${type}`);

  return (
    <section aria-label={t("compare.title")} className="flex w-full flex-col gap-3 text-start">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        {(["added", "removed", "changed"] as const).map((type) => (
          <span key={type} className="inline-flex items-center gap-1.5 rounded-full border border-border px-3 py-1">
            <span aria-hidden="true" className="size-3 rounded-sm" style={{ background: COLORS[type] }} />
            {label(type)}: <strong>{data.counts[type]}</strong>
          </span>
        ))}
      </div>
      {total === 0 ? (
        <p className="rounded-card bg-surface-muted p-3">{t("compare.none")}</p>
      ) : (
        <>
          <div className="flex items-center gap-2">
            <button type="button" className="grid size-touch place-items-center rounded-card border border-border disabled:opacity-40"
              aria-label={t("compare.prev")} disabled={index === 0} onClick={() => setIndex((i) => i - 1)}>
              <ChevronLeft aria-hidden="true" className="size-5 rtl:-scale-x-100" />
            </button>
            <p className="min-w-0 flex-1 text-center text-sm" aria-live="polite">
              <strong>{t("compare.of", { n: index + 1, total })}</strong>
              {change && <> · <span style={{ color: COLORS[change.type] }}>{label(change.type)}</span></>}
            </p>
            <button type="button" className="grid size-touch place-items-center rounded-card border border-border disabled:opacity-40"
              aria-label={t("compare.next")} disabled={index >= total - 1} onClick={() => setIndex((i) => i + 1)}>
              <ChevronRight aria-hidden="true" className="size-5 rtl:-scale-x-100" />
            </button>
          </div>
          {change && (
            <div className="grid gap-1 rounded-card bg-surface-muted p-3 text-sm">
              {change.old.text && <p><span className="font-semibold text-danger">− </span><bdi>{change.old.text}</bdi></p>}
              {change.new.text && <p><span className="font-semibold">+ </span><bdi>{change.new.text}</bdi></p>}
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <PageWithBoxes file={oldFile} page={pages.old} data={data} side="old" current={change?.id ?? null} label={t("compare.old")} />
            <PageWithBoxes file={newFile} page={pages.new} data={data} side="new" current={change?.id ?? null} label={t("compare.new")} />
          </div>
          <details className="rounded-card border border-border p-3">
            <summary className="cursor-pointer font-semibold">{t("compare.list")}</summary>
            <ol className="mt-2 flex max-h-72 flex-col gap-1 overflow-y-auto text-sm">
              {data.changes.map((c, i) => (
                <li key={c.id}>
                  <button type="button" onClick={() => setIndex(i)}
                    className={`w-full truncate rounded-card px-2 py-2 text-start hover:bg-surface-muted ${i === index ? "bg-surface-muted font-semibold" : ""}`}>
                    <span style={{ color: COLORS[c.type] }}>{c.id}. {label(c.type)}</span>{" "}
                    <bdi>{(c.new.text || c.old.text).slice(0, 80)}</bdi>
                  </button>
                </li>
              ))}
            </ol>
          </details>
        </>
      )}
    </section>
  );
}
