/** The changes.json that Compare PDF (word method) returns, and helpers for the viewer. */
export type ChangeType = "added" | "removed" | "changed";
/** [page (1-based), x0, top, x1, bottom] as fractions of the page. */
export type ChangeBox = [number, number, number, number, number];

export interface ChangeSide { text: string; page: number | null; boxes: ChangeBox[] }
export interface CompareChange { id: number; type: ChangeType; old: ChangeSide; new: ChangeSide }
export interface CompareData {
  version: number;
  method: string;
  counts: Record<ChangeType, number>;
  pages: { old: [number, number][]; new: [number, number][] };
  changes: CompareChange[];
  truncated: boolean;
}

export function isCompareData(value: unknown): value is CompareData {
  if (!value || typeof value !== "object") return false;
  const v = value as Partial<CompareData>;
  return v.version === 1 && Array.isArray(v.changes) && !!v.pages && Array.isArray(v.pages.old) && Array.isArray(v.pages.new);
}

/** Highlights to draw on one page of one side, with the change they belong to. */
export function boxesOnPage(data: CompareData, side: "old" | "new", page: number): { id: number; type: ChangeType; box: ChangeBox }[] {
  const result: { id: number; type: ChangeType; box: ChangeBox }[] = [];
  for (const change of data.changes) {
    for (const box of change[side].boxes) if (box[0] === page) result.push({ id: change.id, type: change.type, box });
  }
  return result;
}

/**
 * Pages to show for a change. A side the change doesn't touch (e.g. the old side of
 * an addition) follows the other side's page, or stays where it was.
 */
export function pagesFor(change: CompareChange | undefined, current: { old: number; new: number }, counts: { old: number; new: number }) {
  if (!change) return current;
  const clamp = (p: number, n: number) => Math.min(Math.max(p, 1), Math.max(n, 1));
  const oldPage = change.old.page ?? change.new.page ?? current.old;
  const newPage = change.new.page ?? change.old.page ?? current.new;
  return { old: clamp(oldPage, counts.old), new: clamp(newPage, counts.new) };
}
