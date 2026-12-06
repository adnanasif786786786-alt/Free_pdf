import AxeBuilder from "@axe-core/playwright";
import { devices, expect, test } from "@playwright/test";

import { makePdf } from "./helpers";

/** Phase 10 audit: no horizontal scroll and no serious/critical axe violations. */
const VIEWPORTS = {
  "360-galaxy-s8": devices["Galaxy S8"],
  "390-iphone-13": devices["iPhone 13"],
  "768-ipad-mini": devices["iPad Mini"],
  "1024": { viewport: { width: 1024, height: 768 } },
  "1440": { viewport: { width: 1440, height: 900 } },
};
const PAGES = ["/", "/tools/rotate-pdf", "/tools/organize-pages", "/tools/edit-pdf", "/offline"];

for (const [name, device] of Object.entries(VIEWPORTS)) {
  test.describe(name, () => {
    test.use({ ...device });
    for (const path of PAGES) {
      test(`${path} fits and passes axe`, async ({ page }) => {
        await page.goto(path);
        if (path.startsWith("/tools/")) {
          await page.locator('input[type="file"]').first().setInputFiles({
            name: "doc.pdf", mimeType: "application/pdf", buffer: await makePdf(3),
          });
        }
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        expect(overflow).toBeLessThanOrEqual(0);
        const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
        const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
        expect(serious.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([]);
        await page.screenshot({ path: `../docs/screenshots/axe-${name}${path.replace(/\//g, "_")}.png` });
      });
    }
  });
}
