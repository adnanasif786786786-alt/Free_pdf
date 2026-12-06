/**
 * Browser-side page tools with pdf-lib. Same options and results as the
 * server processors (backend/app/processors/organize.py, rotate.py), so the
 * engine choice never changes the outcome.
 */
import { degrees, PDFDocument, type PDFPage } from "pdf-lib";

import { parsePageRanges, PageRangeError } from "../page-ranges";

export interface OutputFile {
  name: string; // e.g. "rotated.pdf" (the runner prefixes the input name)
  bytes: Uint8Array;
  mime: string;
}

/** A problem with the user's input: shown as-is, no server fallback. */
export class ClientToolError extends Error {}

const A4: [number, number] = [595.276, 841.89];
const LETTER: [number, number] = [612, 792];

async function load(bytes: ArrayBuffer | Uint8Array): Promise<PDFDocument> {
  // Throws on encrypted or broken files; the caller then falls back to the server.
  return PDFDocument.load(bytes, { updateMetadata: false });
}

async function save(doc: PDFDocument, name: string): Promise<OutputFile> {
  return { name, bytes: await doc.save({ useObjectStreams: true }), mime: "application/pdf" };
}

function setRotation(page: PDFPage, extra: number) {
  page.setRotation(degrees((((page.getRotation().angle + extra) % 360) + 360) % 360));
}

function ranges(spec: string, count: number): number[] {
  try {
    return parsePageRanges(spec, count);
  } catch (error) {
    if (error instanceof PageRangeError) throw new ClientToolError(error.message);
    throw error;
  }
}

async function copy(src: PDFDocument, indexes: number[]): Promise<PDFDocument> {
  const out = await PDFDocument.create();
  for (const page of await out.copyPages(src, indexes)) out.addPage(page);
  return out;
}

type Opts = Record<string, unknown>;
type Op = (inputs: Uint8Array[], options: Opts) => Promise<OutputFile[]>;

export const PDF_OPS: Record<string, Op> = {
  async "rotate-pdf"([input], o) {
    const doc = await load(input!);
    const targets = new Set(ranges(String(o.pages ?? "all"), doc.getPageCount()));
    doc.getPages().forEach((page, i) => targets.has(i) && setRotation(page, Number(o.angle ?? 90)));
    return [await save(doc, "rotated.pdf")];
  },

  async "merge-pdf"(inputs) {
    if (inputs.length < 2) throw new ClientToolError("Add at least two PDFs to merge.");
    const out = await PDFDocument.create();
    for (const input of inputs) {
      const doc = await load(input);
      for (const page of await out.copyPages(doc, doc.getPageIndices())) out.addPage(page);
    }
    return [await save(out, "merged.pdf")];
  },

  async "split-pdf"([input], o) {
    const doc = await load(input!);
    const count = doc.getPageCount();
    let groups: number[][];
    if (o.mode === "each") groups = doc.getPageIndices().map((i) => [i]);
    else if (o.mode === "every") {
      const n = Number(o.every ?? 2);
      groups = [];
      for (let i = 0; i < count; i += n) groups.push(doc.getPageIndices().slice(i, i + n));
    } else {
      const parts = String(o.ranges ?? "1").replace(/ /g, "").split(",").filter(Boolean);
      if (!parts.length) throw new ClientToolError('Enter at least one range, like "1-3, 4-6".');
      groups = parts.map((part) => ranges(part, count));
    }
    if (groups.length > 500) throw new ClientToolError("That would make more than 500 files. Use bigger parts.");
    const width = String(count).length;
    const pad = (n: number) => String(n).padStart(width, "0");
    return Promise.all(groups.map(async (g) => {
      const [first, last] = [g[0]! + 1, g[g.length - 1]! + 1];
      return save(await copy(doc, g), first === last ? `page-${pad(first)}.pdf` : `pages-${pad(first)}-${pad(last)}.pdf`);
    }));
  },

  async "extract-pages"([input], o) {
    const doc = await load(input!);
    return [await save(await copy(doc, ranges(String(o.pages ?? "1"), doc.getPageCount())), "extracted.pdf")];
  },

  async "remove-pages"([input], o) {
    const doc = await load(input!);
    const remove = new Set(ranges(String(o.pages ?? "1"), doc.getPageCount()));
    const keep = doc.getPageIndices().filter((i) => !remove.has(i));
    if (!keep.length) throw new ClientToolError("You can't remove every page. Keep at least one.");
    return [await save(await copy(doc, keep), "pages-removed.pdf")];
  },

  async "organize-pages"([input], o) {
    const doc = await load(input!);
    const items = (o.pages as { page: number; rotate: number }[] | undefined) ?? [];
    if (!items.length) throw new ClientToolError("Keep at least one page.");
    const count = doc.getPageCount();
    const missing = items.find((it) => it.page > count || it.page < 1);
    if (missing) throw new ClientToolError(`This document has ${count} pages, so page ${missing.page} doesn't exist.`);
    const out = await PDFDocument.create();
    const pages = await out.copyPages(doc, items.map((it) => it.page - 1));
    pages.forEach((page, i) => {
      out.addPage(page);
      if (items[i]!.rotate) setRotation(page, items[i]!.rotate);
    });
    return [await save(out, "organized.pdf")];
  },

  async "add-blank-pages"([input], o) {
    const doc = await load(input!);
    const count = doc.getPageCount();
    const spec = String(o.after ?? "1").replace(/ /g, "");
    const atStart = spec === "0" || spec.startsWith("0,");
    const rest = spec.startsWith("0,") ? spec.slice(2) : spec === "0" ? "" : spec;
    const after = new Set(rest ? ranges(rest, count) : []);
    if (!atStart && !after.size) throw new ClientToolError("Choose where to add blank pages.");
    const n = Number(o.count ?? 1);
    const out = await PDFDocument.create();
    const source = await out.copyPages(doc, doc.getPageIndices());
    const addBlanks = (ref: PDFPage) => {
      for (let k = 0; k < n; k++) {
        const size = o.size === "a4" ? A4 : o.size === "letter" ? LETTER : ([ref.getWidth(), ref.getHeight()] as [number, number]);
        const blank = out.addPage(size);
        if (o.size !== "a4" && o.size !== "letter" && ref.getRotation().angle) setRotation(blank, ref.getRotation().angle);
      }
    };
    if (atStart) addBlanks(source[0]!);
    source.forEach((page, i) => {
      out.addPage(page);
      if (after.has(i)) addBlanks(page);
    });
    return [await save(out, "with-blank-pages.pdf")];
  },

  async "duplicate-pages"([input], o) {
    const doc = await load(input!);
    const count = doc.getPageCount();
    const chosen = ranges(String(o.pages ?? "1"), count);
    const copies = Number(o.copies ?? 1);
    let order: number[];
    if ((o.placement ?? "after") === "after") {
      const set = new Set(chosen);
      order = doc.getPageIndices().flatMap((i) => (set.has(i) ? Array(copies + 1).fill(i) : [i]));
    } else {
      order = [...doc.getPageIndices(), ...Array.from({ length: copies }, () => chosen).flat()];
    }
    return [await save(await copy(doc, order), "duplicated.pdf")];
  },
};
