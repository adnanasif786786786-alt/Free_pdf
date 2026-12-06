/** One shape for results, whether a job ran on the server or on the device. */
import type { JobStatus } from "./api/types";

export interface ResultItem {
  name: string;
  size: number;
  mime: string;
  url: string | null;
  /** Input it came from (batch). */
  source: string | null;
  /** Size of that input, when known (for before/after). */
  inputSize: number | null;
  inputName: string | null;
}

export interface ResultView {
  items: ResultItem[];
  /** Number of output files (items may be empty for an on-device ZIP). */
  count: number;
  failed: { input: string; message: string; code?: string | null }[];
  /** Everything in one download (the file itself, or a ZIP of all). */
  allUrl: string | null;
  allName: string | null;
  local: boolean;
  /** Batch: one result per input file. */
  perFile: boolean;
}

export interface LocalItem {
  name: string;
  url: string;
  size: number;
  mime: string;
  source: string;
  inputSize: number;
}

export interface LocalResultLike {
  name: string;
  url: string;
  size: number;
  count: number;
  mime: string;
  items?: LocalItem[];
  errors?: { input: string; message: string }[];
  inputs?: { name: string; size: number }[];
}

function extension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot > 0 ? name.slice(dot + 1).toLowerCase() : "";
}

/** Percent change from before to after; null when it wouldn't mean much. */
export function sizeChange(before: number | null, after: number, beforeName?: string | null, afterName?: string): { percent: number; smaller: boolean } | null {
  if (!before || before <= 0) return null;
  if (beforeName && afterName && extension(beforeName) !== extension(afterName)) return null;
  const ratio = (after - before) / before;
  return { percent: Math.round(Math.abs(ratio) * 100), smaller: ratio < 0 };
}

export function viewFromJob(job: JobStatus, absolute: (path: string | null | undefined) => string | null): ResultView {
  const inputs = job.inputs ?? [];
  const results = job.file_results ?? [];
  const perFile = results.length > 0;
  const sourceOf = new Map<number, string>();
  for (const r of results) for (const i of r.outputs) sourceOf.set(i, r.input);
  const items = job.outputs.map((o, index): ResultItem => {
    const source = o.source ?? sourceOf.get(index) ?? null;
    const input = source
      ? inputs.find((i) => i.name === source)
      : inputs.length === 1 && job.outputs.length === 1
        ? inputs[0]
        : undefined;
    return {
      name: o.name,
      size: o.size,
      mime: o.mime,
      url: absolute(o.url) ?? (job.outputs.length === 1 ? absolute(job.download_url) : null),
      source,
      inputSize: input?.size ?? null,
      inputName: input?.name ?? null,
    };
  });
  const allUrl = absolute(job.download_url);
  const allName = items.length === 1 ? items[0]!.name : null;
  return {
    items,
    failed: results.filter((r) => !r.ok).map((r) => ({ input: r.input, message: r.error?.message ?? "This file couldn't be processed.", code: r.error?.code ?? null })),
    count: job.outputs.length,
    allUrl,
    allName,
    local: false,
    perFile,
  };
}

export function viewFromLocal(local: LocalResultLike): ResultView {
  const items: ResultItem[] = local.items
    ? local.items.map((i) => ({ ...i, inputName: i.source }))
    : local.count === 1
      ? [{
          name: local.name, size: local.size, mime: local.mime, url: local.url, source: null,
          inputSize: local.inputs?.length === 1 ? local.inputs[0]!.size : null,
          inputName: local.inputs?.length === 1 ? local.inputs[0]!.name : null,
        }]
      : [];
  return {
    items,
    failed: local.errors ?? [],
    count: local.items ? local.items.length : local.count,
    allUrl: local.url,
    allName: local.name,
    local: true,
    perFile: Boolean(local.items),
  };
}

export function totals(view: ResultView): { before: number | null; after: number } {
  const after = view.items.reduce((s, i) => s + i.size, 0);
  const known = view.items.every((i) => i.inputSize !== null);
  return { before: known && view.items.length > 0 ? view.items.reduce((s, i) => s + (i.inputSize ?? 0), 0) : null, after };
}
