/** Run a tool in a Web Worker and package the result like the server would. */
import type { WorkerRequest, WorkerResponse } from "@/workers/process.worker";

import type { LocalItem } from "../result-view";

import { ClientToolError } from "./pdf-ops";
import { zip } from "./zip";

export interface LocalResult {
  name: string;
  url: string; // blob: URL to download
  size: number;
  count: number;
  mime: string;
  /** Batch: one entry per successful input file. */
  items?: LocalItem[];
  errors?: { input: string; message: string }[];
  inputs?: { name: string; size: number }[];
}

type WorkerFile = { name: string; bytes: Uint8Array; mime: string };

/** "Report.pdf" + "rotated.pdf" → "Report-rotated.pdf" (same rule as the server). */
export function outputName(inputName: string, produced: string): string {
  const dot = inputName.lastIndexOf(".");
  const stem = dot > 0 ? inputName.slice(0, dot) : inputName;
  return `${stem || "file"}-${produced}`;
}

export function uniqueNames(names: string[]): string[] {
  const seen = new Map<string, number>();
  return names.map((name) => {
    const key = name.toLowerCase();
    const n = (seen.get(key) ?? 0) + 1;
    seen.set(key, n);
    if (n === 1) return name;
    const dot = name.lastIndexOf(".");
    return dot > 0 ? `${name.slice(0, dot)} (${n}).${name.slice(dot + 1)}` : `${name} (${n})`;
  });
}

async function runWorker(tool: string, files: File[], options: Record<string, unknown>): Promise<WorkerFile[]> {
  const inputs = await Promise.all(files.map((f) => f.arrayBuffer()));
  const worker = new Worker(new URL("../../workers/process.worker.ts", import.meta.url), { type: "module" });
  try {
    const response = await new Promise<WorkerResponse>((resolve, reject) => {
      worker.onmessage = (e: MessageEvent<WorkerResponse>) => resolve(e.data);
      worker.onerror = (e) => reject(new Error(e.message || "worker failed"));
      const request: WorkerRequest = { tool, inputs, types: files.map((f) => f.type), options };
      worker.postMessage(request, inputs);
    });
    if (!response.ok) {
      if (response.userError) throw new ClientToolError(response.userError);
      throw new Error(response.error ?? "browser processing failed");
    }
    return response.files as WorkerFile[];
  } finally {
    worker.terminate();
  }
}

function stemOf(name: string): string {
  return name.includes(".") ? name.slice(0, name.lastIndexOf(".")) : name;
}

export async function runInBrowser(tool: string, files: File[], options: Record<string, unknown>): Promise<LocalResult> {
  const produced = await runWorker(tool, files, options);
  const inputs = files.map((f) => ({ name: f.name, size: f.size }));
  const first = files[0]?.name ?? "file";
  const names = uniqueNames(produced.map((f) => outputName(first, f.name)));
  if (produced.length === 1) {
    const [file] = produced;
    const blob = new Blob([file!.bytes as BlobPart], { type: file!.mime });
    return { name: names[0]!, url: URL.createObjectURL(blob), size: blob.size, count: 1, mime: file!.mime, inputs };
  }
  const bundle = zip(produced.map((f, i) => ({ name: names[i]!, bytes: f.bytes })));
  const blob = new Blob([bundle as BlobPart], { type: "application/zip" });
  return { name: `${stemOf(first)}-${tool}.zip`, url: URL.createObjectURL(blob), size: blob.size, count: produced.length, mime: "application/zip", inputs };
}

/**
 * Batch on the device: each file on its own. A problem with one file is
 * reported for that file; any other failure throws so the caller can use the server.
 */
export async function runBatchInBrowser(tool: string, files: File[], options: Record<string, unknown>): Promise<LocalResult> {
  const collected: { source: string; inputSize: number; file: WorkerFile; name: string }[] = [];
  const errors: { input: string; message: string }[] = [];
  for (const input of files) {
    try {
      for (const file of await runWorker(tool, [input], options)) {
        collected.push({ source: input.name, inputSize: input.size, file, name: outputName(input.name, file.name) });
      }
    } catch (error) {
      if (error instanceof ClientToolError) errors.push({ input: input.name, message: error.message });
      else throw error;
    }
  }
  if (collected.length === 0) throw new ClientToolError(errors[0]?.message ?? "None of the files could be processed.");
  const names = uniqueNames(collected.map((c) => c.name));
  const items: LocalItem[] = collected.map((c, i) => {
    const blob = new Blob([c.file.bytes as BlobPart], { type: c.file.mime });
    return { name: names[i]!, url: URL.createObjectURL(blob), size: blob.size, mime: c.file.mime, source: c.source, inputSize: c.inputSize };
  });
  const bundle = zip(collected.map((c, i) => ({ name: names[i]!, bytes: c.file.bytes })));
  const blob = new Blob([bundle as BlobPart], { type: "application/zip" });
  return {
    name: `${tool}-${items.length}-files.zip`, url: URL.createObjectURL(blob), size: blob.size, count: items.length,
    mime: "application/zip", items, errors, inputs: files.map((f) => ({ name: f.name, size: f.size })),
  };
}
