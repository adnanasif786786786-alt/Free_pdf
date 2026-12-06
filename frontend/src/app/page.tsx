import { FileCheck2, Lock, Smartphone, Sparkles, Upload, Download, SlidersHorizontal } from "lucide-react";

import { FaqAccordion } from "@/components/FaqAccordion";
import { LoadError } from "@/components/LoadError";
import { RecentFiles } from "@/components/RecentFiles";
import { ToolCard } from "@/components/ToolCard";
import { ToolExplorer } from "@/components/ToolExplorer";
import { ApiError } from "@/lib/api/client";
import { serverApi } from "@/lib/api/server";
import type { ToolsResponse } from "@/lib/api/types";
import { RETENTION_MINUTES } from "@/lib/tool-content";
import { getI18n } from "@/i18n/server";

// Tools come from the live API on every request, never baked in at build time.
export const dynamic = "force-dynamic";

async function loadTools(): Promise<ToolsResponse | ApiError> {
  try {
    return await serverApi().getTools();
  } catch (error) {
    if (error instanceof ApiError) return error;
    throw error;
  }
}

const WHY = [
  { icon: Sparkles, key: "home.why1" },
  { icon: Smartphone, key: "home.why2" },
  { icon: Lock, key: "home.why3" },
  { icon: FileCheck2, key: "home.why4" },
] as const;

const STEPS = [
  { icon: Upload, key: "home.step1" },
  { icon: SlidersHorizontal, key: "home.step2" },
  { icon: Download, key: "home.step3" },
] as const;

const FAQ = ["home.faq1", "home.faq2", "home.faq3", "home.faq4"] as const;

export default async function HomePage() {
  const [result, i18n] = await Promise.all([loadTools(), getI18n()]);
  const { t } = i18n;
  if (result instanceof ApiError) {
    return <LoadError title={t("home.loadError")} message={i18n.error(result.code, result.message)} />;
  }
  const vars = { n: RETENTION_MINUTES };
  const faq = FAQ.map((k) => ({ question: t(`${k}.q`), answer: t(`${k}.a`, vars) }));

  const popular = result.tools.filter((tool) => tool.popular);
  const liveCount = result.tools.filter((tool) => tool.status === "live").length;

  return (
    <div className="flex flex-col gap-16">
      <section aria-labelledby="hero-title" className="fp-rise pt-4 text-center sm:pt-10">
        <h1 id="hero-title" className="mx-auto max-w-3xl text-4xl font-extrabold tracking-tight text-balance sm:text-5xl">
          {t("home.heroBefore")}<span className="text-primary">{t("home.heroFree")}</span>{t("home.heroAfter")}
        </h1>
        <p className="mx-auto mt-4 max-w-xl text-lg text-muted text-pretty">
          {t("home.heroSub")}
        </p>
        <p className="mt-3 text-sm text-muted">
          {t("home.count", { total: result.tools.length, live: liveCount })}
        </p>
      </section>

      {popular.length > 0 && (
        <section aria-labelledby="popular-title">
          <h2 id="popular-title" className="mb-4 text-2xl font-bold">{t("home.popular")}</h2>
          <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {popular.map((tool) => (
              <ToolCard key={tool.slug} tool={tool} />
            ))}
          </ul>
        </section>
      )}

      <RecentFiles compact />

      <section id="tools" aria-labelledby="tools-title" className="scroll-mt-20">
        <h2 id="tools-title" className="mb-4 text-2xl font-bold">{t("home.allTools")}</h2>
        <ToolExplorer categories={result.categories} tools={result.tools} />
      </section>

      <section aria-labelledby="why-title">
        <h2 id="why-title" className="mb-4 text-2xl font-bold">{t("home.why")}</h2>
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {WHY.map(({ icon: Icon, key }) => (
            <li key={key} className="rounded-card border border-border bg-surface p-5">
              <Icon aria-hidden="true" className="size-6 text-primary" />
              <h3 className="mt-3 font-semibold">{t(`${key}.title`)}</h3>
              <p className="mt-1 text-sm text-muted">{t(`${key}.text`, vars)}</p>
            </li>
          ))}
        </ul>
      </section>

      <section id="how-it-works" aria-labelledby="how-title" className="scroll-mt-20">
        <h2 id="how-title" className="mb-4 text-2xl font-bold">{t("home.how")}</h2>
        <ol className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {STEPS.map(({ icon: Icon, key }, index) => (
            <li key={key} className="flex gap-4 rounded-card border border-border bg-surface p-5">
              <span className="grid size-10 shrink-0 place-items-center rounded-full bg-primary font-bold text-on-primary">
                {index + 1}
              </span>
              <div>
                <h3 className="flex items-center gap-2 font-semibold">
                  <Icon aria-hidden="true" className="size-4 text-primary" />
                  {t(`${key}.title`)}
                </h3>
                <p className="mt-1 text-sm text-muted">{t(`${key}.text`)}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section id="faq" aria-labelledby="faq-title" className="scroll-mt-20">
        <h2 id="faq-title" className="mb-4 text-2xl font-bold">{t("home.questions")}</h2>
        <FaqAccordion items={faq} />
      </section>
    </div>
  );
}
