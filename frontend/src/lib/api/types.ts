/** Mirrors the backend tool registry (backend/app/registry/models.py). */

export type ToolCategory =
  | "organize"
  | "optimize"
  | "convert-to-pdf"
  | "convert-from-pdf"
  | "images"
  | "edit"
  | "security"
  | "ai";

export type ToolEngine = "browser" | "server" | "hybrid";

export type ToolStatus = "live" | "coming-soon";

export interface Tool {
  slug: string;
  name: string;
  category: ToolCategory;
  description: string;
  keywords: string[];
  accepted_mime_types: string[];
  max_files: number;
  min_files: number;
  /** Several files allowed; each is processed on its own (per-file results). */
  batch?: boolean;
  /** Has its own page and API (e.g. the AI assistant), not the file-job runner. */
  interactive?: boolean;
  /** What may not convert perfectly (converters only). */
  note: string | null;
  engine: ToolEngine;
  status: ToolStatus;
  popular: boolean;
  options_schema: Record<string, unknown>;
  /** Translations from the registry, e.g. i18n.ur.name. */
  i18n?: { ur?: { name: string; description: string; keywords: string[]; note: string | null } };
}

export interface CategoryInfo {
  slug: ToolCategory;
  name: string;
  i18n?: { ur?: { name: string } };
}

export interface Limits {
  max_file_size_mb: number;
  max_job_size_mb: number;
  retention_minutes: number;
}

export interface ToolsResponse {
  categories: CategoryInfo[];
  tools: Tool[];
  limits: Limits;
}

export type JobState = "queued" | "running" | "done" | "failed";

export interface JobOutput {
  name: string;
  size: number;
  mime: string;
  /** Input file it came from (batch jobs). */
  source?: string | null;
  /** Download URL for this one file (when the job is done). */
  url?: string | null;
}

export interface JobInput {
  name: string;
  size: number;
}

/** Per-file outcome of a batch job. */
export interface FileResult {
  input: string;
  ok: boolean;
  error: ApiErrorBody | null;
  outputs: number[];
  summary: JobSummary | null;
}

export interface JobStatus {
  job_id: string;
  tool: string;
  status: JobState;
  progress: number;
  message: string;
  error: ApiErrorBody | null;
  outputs: JobOutput[];
  inputs?: JobInput[];
  file_results?: FileResult[];
  summary: JobSummary | null;
  download_url: string | null;
  created_at?: string;
  expires_at?: string | null;
}

export interface JobSummary {
  message: string;
  details: Record<string, string>;
}

export interface HealthResponse {
  status: "ok";
  version: string;
}

/** Every backend error has this shape. */
export interface ApiErrorBody {
  code: string;
  message: string;
}
