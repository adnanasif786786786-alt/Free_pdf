"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";

import { createI18n, type I18n } from "./index";
import { DEFAULT_LOCALE, LOCALE_COOKIE, type Locale } from "./locale";

const LocaleContext = createContext<Locale>(DEFAULT_LOCALE);

export function LocaleProvider({ locale, children }: { locale: Locale; children: ReactNode }) {
  return <LocaleContext.Provider value={locale}>{children}</LocaleContext.Provider>;
}

export function useI18n(): I18n {
  const locale = useContext(LocaleContext);
  return useMemo(() => createI18n(locale), [locale]);
}

/** Save the choice (cookie for the server, one year) and reload so every page part switches. */
export function switchLocale(next: Locale): void {
  document.cookie = `${LOCALE_COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`;
  window.location.reload();
}
