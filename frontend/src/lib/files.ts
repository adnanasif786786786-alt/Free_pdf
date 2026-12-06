/** Client-side checks that mirror the server's (the server still re-checks). */
import type { Limits, Tool } from "./api/types";
import { createI18n, type I18n } from "../i18n";

const EN = createI18n("en");

const MB = 1024 * 1024;

/** Extensions per MIME type, used for the file picker and for files with no MIME. */
const MIME_EXTENSIONS: Record<string, string[]> = {
  "application/pdf": [".pdf"],
  "application/msword": [".doc"],
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  "application/vnd.ms-excel": [".xls"],
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
  "application/vnd.ms-powerpoint": [".ppt"],
  "application/vnd.openxmlformats-officedocument.presentationml.presentation": [".pptx"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/png": [".png"],
  "image/webp": [".webp"],
  "image/heic": [".heic", ".heif"],
  "text/html": [".html", ".htm"],
  "text/plain": [".txt"],
  "text/csv": [".csv"],
};

export function acceptAttribute(tool: Tool): string {
  const parts = new Set<string>();
  for (const mime of tool.accepted_mime_types) {
    parts.add(mime);
    for (const ext of MIME_EXTENSIONS[mime] ?? []) parts.add(ext);
  }
  return [...parts].join(",");
}

function extension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot).toLowerCase() : "";
}

export function isAcceptedFile(tool: Tool, file: { name: string; type: string }): boolean {
  const ext = extension(file.name);
  return tool.accepted_mime_types.some(
    (mime) => file.type === mime || (MIME_EXTENSIONS[mime] ?? []).includes(ext),
  );
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < MB) return `${(bytes / 1024).toFixed(bytes < 10 * 1024 ? 1 : 0)} KB`;
  return `${(bytes / MB).toFixed(bytes < 10 * MB ? 1 : 0)} MB`;
}

export interface FileProblem {
  name: string;
  message: string;
}

/**
 * Check new files against the tool and limits, given the files already chosen.
 * Returns the files to add and a message for each rejected one.
 */
export function checkNewFiles<T extends { name: string; type: string; size: number }>(
  tool: Tool,
  limits: Limits,
  existing: T[],
  incoming: T[],
  i18n: I18n = EN,
): { accepted: T[]; problems: FileProblem[] } {
  const { t } = i18n;
  const toolName = i18n.toolName(tool);
  const accepted: T[] = [];
  const problems: FileProblem[] = [];
  let total = existing.reduce((sum, f) => sum + f.size, 0);
  for (const file of incoming) {
    if (!isAcceptedFile(tool, file)) {
      problems.push({ name: file.name, message: t("files.wrongType", { tool: toolName }) });
    } else if (file.size === 0) {
      problems.push({ name: file.name, message: t("files.empty") });
    } else if (file.size > limits.max_file_size_mb * MB) {
      problems.push({ name: file.name, message: t("files.tooLarge", { mb: limits.max_file_size_mb }) });
    } else if (existing.length + accepted.length >= tool.max_files) {
      const limit = tool.max_files === 1 ? t("page.oneFile") : t("page.manyFiles", { n: tool.max_files });
      problems.push({ name: file.name, message: t("files.tooMany", { tool: toolName, limit }) });
    } else if (total + file.size > limits.max_job_size_mb * MB) {
      problems.push({ name: file.name, message: t("files.totalTooLarge", { mb: limits.max_job_size_mb }) });
    } else {
      accepted.push(file);
      total += file.size;
    }
  }
  return { accepted, problems };
}

export function moveItem<T>(items: T[], from: number, to: number): T[] {
  if (to < 0 || to >= items.length || from === to) return items;
  const copy = [...items];
  const [item] = copy.splice(from, 1);
  copy.splice(to, 0, item as T);
  return copy;
}
