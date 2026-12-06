"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import type { CategoryInfo, Tool } from "@/lib/api/types";
import { HISTORY_EVENT } from "@/lib/history/store";
import { loadRecentTools } from "@/lib/history/recent-tools";
import { searchTools } from "@/lib/search";
import { groupToolsByCategory } from "@/lib/tools";

import { CategoryTabs, type CategoryFilter } from "./CategoryTabs";
import { SearchBar } from "./SearchBar";
import { ToolCard } from "./ToolCard";
import { useI18n } from "@/i18n/client";

export function ToolExplorer({ categories, tools }: { categories: CategoryInfo[]; tools: Tool[] }) {
  const i18n = useI18n();
  const { t } = i18n;
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<CategoryFilter>("all");
  const [recent, setRecent] = useState<string[]>([]);

  // Device-only list; read after mount so server and client HTML match.
  useEffect(() => {
    const refresh = () => setRecent(loadRecentTools());
    refresh();
    window.addEventListener(HISTORY_EVENT, refresh);
    return () => window.removeEventListener(HISTORY_EVENT, refresh);
  }, []);
  const searching = query.trim().length > 0;
  const recentTools = useMemo(
    () => recent.map((slug) => tools.find((t) => t.slug === slug)).filter((t): t is Tool => Boolean(t)),
    [recent, tools],
  );

  const filtered = useMemo(() => {
    const inCategory = category === "all" ? tools : tools.filter((t) => t.category === category);
    return searchTools(inCategory, query);
  }, [tools, category, query]);

  const groups = groupToolsByCategory(categories, filtered);

  return (
    <div className="flex flex-col gap-6">
      <SearchBar value={query} onChange={setQuery} resultCount={filtered.length} />
      {recentTools.length > 0 && !searching && (
        <nav aria-label={t("explorer.recentAria")} className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold text-muted">{t("explorer.recent")}</span>
          {recentTools.map((tool) => (
            <Link key={tool.slug} href={`/tools/${tool.slug}`}
              className="inline-flex min-h-touch items-center rounded-full border border-border bg-surface px-4 text-sm font-medium hover:border-primary">
              {i18n.toolName(tool)}
            </Link>
          ))}
        </nav>
      )}
      <CategoryTabs categories={categories} active={category} onChange={setCategory} />

      {filtered.length === 0 ? (
        <p className="rounded-panel border border-border bg-surface p-6 text-center text-muted">
          {t("search.none", { q: query })}
        </p>
      ) : searching ? (
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((tool) => (
            <ToolCard key={tool.slug} tool={tool} />
          ))}
        </ul>
      ) : (
        groups.map(({ category: info, tools: groupTools }) => (
          <section key={info.slug} aria-labelledby={`cat-${info.slug}`}>
            <h3 id={`cat-${info.slug}`} className="mb-3 text-lg font-bold">
              {i18n.categoryName(info)}
            </h3>
            <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {groupTools.map((tool) => (
                <ToolCard key={tool.slug} tool={tool} />
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}
