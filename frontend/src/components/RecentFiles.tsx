"use client";

import { Clock, Cpu, Download, History, Trash2, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError } from "@/lib/api/client";
import { absoluteUrl, deleteJob, getJobStatus } from "@/lib/api/jobs";
import { formatBytes } from "@/lib/files";
import { clearRecentTools } from "@/lib/history/recent-tools";
import {
  HISTORY_EVENT,
  clearHistory,
  historyEnabled,
  isExpired,
  loadHistory,
  minutesLeft,
  removeHistory,
  setHistoryEnabled,
  type HistoryEntry,
} from "@/lib/history/store";

import { buttonClasses } from "./Button";
import { useI18n } from "@/i18n/client";

type Availability = "checking" | "ready" | "gone";

function useHistory(): { entries: HistoryEntry[]; enabled: boolean; mounted: boolean } {
  const [entries, setEntries] = useState<HistoryEntry[]>([]);
  const [enabled, setEnabled] = useState(true);
  const [mounted, setMounted] = useState(false);
  useEffect(() => {
    const refresh = () => {
      setEntries(loadHistory());
      setEnabled(historyEnabled());
    };
    refresh();
    setMounted(true);
    window.addEventListener(HISTORY_EVENT, refresh);
    window.addEventListener("storage", refresh);
    return () => {
      window.removeEventListener(HISTORY_EVENT, refresh);
      window.removeEventListener("storage", refresh);
    };
  }, []);
  return { entries, enabled, mounted };
}

function Entry({ entry, now }: { entry: HistoryEntry; now: number }) {
  const i18n = useI18n();
  const { t } = i18n;
  const [availability, setAvailability] = useState<Availability>(
    entry.jobId && !isExpired(entry, now) ? "checking" : "gone",
  );
  const [download, setDownload] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!entry.jobId || isExpired(entry)) return;
    let active = true;
    getJobStatus(entry.jobId).then(
      (status) => {
        if (!active) return;
        const url = absoluteUrl(status.download_url);
        setDownload(url);
        setAvailability(url ? "ready" : "gone");
      },
      () => active && setAvailability("gone"),
    );
    return () => {
      active = false;
    };
  }, [entry]);

  async function deleteNow() {
    if (!entry.jobId) return;
    setError(null);
    try {
      await deleteJob(entry.jobId);
      removeHistory(entry.id);
    } catch (e) {
      setError(e instanceof ApiError ? i18n.error(e.code, e.message) : t("recent.deleteFailed"));
    }
  }

  const left = minutesLeft(entry, now);
  const names = entry.inputs.map((f) => f.name).join(", ") || entry.outputs.map((f) => f.name).join(", ");
  const outSize = entry.outputs.reduce((s, f) => s + f.size, 0);
  return (
    <li className="flex flex-col gap-2 rounded-card border border-border bg-surface p-3">
      <div className="flex items-start gap-3">
        <span className="min-w-0 flex-1">
          <Link href={`/tools/${entry.tool}`} className="font-semibold underline-offset-2 hover:underline">
            {entry.toolName}
          </Link>
          <bdi className="block truncate text-sm" title={names}>{names}</bdi>
          <span className="block text-xs text-muted">
            {i18n.date(entry.createdAt)} · {entry.outputs.length === 1 ? t("recent.filesOne") : t("recent.filesMany", { n: entry.outputs.length })}, <bdi dir="ltr">{formatBytes(outSize)}</bdi>
          </span>
        </span>
        <button type="button" onClick={() => removeHistory(entry.id)} className={buttonClasses("ghost", "shrink-0 px-3")}
          aria-label={t("recent.remove", { name: entry.toolName })}>
          <X aria-hidden="true" className="size-5" />
        </button>
      </div>
      {entry.jobId === null ? (
        <p className="flex items-center gap-2 text-sm text-muted">
          <Cpu aria-hidden="true" className="size-4" /> {t("recent.local")}
        </p>
      ) : availability === "ready" && download ? (
        <div className="flex flex-wrap items-center gap-2">
          <a href={download} download className={buttonClasses("secondary")}>
            <Download aria-hidden="true" className="size-5" /> {t("recent.downloadAgain")}
          </a>
          <button type="button" onClick={() => void deleteNow()} className={buttonClasses("ghost")}>
            <Trash2 aria-hidden="true" className="size-5" /> {t("recent.deleteServer")}
          </button>
          {left !== null && (
            <span className="flex items-center gap-1 text-xs text-muted">
              <Clock aria-hidden="true" className="size-3.5" /> {t("recent.autoDelete", { n: left })}
            </span>
          )}
        </div>
      ) : availability === "checking" ? (
        <p className="text-sm text-muted">{t("recent.checking")}</p>
      ) : (
        <p className="text-sm text-muted">{t("recent.gone")}</p>
      )}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    </li>
  );
}

/** Recent work on this device. `compact` shows the latest few on the home page. */
export function RecentFiles({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  const { entries, enabled, mounted } = useHistory();
  const [now] = useState(() => Date.now());
  const toggle = useCallback((on: boolean) => {
    setHistoryEnabled(on);
    if (!on) clearRecentTools();
  }, []);

  if (!mounted) return null;
  if (compact && entries.length === 0) return null;
  const Heading = compact ? "h2" : "h1"; // the Recent files page has no other h1
  const shown = compact ? entries.slice(0, 3) : entries;

  return (
    <section aria-labelledby="recent-title" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Heading id="recent-title" className="me-auto flex items-center gap-2 text-2xl font-bold">
          <History aria-hidden="true" className="size-6 text-primary" /> {t("recent.title")}
        </Heading>
        {compact ? (
          <Link href="/recent" className={buttonClasses("ghost")}>{t("recent.seeAll")}</Link>
        ) : (
          entries.length > 0 && (
            <button type="button" onClick={() => clearHistory()} className={buttonClasses("ghost")}>{t("recent.clear")}</button>
          )
        )}
      </div>
      {!compact && (
        <p className="text-sm text-muted">{t("recent.intro")}</p>
      )}
      {!compact && (
        <label className="flex min-h-touch items-center gap-3">
          <input type="checkbox" checked={enabled} onChange={(e) => toggle(e.target.checked)} className="size-5 accent-[var(--fp-primary)]" />
          <span>{t("recent.keep")}</span>
        </label>
      )}
      {shown.length === 0 ? (
        <p className="rounded-panel border border-border bg-surface p-6 text-center text-muted">
          {enabled ? t("recent.empty") : t("recent.off")}
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {shown.map((entry) => (
            <Entry key={entry.id} entry={entry} now={now} />
          ))}
        </ul>
      )}
    </section>
  );
}
