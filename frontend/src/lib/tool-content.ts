/**
 * Text for tool pages, built from registry fields only, so it can never
 * disagree with what the API actually accepts.
 */
import { createI18n, type I18n } from "../i18n";

import type { Tool } from "./api/types";

const MIME_LABELS: Record<string, string> = {
  "application/pdf": "PDF",
  "application/msword": "DOC",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
  "application/vnd.ms-excel": "XLS",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "XLSX",
  "application/vnd.ms-powerpoint": "PPT",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation": "PPTX",
  "image/jpeg": "JPG",
  "image/png": "PNG",
  "image/webp": "WebP",
  "image/heic": "HEIC",
  "text/html": "HTML",
  "text/plain": "TXT",
  "text/csv": "CSV",
};

export const RETENTION_MINUTES = 60;

const EN = createI18n("en");

/** "PDF", "DOC or DOCX", "JPG, PNG or WebP" (in the interface language). */
export function acceptedLabel(tool: Tool, i18n: I18n = EN): string {
  const labels = [...new Set(tool.accepted_mime_types.map((m) => MIME_LABELS[m] ?? m))];
  if (labels.length <= 1) return labels[0] ?? "";
  return `${labels.slice(0, -1).join(i18n.t("page.listSep"))}${i18n.t("page.or")}${labels[labels.length - 1]}`;
}

function fileWord(tool: Tool, i18n: I18n): string {
  return tool.max_files > 1 ? i18n.t("page.manyFiles", { n: tool.max_files }) : i18n.t("page.oneFile");
}

export function howToSteps(tool: Tool, i18n: I18n = EN): { title: string; text: string }[] {
  const { t } = i18n;
  return [
    { title: t("page.step1.title"), text: t("page.step1.text", { files: fileWord(tool, i18n), types: acceptedLabel(tool, i18n) }) },
    { title: t("page.step2.title"), text: t("page.step2.text") },
    { title: t("page.step3.title"), text: t("page.step3.text") },
  ];
}

export function toolFaq(tool: Tool, i18n: I18n = EN): { question: string; answer: string }[] {
  const { t } = i18n;
  const where = tool.engine === "server" ? t("page.faqWhat.server") : t("page.faqWhat.hybrid");
  return [
    { question: t("page.faqFree.q", { name: i18n.toolName(tool) }), answer: t("page.faqFree.a") },
    {
      question: t("page.faqWhich.q"),
      answer: t("page.faqWhich.a", { types: acceptedLabel(tool, i18n), files: fileWord(tool, i18n) }),
    },
    { question: t("page.faqWhat.q"), answer: `${where} ${t("page.faqWhat.deleted", { n: RETENTION_MINUTES })}` },
  ];
}
