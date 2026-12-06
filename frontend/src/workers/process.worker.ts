/// <reference lib="webworker" />
/** Runs browser-side tools off the main thread. */
import { IMAGE_OPS } from "@/lib/client/image-ops";
import { ClientToolError, PDF_OPS } from "@/lib/client/pdf-ops";

export interface WorkerRequest {
  tool: string;
  inputs: ArrayBuffer[];
  types: string[];
  options: Record<string, unknown>;
}

export type WorkerResponse =
  | { ok: true; files: { name: string; mime: string; bytes: Uint8Array }[] }
  | { ok: false; userError?: string; error?: string };

self.onmessage = async (event: MessageEvent<WorkerRequest>) => {
  const { tool, inputs, types, options } = event.data;
  try {
    const bytes = inputs.map((b) => new Uint8Array(b));
    const files = PDF_OPS[tool]
      ? await PDF_OPS[tool](bytes, options)
      : IMAGE_OPS[tool]
        ? await IMAGE_OPS[tool](bytes, types, options)
        : (() => { throw new Error(`no browser engine for ${tool}`); })();
    const response: WorkerResponse = { ok: true, files };
    (self as unknown as Worker).postMessage(response, files.map((f) => f.bytes.buffer as ArrayBuffer));
  } catch (error) {
    const response: WorkerResponse =
      error instanceof ClientToolError ? { ok: false, userError: error.message } : { ok: false, error: String(error) };
    (self as unknown as Worker).postMessage(response);
  }
};
