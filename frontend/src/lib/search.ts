import type { Tool } from "./api/types";

/** Lowercase, strip Latin accents, keep letters and digits of any script (Urdu included). */
export function normalize(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

/** Everyday words people type for a tool's job. */
const SYNONYMS: Record<string, string[]> = {
  shrink: ["compress", "reduce"],
  smaller: ["compress"],
  small: ["compress"],
  reduce: ["compress"],
  join: ["merge"],
  combine: ["merge"],
  doc: ["word"],
  docx: ["word"],
  xls: ["excel"],
  xlsx: ["excel"],
  ppt: ["powerpoint"],
  pptx: ["powerpoint"],
  picture: ["image", "jpg"],
  photo: ["image", "jpg"],
  scan: ["ocr"],
  password: ["protect", "unlock"],
  lock: ["protect"],
  turn: ["rotate"],
  sign: ["signature"],
  delete: ["remove"],
  cut: ["split", "crop"],
};

/** Both languages are always searchable, whatever the interface language. */
function haystack(tool: Tool): string {
  const ur = tool.i18n?.ur;
  return normalize(
    [tool.name, tool.slug, tool.description, ...tool.keywords, ur?.name ?? "", ur?.description ?? "", ...(ur?.keywords ?? [])].join(" "),
  );
}

/** Edit distance counting a swap of two neighbouring letters as one edit; stops once over `max`. */
export function editDistance(a: string, b: string, max = 2): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let before: number[] = [];
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    let best = i;
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let value = Math.min(prev[j]! + 1, row[j - 1]! + 1, prev[j - 1]! + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) value = Math.min(value, before[j - 2]! + 1);
      row[j] = value;
      best = Math.min(best, value);
    }
    if (best > max) return max + 1;
    before = prev;
    prev = row;
  }
  return prev[b.length]!;
}

type Match = "exact" | "synonym" | "typo";

function matchTerm(term: string, text: string, words: string[]): Match | null {
  if (text.includes(term)) return "exact";
  if (SYNONYMS[term]?.some((s) => text.includes(s))) return "synonym";
  // Typos: one edit for 4–6 letters, two for longer words. Short words must match.
  if (term.length >= 4) {
    const max = term.length >= 7 ? 2 : 1;
    const close = (w: string) =>
      editDistance(term, w, max) <= max ||
      // still typing a long word: compare with its beginning
      (term.length >= 5 && w.length > term.length && editDistance(term, w.slice(0, term.length), 1) <= 1);
    if (words.some(close)) return "typo";
  }
  return null;
}

/**
 * Filter tools by a free-text query. Every word must match the tool's name,
 * keywords or description — exactly, through a common synonym, or with a small
 * typo. Exact name matches rank first, then keyword matches, then registry order.
 */
export function searchTools(tools: Tool[], query: string): Tool[] {
  const terms = normalize(query).split(" ").filter(Boolean);
  if (terms.length === 0) return tools;

  const scored: { tool: Tool; score: number; index: number }[] = [];
  tools.forEach((tool, index) => {
    const text = haystack(tool);
    const words = [...new Set(text.split(" "))];
    const matches = terms.map((term) => matchTerm(term, text, words));
    if (matches.some((m) => m === null)) return;
    const name = normalize(`${tool.name} ${tool.i18n?.ur?.name ?? ""}`);
    const keywords = normalize([...tool.keywords, ...(tool.i18n?.ur?.keywords ?? [])].join(" "));
    let score = 0;
    terms.forEach((term, i) => {
      if (matches[i] !== "exact") score += matches[i] === "synonym" ? 1 : 0.5;
      else if (name.startsWith(term)) score += 3;
      else if (name.includes(term)) score += 2;
      else if (keywords.includes(term)) score += 1;
    });
    scored.push({ tool, score, index });
  });

  return scored
    .sort((a, b) => b.score - a.score || a.index - b.index)
    .map((entry) => entry.tool);
}
