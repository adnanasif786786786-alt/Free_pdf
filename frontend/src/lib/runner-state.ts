/** State machine for a tool run, kept pure so it can be unit tested. */
import type { JobStatus } from "./api/types";
import type { LocalResult } from "./client/run-local";

export type Stage = "select" | "local" | "uploading" | "processing" | "done" | "error";

export interface RunnerState {
  stage: Stage;
  uploadFraction: number;
  job: JobStatus | null;
  /** Set when the job ran on the device instead of the server. */
  local: LocalResult | null;
  error: string | null;
}

export type RunnerAction =
  | { type: "start" }
  | { type: "local-start" }
  | { type: "local-done"; result: LocalResult }
  | { type: "upload-progress"; fraction: number }
  | { type: "uploaded"; job: JobStatus }
  | { type: "job-update"; job: JobStatus }
  | { type: "fail"; message: string }
  | { type: "reset" };

export const initialRunnerState: RunnerState = {
  stage: "select",
  uploadFraction: 0,
  job: null,
  local: null,
  error: null,
};

function fromJob(state: RunnerState, job: JobStatus): RunnerState {
  if (job.status === "done") return { ...state, stage: "done", job, error: null };
  if (job.status === "failed") {
    return {
      ...state,
      stage: "error",
      job,
      error: job.error?.message ?? "Processing failed. Please try again.",
    };
  }
  return { ...state, stage: "processing", job };
}

export function runnerReducer(state: RunnerState, action: RunnerAction): RunnerState {
  switch (action.type) {
    case "start":
      return { stage: "uploading", uploadFraction: 0, job: null, local: null, error: null };
    case "local-start":
      return { ...initialRunnerState, stage: "local" };
    case "local-done":
      return { ...initialRunnerState, stage: "done", local: action.result };
    case "upload-progress":
      return state.stage === "uploading"
        ? { ...state, uploadFraction: Math.max(state.uploadFraction, Math.min(1, action.fraction)) }
        : state;
    case "uploaded":
      return fromJob({ ...state, uploadFraction: 1 }, action.job);
    case "job-update":
      return state.stage === "processing" ? fromJob(state, action.job) : state;
    case "fail":
      return { ...state, stage: "error", error: action.message };
    case "reset":
      return initialRunnerState;
  }
}
