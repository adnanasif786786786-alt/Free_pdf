/** Supported interface languages. English is the default. */
export type Locale = "en" | "ur";
export const LOCALES: readonly Locale[] = ["en", "ur"];
export const DEFAULT_LOCALE: Locale = "en";
export const LOCALE_COOKIE = "fp_locale";

export function isLocale(value: unknown): value is Locale {
  return value === "en" || value === "ur";
}

export function dirFor(locale: Locale): "ltr" | "rtl" {
  return locale === "ur" ? "rtl" : "ltr";
}

/** BCP-47 tag for dates and numbers. Urdu keeps Western digits, as most Pakistani apps do. */
export function intlTag(locale: Locale): string {
  return locale === "ur" ? "ur-PK-u-nu-latn" : "en";
}

/** Pick a locale from the cookie value; nothing else (no guessing from the browser). */
export function localeFromCookie(value: string | undefined | null): Locale {
  return isLocale(value) ? value : DEFAULT_LOCALE;
}
