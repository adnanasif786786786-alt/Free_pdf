/** Pure helpers behind the PageGrid component. Pages here are 0-based indexes. */
import { parsePageRanges } from "./page-ranges";

export interface OrderedPage {
  page: number; // 1-based original page number (sent to the API)
  rotate: 0 | 90 | 180 | 270;
}

/** [0,1,2,4,7,8] → "1-3,5,8-9" (sorted, unique). */
export function indicesToRange(indices: Iterable<number>): string {
  const sorted = [...new Set(indices)].sort((a, b) => a - b);
  const parts: string[] = [];
  let start: number | null = null;
  let prev: number | null = null;
  for (const index of [...sorted, Number.NaN]) {
    if (start !== null && prev !== null && index === prev + 1) {
      prev = index;
      continue;
    }
    if (start !== null && prev !== null) {
      parts.push(start === prev ? `${start + 1}` : `${start + 1}-${prev + 1}`);
    }
    start = Number.isNaN(index) ? null : index;
    prev = start;
  }
  return parts.join(",");
}

export function initialOrder(pageCount: number): OrderedPage[] {
  return Array.from({ length: pageCount }, (_, i) => ({ page: i + 1, rotate: 0 }));
}

export function rotateAt(order: OrderedPage[], index: number, by = 90): OrderedPage[] {
  return order.map((item, i) =>
    i === index ? { ...item, rotate: (((item.rotate + by) % 360) + 360) % 360 as OrderedPage["rotate"] } : item,
  );
}

export function removeAt(order: OrderedPage[], index: number): OrderedPage[] {
  return order.filter((_, i) => i !== index);
}

export function toggle(selected: ReadonlySet<number>, index: number): Set<number> {
  const next = new Set(selected);
  if (next.has(index)) next.delete(index);
  else next.add(index);
  return next;
}

/**
 * Pages a text range selects, for highlighting. "all" selects every page; an
 * empty or invalid range selects none (the text box shows the problem).
 */
export function selectionFromRange(range: string, pageCount: number): Set<number> {
  const text = range.trim();
  if (text === "") return new Set();
  try {
    return new Set(parsePageRanges(text, pageCount));
  } catch {
    return new Set();
  }
}
