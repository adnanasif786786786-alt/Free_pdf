import Link from "next/link";
import { ChevronLeft, Info } from "lucide-react";
import type { ReactNode } from "react";

import type { Tool } from "@/lib/api/types";
import { howToSteps, toolFaq } from "@/lib/tool-content";

import { Badge } from "./Badge";
import { CategoryIcon } from "./CategoryIcon";
import { FaqAccordion } from "./FaqAccordion";
import { createI18n, type Locale } from "@/i18n";

/** The one layout every tool page shares. `children` is the working area. */
export function ToolPageLayout({
  tool,
  categoryName,
  locale = "en",
  children,
}: {
  tool: Tool;
  categoryName: string;
  locale?: Locale;
  children: ReactNode;
}) {
  const i18n = createI18n(locale);
  const { t } = i18n;
  const name = i18n.toolName(tool);
  const note = i18n.toolNote(tool);
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-10">
      <div className="fp-rise">
        <Link
          href="/#tools"
          className="mb-4 inline-flex min-h-touch items-center gap-1 rounded-card pe-3 text-sm font-medium text-muted hover:text-text"
        >
          <ChevronLeft aria-hidden="true" className="size-4 rtl:-scale-x-100" />
          {t("page.back")}
        </Link>
        <div className="flex items-start gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-card bg-surface-muted text-primary">
            <CategoryIcon category={tool.category} className="size-6" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium text-muted">{categoryName}</p>
            <h1 className="text-3xl font-extrabold tracking-tight">{name}</h1>
            <p className="mt-2 text-muted">{i18n.toolDescription(tool)}</p>
            {tool.status === "coming-soon" && (
              <div className="mt-3">
                <Badge tone="accent">{t("tool.comingSoon")}</Badge>
              </div>
            )}
          </div>
        </div>
      </div>

      <section aria-label={t("page.workspace", { name })}>{children}</section>

      {note && (
        <aside aria-label={t("page.noteAria")} className="flex gap-3 rounded-card border border-border bg-surface-muted p-4 text-sm">
          <Info aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-primary" />
          <p>
            <strong className="font-semibold">{t("page.goodToKnow")}</strong>
            {note}
          </p>
        </aside>
      )}

      <section aria-labelledby="howto-title">
        <h2 id="howto-title" className="mb-4 text-xl font-bold">
          {t("page.howTo", { name })}
        </h2>
        <ol className="flex flex-col gap-3">
          {howToSteps(tool, i18n).map((step, index) => (
            <li key={step.title} className="flex gap-4 rounded-card border border-border bg-surface p-4">
              <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary text-sm font-bold text-on-primary">
                {index + 1}
              </span>
              <div>
                <h3 className="font-semibold">{step.title}</h3>
                <p className="text-sm text-muted">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="tool-faq-title">
        <h2 id="tool-faq-title" className="mb-4 text-xl font-bold">
          {t("page.questions")}
        </h2>
        <FaqAccordion items={toolFaq(tool, i18n)} />
      </section>
    </div>
  );
}
