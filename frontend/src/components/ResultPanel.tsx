"use client";

import { CheckCircle2, CircleAlert, Cpu, Download, RefreshCw, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { ApiError } from "@/lib/api/client";
import { absoluteUrl, deleteJob } from "@/lib/api/jobs";
import type { JobStatus } from "@/lib/api/types";
import type { LocalResult } from "@/lib/client/run-local";
import { formatBytes } from "@/lib/files";
import { removeHistory } from "@/lib/history/store";
import { sizeChange, totals, viewFromJob, viewFromLocal, type ResultItem } from "@/lib/result-view";

import { Badge } from "./Badge";
import { CompareView } from "./CompareView";
import { buttonClasses } from "./Button";
import { ResultPreview } from "./ResultPreview";
import { useI18n } from "@/i18n/client";

/** Files listed one by one; the rest are in the ZIP. */
const LIST_LIMIT = 20;

function SizeLine({ before, after, beforeName, afterName }: { before: number | null; after: number; beforeName?: string | null; afterName?: string }) {
  const { t } = useI18n();
  const change = sizeChange(before, after, beforeName, afterName);
  if (before === null) return <bdi dir="ltr">{formatBytes(after)}</bdi>;
  return (
    <>
      <bdi dir="ltr">{formatBytes(before)} → {formatBytes(after)}</bdi>
      {change && change.percent > 0 && (
        <span className={change.smaller ? "font-semibold text-text" : "text-muted"}>
          {" "}· {change.smaller ? t("result.smaller", { p: change.percent }) : t("result.larger", { p: change.percent })}
        </span>
      )}
    </>
  );
}

function FileRow({ item, onDownload }: { item: ResultItem; onDownload?: () => void }) {
  const { t } = useI18n();
  return (
    <li className="flex items-center gap-3 rounded-card border border-border bg-surface p-3 text-start">
      <span className="min-w-0 flex-1">
        <bdi className="block truncate font-semibold">{item.name}</bdi>
        <span className="block text-sm text-muted">
          <SizeLine before={item.inputSize} after={item.size} beforeName={item.inputName} afterName={item.name} />
        </span>
      </span>
      {item.url && (
        <a href={item.url} download={item.name} onClick={onDownload} className={buttonClasses("secondary", "shrink-0")}
          aria-label={t("result.downloadName", { name: item.name })}>
          <Download aria-hidden="true" className="size-5" />
        </a>
      )}
    </li>
  );
}

export function ResultPanel({
  job,
  local,
  inputs = [],
  onReset,
  onDownload,
}: {
  job: JobStatus | null;
  local: LocalResult | null;
  inputs?: File[];
  onReset: () => void;
  onDownload?: () => void;
}) {
  const i18n = useI18n();
  const { t } = i18n;
  const view = useMemo(
    () => (local ? viewFromLocal(local) : job ? viewFromJob(job, (p) => absoluteUrl(p)) : null),
    [job, local],
  );
  const [deleted, setDeleted] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [beforeUrl, setBeforeUrl] = useState<string | null>(null);

  const single = view && view.count === 1 ? view.items[0] : undefined;
  const singleInput = inputs.length === 1 ? inputs[0] : undefined;
  // Before/after only makes sense when both are the same kind (PDF→PDF, image→image).
  const kind = (mime: string) => (mime === "application/pdf" ? "pdf" : mime.startsWith("image/") ? "image" : mime);
  const showBefore = Boolean(single && singleInput && /^(application\/pdf|image\/)/.test(singleInput.type)
    && kind(singleInput.type) === kind(single.mime));

  useEffect(() => {
    if (!showBefore || !singleInput) return;
    const url = URL.createObjectURL(singleInput);
    setBeforeUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [showBefore, singleInput]);

  if (!view) return null;
  const compareData = view.items.find((i) => i.mime === "application/json" && i.url)?.url ?? null;
  const { before, after } = totals(view);
  const okCount = view.count;
  const total = okCount + view.failed.length;

  async function remove() {
    if (!job) return;
    setDeleteError(null);
    try {
      await deleteJob(job.job_id);
      removeHistory(job.job_id);
      setDeleted(true);
    } catch (error) {
      setDeleteError(error instanceof ApiError ? i18n.error(error.code, error.message) : t("result.deleteFailed"));
    }
  }

  const title = view.failed.length > 0
    ? t("result.partial", { ok: okCount, total })
    : okCount === 1 ? t("result.readyOne") : t("result.readyMany", { n: okCount });

  return (
    <div className="flex flex-col items-center gap-4 rounded-panel border border-border bg-surface p-6 text-center" role="status">
      <CheckCircle2 aria-hidden="true" className="size-12 text-primary" />
      <div>
        <h2 className="text-xl font-bold">{title}</h2>
        <p className="mt-1 text-sm text-muted">
          {single ? (
            <>
              <bdi>{single.name}</bdi> · <SizeLine before={single.inputSize} after={single.size} beforeName={single.inputName} afterName={single.name} />
            </>
          ) : view.perFile ? (
            <>
              {t("result.total")} <SizeLine before={before} after={after} />
            </>
          ) : (
            t("result.zip", { n: okCount })
          )}
        </p>
      </div>
      {view.local && (
        <Badge tone="success">
          <Cpu aria-hidden="true" className="size-3.5" />
          {t("result.onDevice")}
        </Badge>
      )}
      {job?.summary && !view.perFile && (
        <div className="w-full rounded-card bg-surface-muted p-4">
          <p className="font-semibold">{i18n.phrase(job.summary.message)}</p>
          {Object.keys(job.summary.details).length > 0 && !compareData && (
            <dl className="mt-2 flex flex-wrap justify-center gap-x-6 gap-y-1 text-sm">
              {Object.entries(job.summary.details).map(([label, value]) => (
                <div key={label} className="flex gap-1">
                  <dt className="text-muted">{i18n.phrase(label)}:</dt>
                  <dd className="font-semibold"><bdi dir="ltr">{value}</bdi></dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}

      {!deleted && compareData && inputs.length === 2 && (
        <CompareView dataUrl={compareData} oldFile={inputs[0]!} newFile={inputs[1]!} />
      )}

      {!deleted && single?.url && (
        showBefore && beforeUrl && singleInput ? (
          <div className="grid w-full grid-cols-2 gap-3">
            <figure className="flex flex-col items-center gap-2">
              <figcaption className="text-sm font-semibold text-muted">{t("result.before")}</figcaption>
              <ResultPreview url={beforeUrl} name={singleInput.name} mime={singleInput.type} share={false} />
            </figure>
            <figure className="flex flex-col items-center gap-2">
              <figcaption className="text-sm font-semibold text-muted">{t("result.after")}</figcaption>
              <ResultPreview url={single.url} name={single.name} mime={single.mime} />
            </figure>
          </div>
        ) : (
          <ResultPreview url={single.url} name={single.name} mime={single.mime} />
        )
      )}

      {!deleted && view.items.length > 1 && (
        <>
          <ul aria-label={t("result.files")} className="flex w-full flex-col gap-2">
            {view.items.slice(0, LIST_LIMIT).map((item, index) => (
              <FileRow key={`${item.name}-${index}`} item={item} onDownload={onDownload} />
            ))}
          </ul>
          {view.items.length > LIST_LIMIT && (
            <p className="text-sm text-muted">{t("result.moreInZip", { n: view.items.length - LIST_LIMIT })}</p>
          )}
        </>
      )}
      {view.failed.length > 0 && (
        <ul aria-label={t("result.failed")} className="flex w-full flex-col gap-2">
          {view.failed.map((f, index) => (
            <li key={`${f.input}-${index}`} className="flex gap-2 rounded-card border border-danger bg-surface p-3 text-start text-sm">
              <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-danger" />
              <span><strong className="font-semibold">{f.input}:</strong> {i18n.error(f.code ?? null, f.message)}</span>
            </li>
          ))}
        </ul>
      )}

      {deleted ? (
        <p className="rounded-card bg-surface-muted p-3 text-sm font-medium">{t("result.deleted")}</p>
      ) : (
        view.allUrl && (
          <a onClick={onDownload} href={view.allUrl} download={view.local ? (view.allName ?? true) : true}
            className={buttonClasses("primary", "w-full sm:w-auto")}>
            <Download aria-hidden="true" className="size-5" />
            {okCount > 1 ? t("result.downloadAll") : t("result.download")}
          </a>
        )
      )}
      {job && !deleted && (
        <button type="button" onClick={() => void remove()} className={buttonClasses("ghost", "w-full sm:w-auto")}>
          <Trash2 aria-hidden="true" className="size-5" />
          {t("result.deleteNow")}
        </button>
      )}
      {deleteError && <p role="alert" className="text-sm text-danger">{deleteError}</p>}
      <button type="button" onClick={onReset} className={buttonClasses("ghost", "w-full sm:w-auto")}>
        <RefreshCw aria-hidden="true" className="size-5" />
        {t("result.startOver")}
      </button>
    </div>
  );
}
