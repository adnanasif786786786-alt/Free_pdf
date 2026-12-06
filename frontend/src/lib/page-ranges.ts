/**
 * Page-range parser. Must behave exactly like backend/app/services/page_ranges.py;
 * both are tested against shared/page-range-cases.json.
 * "1-3,5,8-" → 0-based indexes in written order, duplicates removed.
 */
export class PageRangeError extends Error {}

const PART = /^(\d*)(-?)(\d*)$/;

export function parsePageRanges(spec: string, pageCount: number): number[] {
  const text = spec.replace(/ /g, "").toLowerCase();
  if (text === "" || text === "all") return Array.from({ length: pageCount }, (_, i) => i);

  const result: number[] = [];
  const seen = new Set<number>();
  for (const part of text.split(",")) {
    const match = PART.exec(part);
    if (!part || !match || (!match[1] && !match[3])) {
      throw new PageRangeError(`"${part}" isn't a valid page range. Use numbers like 1-3, 5, 8-.`);
    }
    const [, firstS = "", dash = "", lastS = ""] = match;
    const first = firstS ? Number(firstS) : 1;
    const last = dash ? (lastS ? Number(lastS) : pageCount) : first;
    if (first < 1 || last < 1) throw new PageRangeError("Page numbers start at 1.");
    if (first > pageCount || last > pageCount) {
      throw new PageRangeError(
        `This document has ${pageCount} page${pageCount !== 1 ? "s" : ""}, so "${part}" is out of range.`,
      );
    }
    if (first > last) throw new PageRangeError(`"${part}" goes backwards. Write the smaller page first.`);
    for (let page = first - 1; page < last; page++) {
      if (!seen.has(page)) {
        seen.add(page);
        result.push(page);
      }
    }
  }
  return result;
}
