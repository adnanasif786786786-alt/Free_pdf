/**
 * Recent files, kept only on this device (localStorage). No account, nothing
 * extra stored on the server: entries point at server jobs that expire on
 * their own, or record that a file was processed on the device.
 */

export interface HistoryFile {
  name: string;
  size: number;
}

export interface HistoryEntry {
  id: string;
  tool: string;
  toolName: string;
  /** Server job id; null when the file was processed on the device. */
  jobId: string | null;
  inputs: HistoryFile[];
  outputs: HistoryFile[];
  createdAt: number;
  /** When the server deletes the files (ms since epoch); null for on-device results. */
  expiresAt: number | null;
}

export interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export const HISTORY_KEY = "freepdf.history.v1";
export const HISTORY_OFF_KEY = "freepdf.history.off";
export const MAX_HISTORY = 30;
export const HISTORY_EVENT = "freepdf:history";

function safeStore(): KeyValueStore | null {
  try {
    return typeof window !== "undefined" ? window.localStorage : null;
  } catch {
    return null; // storage blocked (private mode, settings)
  }
}

function isEntry(value: unknown): value is HistoryEntry {
  if (!value || typeof value !== "object") return false;
  const e = value as Record<string, unknown>;
  return (
    typeof e.id === "string" &&
    typeof e.tool === "string" &&
    typeof e.toolName === "string" &&
    (e.jobId === null || (typeof e.jobId === "string" && /^[a-f0-9]{32}$/.test(e.jobId))) &&
    Array.isArray(e.inputs) &&
    Array.isArray(e.outputs) &&
    typeof e.createdAt === "number" &&
    (e.expiresAt === null || typeof e.expiresAt === "number")
  );
}

export function loadHistory(store: KeyValueStore | null = safeStore()): HistoryEntry[] {
  if (!store) return [];
  try {
    const parsed: unknown = JSON.parse(store.getItem(HISTORY_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter(isEntry).slice(0, MAX_HISTORY) : [];
  } catch {
    return [];
  }
}

function save(entries: HistoryEntry[], store: KeyValueStore | null): void {
  if (!store) return;
  try {
    if (entries.length === 0) store.removeItem(HISTORY_KEY);
    else store.setItem(HISTORY_KEY, JSON.stringify(entries.slice(0, MAX_HISTORY)));
  } catch {
    // quota or blocked storage: history is a convenience, never an error
  }
  if (typeof window !== "undefined") window.dispatchEvent(new Event(HISTORY_EVENT));
}

export function historyEnabled(store: KeyValueStore | null = safeStore()): boolean {
  if (!store) return false;
  try {
    return store.getItem(HISTORY_OFF_KEY) !== "1";
  } catch {
    return false;
  }
}

/** Turning history off also clears it. */
export function setHistoryEnabled(on: boolean, store: KeyValueStore | null = safeStore()): void {
  if (!store) return;
  try {
    if (on) store.removeItem(HISTORY_OFF_KEY);
    else store.setItem(HISTORY_OFF_KEY, "1");
  } catch {
    return;
  }
  if (!on) save([], store);
  else if (typeof window !== "undefined") window.dispatchEvent(new Event(HISTORY_EVENT));
}

export function addHistory(entry: HistoryEntry, store: KeyValueStore | null = safeStore()): void {
  if (!historyEnabled(store)) return;
  const rest = loadHistory(store).filter((e) => e.id !== entry.id);
  save([entry, ...rest], store);
}

export function removeHistory(id: string, store: KeyValueStore | null = safeStore()): void {
  save(loadHistory(store).filter((e) => e.id !== id), store);
}

export function clearHistory(store: KeyValueStore | null = safeStore()): void {
  save([], store);
}

export function isExpired(entry: HistoryEntry, now = Date.now()): boolean {
  return entry.expiresAt !== null && entry.expiresAt <= now;
}

/** "in 42 min" / "expired" — what a person needs to decide whether to download again. */
export function minutesLeft(entry: HistoryEntry, now = Date.now()): number | null {
  if (entry.expiresAt === null) return null;
  return Math.max(0, Math.ceil((entry.expiresAt - now) / 60_000));
}
