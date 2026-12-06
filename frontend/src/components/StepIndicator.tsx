"use client";

import { Check } from "lucide-react";
import { useI18n } from "@/i18n/client";

export const STEPS = ["steps.select", "steps.upload", "steps.configure", "steps.process", "steps.preview", "steps.download"] as const;

/** Where the user is in: Select tool › Upload › Configure › Process › Preview › Download. */
export function StepIndicator({ current }: { current: number }) {
  const { t } = useI18n();
  return (
    <ol aria-label={t("steps.aria")} className="flex items-center gap-1 overflow-x-auto pb-1 text-xs [scrollbar-width:none]">
      {STEPS.map((label, index) => {
        const done = index < current;
        const active = index === current;
        return (
          <li key={label} aria-current={active ? "step" : undefined} className="flex shrink-0 items-center gap-1">
            <span className={`grid size-6 place-items-center rounded-full font-bold ${
              done ? "bg-primary text-on-primary" : active ? "border-2 border-primary text-primary" : "bg-surface-muted text-muted"}`}>
              {done ? <Check aria-hidden="true" className="size-3.5" /> : index + 1}
            </span>
            <span className={`${active ? "font-semibold text-text" : "text-muted"} ${active ? "" : "hidden sm:inline"}`}>
              {t(label)}
              {done && <span className="sr-only">{t("steps.done")}</span>}
            </span>
            {index < STEPS.length - 1 && <span aria-hidden="true" className="mx-1 h-px w-3 bg-border sm:w-5" />}
          </li>
        );
      })}
    </ol>
  );
}

/** Map the runner's state to a step number. */
export function stepFor(stage: string, hasFiles: boolean, downloaded: boolean): number {
  if (stage === "done") return downloaded ? 5 : 4;
  if (stage === "uploading" || stage === "processing" || stage === "local") return 3;
  return hasFiles ? 2 : 1;
}
