"use client";

import type { CategoryInfo, ToolCategory } from "@/lib/api/types";

import { CategoryIcon } from "./CategoryIcon";
import { useI18n } from "@/i18n/client";

export type CategoryFilter = ToolCategory | "all";

/** Filter buttons; the row scrolls sideways inside itself, never the page. */
export function CategoryTabs({
  categories,
  active,
  onChange,
}: {
  categories: CategoryInfo[];
  active: CategoryFilter;
  onChange: (value: CategoryFilter) => void;
}) {
  const i18n = useI18n();
  const items: { slug: CategoryFilter; name: string }[] = [
    { slug: "all", name: i18n.t("explorer.all") },
    ...categories.map((c) => ({ slug: c.slug, name: i18n.categoryName(c) })),
  ];
  return (
    <div className="-mx-4 overflow-x-auto px-4 [scrollbar-width:none]">
      <ul aria-label={i18n.t("explorer.filter")} className="flex w-max gap-2 pb-1">
        {items.map((item) => {
          const selected = item.slug === active;
          return (
            <li key={item.slug}>
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onChange(item.slug)}
                className={`inline-flex min-h-touch items-center gap-2 whitespace-nowrap rounded-full border px-4 text-sm font-medium transition-colors ${
                  selected
                    ? "border-primary bg-primary text-on-primary"
                    : "border-border bg-surface text-text hover:bg-surface-muted"
                }`}
              >
                {item.slug !== "all" && <CategoryIcon category={item.slug} className="size-4" />}
                {item.name}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
