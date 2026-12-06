import { readFile } from "node:fs/promises";

import { expect, test } from "@playwright/test";

import { chooseSetting, makePdf, pageRotations } from "./helpers";

test("upload a PDF, rotate it, download it with rotated pages", async ({ page }) => {
  await page.goto("/tools/rotate-pdf");
  await expect(page.getByRole("heading", { level: 1, name: "Rotate PDF" })).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles({
    name: "sample.pdf",
    mimeType: "application/pdf",
    buffer: await makePdf(3),
  });
  await expect(page.getByRole("list", { name: "Chosen files" })).toContainText("sample.pdf");

  await chooseSetting(page, "180°");
  await page.getByRole("button", { name: "Rotate PDF", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Your file is ready" })).toBeVisible();

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("sample-rotated.pdf");
  const bytes = await readFile((await download.path())!);
  expect(await pageRotations(bytes)).toEqual([180, 180, 180]);
});

test("a fake PDF is rejected with a clear message", async ({ page }) => {
  await page.goto("/tools/rotate-pdf");
  await page.locator('input[type="file"]').setInputFiles({
    name: "fake.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("MZ this is not a pdf"),
  });
  await page.getByRole("button", { name: "Rotate PDF", exact: true }).click();
  // The page preview also reports that it can't read the file; check the server's message.
  await expect(page.getByRole("alert").filter({ hasText: "isn't a file Rotate PDF can use" })).toBeVisible();
});

test("no horizontal scroll on the tool page", async ({ page }) => {
  await page.goto("/tools/rotate-pdf");
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});
