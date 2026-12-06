import { describe, expect, it } from "vitest";
import { PDFDocument, StandardFonts } from "pdf-lib";

import type { Tool } from "../api/types";
import { browserLimitBytes, chooseEngine, hasImageMetadata } from "./engine";
import { targetSize } from "./image-ops";
import { ClientToolError, PDF_OPS } from "./pdf-ops";
import { outputName, uniqueNames } from "./run-local";
import { crc32, zip } from "./zip";

async function makePdf(n: number, prefix = "Page"): Promise<Uint8Array> {
  const doc = await PDFDocument.create();
  const font = await doc.embedFont(StandardFonts.Helvetica);
  for (let i = 1; i <= n; i++) doc.addPage([595, 842]).drawText(`${prefix} ${i}`, { x: 72, y: 760, size: 24, font });
  return doc.save();
}

/** Page "identity": the MediaBox width encodes which source page it was. */
async function makeSizedPdf(n: number): Promise<Uint8Array> {
  const doc = await PDFDocument.create();
  for (let i = 1; i <= n; i++) doc.addPage([100 + i, 200]);
  return doc.save();
}
async function pageIds(bytes: Uint8Array): Promise<number[]> {
  return (await PDFDocument.load(bytes)).getPages().map((p) => Math.round(p.getWidth()) - 100);
}
async function rotations(bytes: Uint8Array): Promise<number[]> {
  return (await PDFDocument.load(bytes)).getPages().map((p) => p.getRotation().angle);
}

describe("browser PDF ops (same rules as the server)", () => {
  it("rotate selected pages, normalized", async () => {
    const [out] = await PDF_OPS["rotate-pdf"]!([await makeSizedPdf(3)], { angle: 270, pages: "1,3" });
    expect(await rotations(out!.bytes)).toEqual([270, 0, 270]);
    const [again] = await PDF_OPS["rotate-pdf"]!([out!.bytes], { angle: 90, pages: "1" });
    expect(await rotations(again!.bytes)).toEqual([0, 0, 270]);
    expect(out!.name).toBe("rotated.pdf");
  });

  it("merge keeps file order", async () => {
    const [out] = await PDF_OPS["merge-pdf"]!([await makeSizedPdf(2), await makeSizedPdf(1)], {});
    expect(await pageIds(out!.bytes)).toEqual([1, 2, 1]);
    await expect(PDF_OPS["merge-pdf"]!([await makeSizedPdf(1)], {})).rejects.toBeInstanceOf(ClientToolError);
  });

  it("split by ranges / every / each with the server's names", async () => {
    const src = await makeSizedPdf(5);
    const byRange = await PDF_OPS["split-pdf"]!([src], { mode: "ranges", ranges: "1-2, 4, 3-5" });
    expect(byRange.map((f) => f.name)).toEqual(["pages-1-2.pdf", "page-4.pdf", "pages-3-5.pdf"]);
    expect(await pageIds(byRange[2]!.bytes)).toEqual([3, 4, 5]);
    expect((await PDF_OPS["split-pdf"]!([src], { mode: "every", every: 2 })).length).toBe(3);
    expect((await PDF_OPS["split-pdf"]!([src], { mode: "each" })).length).toBe(5);
  });

  it("extract, remove, organize, add blank, duplicate", async () => {
    const src = await makeSizedPdf(5);
    expect(await pageIds((await PDF_OPS["extract-pages"]!([src], { pages: "5, 1-2" }))[0]!.bytes)).toEqual([5, 1, 2]);
    expect(await pageIds((await PDF_OPS["remove-pages"]!([src], { pages: "2, 4-5" }))[0]!.bytes)).toEqual([1, 3]);
    const org = (await PDF_OPS["organize-pages"]!([src], { pages: [{ page: 3, rotate: 90 }, { page: 1, rotate: 0 }] }))[0]!;
    expect(await pageIds(org.bytes)).toEqual([3, 1]);
    expect(await rotations(org.bytes)).toEqual([90, 0]);
    const blank = (await PDF_OPS["add-blank-pages"]!([src], { after: "0, 2", count: 1, size: "match" }))[0]!;
    expect(await pageIds(blank.bytes)).toEqual([1, 1, 2, 2, 3, 4, 5]); // blanks copy the neighbour's size
    const dup = (await PDF_OPS["duplicate-pages"]!([src], { pages: "2", copies: 2, placement: "after" }))[0]!;
    expect(await pageIds(dup.bytes)).toEqual([1, 2, 2, 2, 3, 4, 5]);
  });

  it("reports user errors without falling back", async () => {
    const src = await makePdf(2);
    await expect(PDF_OPS["extract-pages"]!([src], { pages: "9" })).rejects.toBeInstanceOf(ClientToolError);
    await expect(PDF_OPS["remove-pages"]!([src], { pages: "all" })).rejects.toBeInstanceOf(ClientToolError);
  });
});

