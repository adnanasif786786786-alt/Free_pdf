/** Browser-side job API: upload with real byte progress, then poll status. */
import { ApiError } from "./client";
import type { JobStatus } from "./types";

const NETWORK_MESSAGE =
  "The upload was interrupted. Check your connection and try again.";

export function browserApiBase(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/+$/, "");
}

function parseError(status: number, text: string): ApiError {
  try {
    const body = JSON.parse(text) as { code?: unknown; message?: unknown };
    if (typeof body.code === "string" && typeof body.message === "string") {
      return new ApiError(body.code, body.message, status);
    }
  } catch {
    // fall through
  }
  return new ApiError("http_error", "The server couldn't handle that. Please try again.", status);
}

export interface UploadRequest {
  tool: string;
  files: File[];
  options: Record<string, unknown>;
  onProgress?: (fraction: number) => void;
  signal?: AbortSignal;
}

/** XMLHttpRequest is used because fetch has no upload progress events. */
export function uploadJob(
  { tool, files, options, onProgress, signal }: UploadRequest,
  base = browserApiBase(),
): Promise<JobStatus> {
  const form = new FormData();
  form.append("tool", tool); // tool first, files after
  form.append("options", JSON.stringify(options));
  for (const file of files) form.append("files", file, file.name);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${base}/api/v1/jobs`);
    xhr.responseType = "text";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(event.loaded / event.total);
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as JobStatus);
        } catch {
          reject(new ApiError("invalid_response", "The server sent an unexpected reply.", xhr.status));
        }
      } else {
        reject(parseError(xhr.status, xhr.responseText));
      }
    };
    xhr.onerror = () => reject(new ApiError("network_error", NETWORK_MESSAGE, 0));
    xhr.onabort = () => reject(new ApiError("aborted", "Upload cancelled.", 0));
    signal?.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(form);
  });
}

export async function getJobStatus(
  jobId: string,
  base = browserApiBase(),
  fetchImpl: typeof fetch = fetch,
): Promise<JobStatus> {
  let response: Response;
  try {
    response = await fetchImpl(`${base}/api/v1/jobs/${encodeURIComponent(jobId)}`, {
      cache: "no-store",
    });
  } catch {
    throw new ApiError("network_error", NETWORK_MESSAGE, 0);
  }
  const text = await response.text();
  if (!response.ok) throw parseError(response.status, text);
  return JSON.parse(text) as JobStatus;
}

/** Poll until the job is done or failed. Backs off from 500 ms to 2 s. */
export async function waitForJob(
  jobId: string,
  onUpdate: (status: JobStatus) => void,
  {
    signal,
    get = getJobStatus,
    sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms)),
  }: {
    signal?: AbortSignal;
    get?: (id: string) => Promise<JobStatus>;
    sleep?: (ms: number) => Promise<void>;
  } = {},
): Promise<JobStatus> {
  let delay = 500;
  for (;;) {
    if (signal?.aborted) throw new ApiError("aborted", "Cancelled.", 0);
    const status = await get(jobId);
    onUpdate(status);
    if (status.status === "done" || status.status === "failed") return status;
    await sleep(delay);
    delay = Math.min(2000, Math.round(delay * 1.5));
  }
}

export function absoluteDownloadUrl(status: JobStatus, base = browserApiBase()): string | null {
  return status.download_url ? `${base}${status.download_url}` : null;
}

export function absoluteUrl(path: string | null | undefined, base = browserApiBase()): string | null {
  return path ? `${base}${path}` : null;
}

/** Delete a job's files on the server now. A job that's already gone counts as deleted. */
export async function deleteJob(
  jobId: string,
  base = browserApiBase(),
  fetchImpl: typeof fetch = fetch,
): Promise<void> {
  let response: Response;
  try {
    response = await fetchImpl(`${base}/api/v1/jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" });
  } catch {
    throw new ApiError("network_error", "Couldn't reach the server. Check your connection and try again.", 0);
  }
  if (response.ok || response.status === 404) return;
  throw parseError(response.status, await response.text());
}
