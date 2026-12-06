import { Clock } from "lucide-react";

import type { Tool } from "@/lib/api/types";
import { acceptedLabel } from "@/lib/tool-content";
import { createI18n, type Locale } from "@/i18n";

/** Disabled upload area for tools that are not built yet. No fake actions. */
export function ComingSoonPanel({ tool, locale = "en" }: { tool: Tool; locale?: Locale }) {
  const i18n = createI18n(locale);
  const { t } = i18n;
  return (
    <div
      aria-disabled="true"
      className="flex flex-col items-center gap-3 rounded-panel border-2 border-dashed border-border bg-surface-muted px-6 py-12 text-center"
    >
      <Clock aria-hidden="true" className="size-10 text-muted" />
      <p className="text-lg font-semibold">{t("soon.title", { name: i18n.toolName(tool) })}</p>
      <p className="max-w-sm text-sm text-muted">
        {t("soon.text", { types: acceptedLabel(tool, i18n) })}
      </p>
      <button
        type="button"
        disabled
        className="mt-2 inline-flex min-h-touch cursor-not-allowed items-center rounded-card bg-primary px-6 font-semibold text-on-primary opacity-50"
      >
        {t("drop.chooseFiles")}
      </button>
    </div>
  );
}
