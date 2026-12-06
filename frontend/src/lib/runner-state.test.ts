import { describe, expect, it } from "vitest";

import { ApiError } from "./api/client";
import { waitForJob } from "./api/jobs";
import type { JobStatus } from "./api/types";
import { initialRunnerState, runnerReducer } from "./runner-state";

function job(status: JobStatus["status"], extra: Partial<JobStatus> = {}): JobStatus {
  return {
    job_id: "j", tool: "rotate-pdf", status, progress: 0, message: "", error: null,
    outputs: [], summary: null, download_url: status === "done" ? "/api/v1/jobs/j/download" : null, ...extra,
  };
}

describe("runnerReducer", () => {
  it("goes select → uploading → processing → done", () => {
    let s = runnerReducer(initialRunnerState, { type: "start" });
    expect(s.stage).toBe("uploading");
    s = runnerReducer(s, { type: "upload-progress", fraction: 0.4 });
    s = runnerReducer(s, { type: "upload-progress", fraction: 0.2 }); // never goes backwards
    expect(s.uploadFraction).toBe(0.4);
    s = runnerReducer(s, { type: "uploaded", job: job("queued") });
    expect(s.stage).toBe("processing");
    s = runnerReducer(s, { type: "job-update", job: job("done") });
    expect(s.stage).toBe("done");
  });

  it("shows the server's error message on failure", () => {
    let s = runnerReducer(initialRunnerState, { type: "start" });
    s = runnerReducer(s, { type: "uploaded", job: job("queued") });
    s = runnerReducer(s, {
      type: "job-update",
      job: job("failed", { error: { code: "pdf_encrypted", message: "Locked PDF." } }),
    });
    expect(s).toMatchObject({ stage: "error", error: "Locked PDF." });
  });

  it("tracks on-device runs", () => {
    let s = runnerReducer(initialRunnerState, { type: "local-start" });
    expect(s.stage).toBe("local");
    s = runnerReducer(s, { type: "local-done", result: { name: "a.pdf", url: "blob:x", size: 1, count: 1, mime: "application/pdf" } });
    expect(s).toMatchObject({ stage: "done", local: { name: "a.pdf" }, job: null });
  });

  it("resets", () => {
    const s = runnerReducer({ ...initialRunnerState, stage: "error", error: "x" }, { type: "reset" });
    expect(s).toEqual(initialRunnerState);
  });
});

describe("waitForJob", () => {
  it("polls until done with backoff", async () => {
    const seq = [job("queued"), job("running"), job("done")];
    const sleeps: number[] = [];
    const updates: string[] = [];
    const result = await waitForJob("j", (s) => updates.push(s.status), {
      get: async () => seq.shift() as JobStatus,
      sleep: async (ms) => {
        sleeps.push(ms);
      },
    });
    expect(result.status).toBe("done");
    expect(updates).toEqual(["queued", "running", "done"]);
    expect(sleeps).toEqual([500, 750]);
  });

  it("stops when aborted", async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(
      waitForJob("j", () => {}, { signal: controller.signal, get: async () => job("queued") }),
    ).rejects.toBeInstanceOf(ApiError);
  });
});
