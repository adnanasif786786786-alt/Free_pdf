import { describe, expect, it } from "vitest";

import { clearRecentTools, loadRecentTools, MAX_RECENT_TOOLS, recordToolUse } from "./recent-tools";
import {
  addHistory,
  clearHistory,
  HISTORY_KEY,
  historyEnabled,
  isExpired,
  loadHistory,
  MAX_HISTORY,
  minutesLeft,
  removeHistory,
  setHistoryEnabled,
  type HistoryEntry,
  type KeyValueStore,
} from "./store";

function memory(): KeyValueStore & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => void data.set(k, v),
    removeItem: (k) => void data.delete(k),
  };
}

function entry(n: number, over: Partial<HistoryEntry> = {}): HistoryEntry {
  return {
    id: `id${n}`, tool: "rotate-pdf", toolName: "Rotate PDF", jobId: n.toString(16).padStart(32, "0"),
    inputs: [{ name: `f${n}.pdf`, size: 100 }], outputs: [{ name: `f${n}-rotated.pdf`, size: 90 }],
    createdAt: 1_000 + n, expiresAt: 10_000 + n, ...over,
  };
}

describe("history store", () => {
  it("adds newest first, replaces same id, caps the list", () => {
    const s = memory();
    for (let i = 1; i <= MAX_HISTORY + 5; i++) addHistory(entry(i), s);
    const list = loadHistory(s);
    expect(list).toHaveLength(MAX_HISTORY);
    expect(list[0]!.id).toBe(`id${MAX_HISTORY + 5}`);
    addHistory(entry(MAX_HISTORY + 1, { toolName: "Again" }), s);
    expect(loadHistory(s)[0]!.toolName).toBe("Again");
    expect(loadHistory(s).filter((e) => e.id === `id${MAX_HISTORY + 1}`)).toHaveLength(1);
  });

  it("removes and clears", () => {
    const s = memory();
    addHistory(entry(1), s);
    addHistory(entry(2), s);
    removeHistory("id1", s);
    expect(loadHistory(s).map((e) => e.id)).toEqual(["id2"]);
    clearHistory(s);
    expect(loadHistory(s)).toEqual([]);
    expect(s.data.has(HISTORY_KEY)).toBe(false);
  });

  it("ignores broken or tampered data", () => {
    const s = memory();
    s.setItem(HISTORY_KEY, "{not json");
    expect(loadHistory(s)).toEqual([]);
    s.setItem(HISTORY_KEY, JSON.stringify([entry(1), { id: 5 }, entry(2, { jobId: "../../etc" })]));
    expect(loadHistory(s).map((e) => e.id)).toEqual(["id1"]);
  });

  it("turning history off clears it and stops saving", () => {
    const s = memory();
    addHistory(entry(1), s);
    setHistoryEnabled(false, s);
    expect(historyEnabled(s)).toBe(false);
    expect(loadHistory(s)).toEqual([]);
    addHistory(entry(2), s);
    expect(loadHistory(s)).toEqual([]);
    setHistoryEnabled(true, s);
    addHistory(entry(3), s);
    expect(loadHistory(s).map((e) => e.id)).toEqual(["id3"]);
  });

  it("works without storage", () => {
    expect(loadHistory(null)).toEqual([]);
    expect(historyEnabled(null)).toBe(false);
    addHistory(entry(1), null); // no throw
  });

  it("knows when server files expire", () => {
    const e = entry(1, { expiresAt: 120_000 });
    expect(isExpired(e, 60_000)).toBe(false);
    expect(minutesLeft(e, 60_000)).toBe(1);
    expect(isExpired(e, 120_000)).toBe(true);
    expect(minutesLeft(e, 200_000)).toBe(0);
    const local = entry(2, { jobId: null, expiresAt: null });
    expect(isExpired(local, 1e12)).toBe(false);
    expect(minutesLeft(local)).toBeNull();
  });
});

describe("recent tools", () => {
  it("keeps the latest unique tools", () => {
    const s = memory();
    for (const slug of ["a", "b", "a", "c", "d", "e", "f", "g"]) recordToolUse(slug, s);
    const list = loadRecentTools(s);
    expect(list).toHaveLength(MAX_RECENT_TOOLS);
    expect(list.slice(0, 3)).toEqual(["g", "f", "e"]);
    expect(new Set(list).size).toBe(list.length);
    clearRecentTools(s);
    expect(loadRecentTools(s)).toEqual([]);
  });

  it("respects history being off and rejects junk", () => {
    const s = memory();
    setHistoryEnabled(false, s);
    recordToolUse("merge-pdf", s);
    expect(loadRecentTools(s)).toEqual([]);
    s.setItem("freepdf.recentTools.v1", JSON.stringify(["ok-tool", "<script>", 5]));
    expect(loadRecentTools(s)).toEqual(["ok-tool"]);
  });
});
