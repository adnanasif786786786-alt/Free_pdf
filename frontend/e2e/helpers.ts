import type { Page } from "@playwright/test";
import { PDFDocument, StandardFonts } from "pdf-lib";

/**
 * Change a setting by clicking its visible label. On phones the simple settings live in a
 * bottom sheet ("Settings" button); open it first and close it afterwards.
 */
export async function chooseSetting(page: Page, text: string): Promise<void> {
  const sheetButton = page.getByRole("button", { name: /^Settings/ });
  const inSheet = (await sheetButton.count()) > 0 && (await sheetButton.first().isVisible());
  if (inSheet) await sheetButton.first().click();
  await page.getByText(text, { exact: true }).click();
  if (inSheet) await page.getByRole("button", { name: "Done" }).click();
}

/** A small multi-page PDF built in memory (no fixture files committed). */
export async function makePdf(pages = 3): Promise<Buffer> {
  const doc = await PDFDocument.create();
  const font = await doc.embedFont(StandardFonts.Helvetica);
  for (let i = 1; i <= pages; i++) {
    const page = doc.addPage([595, 842]);
    page.drawText(`Page ${i}`, { x: 72, y: 760, size: 24, font });
  }
  return Buffer.from(await doc.save());
}

export async function pageRotations(pdf: Buffer): Promise<number[]> {
  const doc = await PDFDocument.load(pdf);
  return doc.getPages().map((page) => page.getRotation().angle);
}
