/** Small, dependency-free translation helpers shared by server and client code. */
import type { CategoryInfo, Tool } from "../lib/api/types";

import { errorText } from "./errors";
import { dirFor, intlTag, type Locale } from "./locale";
import { en, ur, type MessageKey } from "./messages";
import { phraseUr } from "./phrases";

export type Vars = Record<string, string | number>;

export function interpolate(template: string, vars: Vars = {}): string {
  return template.replace(/\{(\w+)\}/g, (whole, name: string) => (name in vars ? String(vars[name]) : whole));
}

export interface I18n {
  locale: Locale;
  dir: "ltr" | "rtl";
  t: (key: MessageKey, vars?: Vars) => string;
  /** Text that arrives as English data (option labels, worker errors). */
  phrase: (english: string) => string;
  error: (code: string | null | undefined, message: string) => string;
  toolName: (tool: Pick<Tool, "name" | "i18n">) => string;
  toolDescription: (tool: Pick<Tool, "description" | "i18n">) => string;
  toolNote: (tool: Pick<Tool, "note" | "i18n">) => string | null;
  categoryName: (category: CategoryInfo) => string;
  date: (ms: number) => string;
}

export function createI18n(locale: Locale): I18n {
  const table = locale === "ur" ? ur : en;
  const urTool = (tool: Pick<Tool, "i18n">) => (locale === "ur" ? tool.i18n?.ur : undefined);
  return {
    locale,
    dir: dirFor(locale),
    t: (key, vars) => interpolate(table[key] ?? en[key], vars),
    phrase: (english) => (locale === "ur" ? phraseUr(english) : english),
    error: (code, message) => errorText(locale, code, message),
    toolName: (tool) => urTool(tool)?.name || tool.name,
    toolDescription: (tool) => urTool(tool)?.description || tool.description,
    toolNote: (tool) => (locale === "ur" && tool.i18n?.ur?.note) || tool.note,
    categoryName: (c) => (locale === "ur" && c.i18n?.ur?.name) || c.name,
    date: (ms) => new Date(ms).toLocaleString(intlTag(locale)),
  };
}

export type { Locale } from "./locale";
export type { MessageKey } from "./messages";
