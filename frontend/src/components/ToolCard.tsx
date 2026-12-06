"use client";

import Link from "next/link";
import { Clock } from "lucide-react";

import type { Tool } from "@/lib/api/types";

import { Badge } from "./Badge";
import { CategoryIcon } from "./CategoryIcon";
import { useI18n } from "@/i18n/client";

export function ToolCard({ tool }: { tool: Tool }) {
  const i18n = useI18n();
  const comingSoon = tool.status === "coming-soon";
  return (
    <li className="fp-rise">
      <Link
        href={`/tools/${tool.slug}`}
        className="flex h-full min-h-touch gap-3 rounded-card border border-border bg-surface p-4 shadow-card transition hover:-translate-y-0.5 hover:border-primary"
      >
        <span className="grid size-10 shrink-0 place-items-center rounded-card bg-surface-muted text-primary">
          <CategoryIcon category={tool.category} />
        </span>
        <span className="flex min-w-0 flex-col gap-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-text">{i18n.toolName(tool)}</span>
            {comingSoon && (
              <Badge>
                <Clock aria-hidden="true" className="size-3" />
                {i18n.t("tool.comingSoon")}
              </Badge>
            )}
          </span>
          <span className="text-sm text-muted">{i18n.toolDescription(tool)}</span>
        </span>
      </Link>
    </li>
  );
}
