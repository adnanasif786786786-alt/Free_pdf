import { readFile } from "node:fs/promises";

import { expect, test } from "@playwright/test";

import { makePdf } from "./helpers";

test("merge runs on the device with the API blocked", async ({ page }) => {
  let apiCalls = 0;
  await page.route("**/api/v1/jobs**", (route) => {
    apiCalls++;
    return route.abort();
  });
  await page.goto("/tools/merge-pdf");
  await page.locator('input[type="file"]').first().setInputFiles([
    { name: "a.pdf", mimeType: "application/pdf", buffer: await makePdf(2) },
    { name: "b.pdf", mimeType: "application/pdf", buffer: await makePdf(1) },
  ]);
  await page.getByRole("button", { name: "Merge PDF", exact: true }).click();
  await expect(page.getByText("Processed on your device")).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download" }).click();
  const bytes = await readFile((await (await download).path())!);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(apiCalls).toBe(0);
});

test("a browser failure falls back to the server", async ({ page }) => {
  await page.route("**/*worker*", (route) => route.abort()); // break the Web Worker
  await page.goto("/tools/merge-pdf");
  await page.locator('input[type="file"]').first().setInputFiles([
    { name: "a.pdf", mimeType: "application/pdf", buffer: await makePdf(2) },
    { name: "b.pdf", mimeType: "application/pdf", buffer: await makePdf(1) },
  ]);
  await page.getByRole("button", { name: "Merge PDF", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Your file is ready" })).toBeVisible();
  await expect(page.getByText("Processed on your device")).toHaveCount(0);
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download" }).click();
  const bytes = await readFile((await (await download).path())!);
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
});
