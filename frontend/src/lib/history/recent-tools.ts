/** Recently used tools, kept on this device only. */
import type { KeyValueStore } from "./store";
import { historyEnabled } from "./store";

export const RECENT_TOOLS_KEY = "freepdf.recentTools.v1";
export const MAX_RECENT_TOOLS = 6;

function safeStore(): KeyValueStore | null {
  try {
    return typeof window !== "undefined" ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function loadRecentTools(store: KeyValueStore | null = safeStore()): string[] {
  if (!store) return [];
  try {
    const parsed: unknown = JSON.parse(store.getItem(RECENT_TOOLS_KEY) ?? "[]");
    return Array.isArray(parsed)
      ? parsed.filter((s): s is string => typeof s === "string" && /^[a-z0-9-]{1,40}$/.test(s)).slice(0, MAX_RECENT_TOOLS)
      : [];
  } catch {
    return [];
  }
}

export function recordToolUse(slug: string, store: KeyValueStore | null = safeStore()): void {
  if (!store || !historyEnabled(store)) return;
  const next = [slug, ...loadRecentTools(store).filter((s) => s !== slug)].slice(0, MAX_RECENT_TOOLS);
  try {
    store.setItem(RECENT_TOOLS_KEY, JSON.stringify(next));
  } catch {
    // ignore
  }
}

export function clearRecentTools(store: KeyValueStore | null = safeStore()): void {
  try {
    store?.removeItem(RECENT_TOOLS_KEY);
  } catch {
    // ignore
  }
}
