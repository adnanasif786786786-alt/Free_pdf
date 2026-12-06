"use client";

import { Languages } from "lucide-react";

import { switchLocale, useI18n } from "@/i18n/client";

/** One button: shows the other language's name in that language. */
export function LanguageToggle() {
  const { t, locale } = useI18n();
  const next = locale === "ur" ? "en" : "ur";
  return (
    <button
      type="button"
      onClick={() => switchLocale(next)}
      data-lang-toggle=""
      aria-label={t("lang.switchAria")}
      lang={next}
      className="inline-flex min-h-touch min-w-touch shrink-0 items-center justify-center gap-1.5 rounded-card px-2 text-sm font-semibold text-text hover:bg-surface-muted sm:px-3"
    >
      <Languages aria-hidden="true" className="hidden size-5 min-[400px]:block" />
      <span>{t("lang.switchTo")}</span>
    </button>
  );
}