describe("zip", () => {
  it("computes CRC-32 and writes entries", () => {
    expect(crc32(new TextEncoder().encode("123456789"))).toBe(0xcbf43926);
    const out = zip([{ name: "a.txt", bytes: new TextEncoder().encode("hi") }]);
    expect(out[0]).toBe(0x50);
    expect(new DataView(out.buffer).getUint32(out.length - 22, true)).toBe(0x06054b50);
  });
});

describe("engine choice", () => {
  const tool = (slug: string, engine: Tool["engine"] = "hybrid") => ({ slug, engine }) as Tool;
  const pdf = (size: number) => ({ size, type: "application/pdf", name: "a.pdf" });
  const device = { memoryGb: 8, workers: true };

  it("uses the browser for small hybrid jobs", () => {
    expect(chooseEngine(tool("merge-pdf"), [pdf(1000)], device)).toBe("browser");
  });
  it("uses the server for server tools, big files, weak devices, no workers", () => {
    expect(chooseEngine(tool("ocr-pdf", "server"), [pdf(10)], device)).toBe("server");
    expect(chooseEngine(tool("merge-pdf"), [pdf(100 * 1024 * 1024)], device)).toBe("server");
    expect(chooseEngine(tool("merge-pdf"), [pdf(20 * 1024 * 1024)], { memoryGb: 2, workers: true })).toBe("server");
    expect(chooseEngine(tool("merge-pdf"), [pdf(10)], { workers: false })).toBe("server");
    expect(browserLimitBytes({ workers: true })).toBe(80 * 1024 * 1024);
  });
  it("keeps image metadata by sending such images to the server", () => {
    const jpg = [{ size: 10, type: "image/jpeg", name: "a.jpg" }];
    expect(chooseEngine(tool("resize-image"), jpg, device, { imagesHaveMetadata: true })).toBe("server");
    expect(chooseEngine(tool("resize-image"), jpg, device, { imagesHaveMetadata: true, options: { strip_metadata: true } })).toBe("browser");
    expect(chooseEngine(tool("compress-image"), [{ size: 10, type: "image/png", name: "a.png" }], device)).toBe("server");
    expect(hasImageMetadata(new TextEncoder().encode("xxExif\u0000\u0000yy"))).toBe(true);
    expect(hasImageMetadata(new TextEncoder().encode("plain"))).toBe(false);
  });
});

describe("parity helpers", () => {
  it("resize arithmetic matches the server's cases", () => {
    const base = { mode: "pixels" as const, width: 0, height: 0, percent: 50, keep_aspect: true, allow_upscale: false };
    expect(targetSize(800, 600, { ...base, width: 400 })).toEqual([400, 300]);
    expect(targetSize(800, 600, { ...base, height: 150 })).toEqual([200, 150]);
    expect(targetSize(800, 600, { ...base, width: 400, height: 400 })).toEqual([400, 300]);
    expect(targetSize(800, 600, { ...base, width: 400, height: 400, keep_aspect: false })).toEqual([400, 400]);
    expect(targetSize(800, 600, { ...base, width: 1600 })).toEqual([800, 600]);
    expect(targetSize(800, 600, { ...base, width: 1600, allow_upscale: true })).toEqual([1600, 1200]);
    expect(targetSize(800, 600, { ...base, mode: "percent", percent: 25 })).toEqual([200, 150]);
  });
  it("names outputs like the server", () => {
    expect(outputName("My Report.pdf", "rotated.pdf")).toBe("My Report-rotated.pdf");
    expect(uniqueNames(["a.pdf", "A.pdf", "a.pdf"])).toEqual(["a.pdf", "A (2).pdf", "a (3).pdf"]);
  });
});
