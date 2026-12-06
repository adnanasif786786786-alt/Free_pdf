/** Locale for server components: from the cookie the language switch sets. */
import { createI18n, type I18n } from "./index";
import { localeFromCookie, LOCALE_COOKIE, type Locale } from "./locale";

export async function getLocale(): Promise<Locale> {
  try {
    const { cookies } = await import("next/headers");
    const store = await cookies();
    return localeFromCookie(store.get(LOCALE_COOKIE)?.value);
  } catch {
    // Outside a request (build-time rendering, tests): default unless overridden.
    return localeFromCookie(process.env.FP_RENDER_LOCALE);
  }
}

export async function getI18n(): Promise<I18n> {
  return createI18n(await getLocale());
}
