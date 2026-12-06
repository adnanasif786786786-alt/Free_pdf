"use client";

import { Search, X } from "lucide-react";
import { useI18n } from "@/i18n/client";

export function SearchBar({
  value,
  onChange,
  resultCount,
}: {
  value: string;
  onChange: (value: string) => void;
  resultCount: number;
}) {
  const { t } = useI18n();
  return (
    <div role="search" className="relative">
      <label htmlFor="tool-search" className="sr-only">
        {t("search.label")}
      </label>
      <Search
        aria-hidden="true"
        className="pointer-events-none absolute start-4 top-1/2 size-5 -translate-y-1/2 text-muted"
      />
      <input
        id="tool-search"
        type="search"
        inputMode="search"
        autoComplete="off"
        placeholder={t("search.placeholder")}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-describedby="tool-search-count"
        className="min-h-12 w-full rounded-panel border border-border bg-surface py-3 ps-12 pe-12 text-base text-text shadow-card placeholder:text-muted"
      />
      {value && (
        <button
          type="button"
          onClick={() => onChange("")}
          aria-label={t("search.clear")}
          className="absolute end-1 top-1/2 grid size-touch -translate-y-1/2 place-items-center rounded-card text-muted hover:text-text"
        >
          <X aria-hidden="true" className="size-5" />
        </button>
      )}
      <p id="tool-search-count" aria-live="polite" className="sr-only">
        {resultCount === 1 ? t("search.countOne") : t("search.countMany", { n: resultCount })}
      </p>
    </div>
  );
}
