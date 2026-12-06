import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

/** WCAG 2.x contrast for the design tokens in globals.css, light and dark. */
const css = readFileSync(fileURLToPath(new URL("../app/globals.css", import.meta.url)), "utf8");

function tokens(block: string): Record<string, string> {
  return Object.fromEntries([...block.matchAll(/--fp-([\w-]+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1]!, m[2]!]));
}
const light = tokens(css.slice(css.indexOf(":root {"), css.indexOf("@media (prefers-color-scheme: dark)")));
const dark = { ...light, ...tokens(css.slice(css.indexOf(':root[data-theme="dark"]'))) };

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) =>
    c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}
function contrast(a: string, b: string): number {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x! + 0.05) / (y! + 0.05);
}

// [foreground, background, minimum]: 4.5 for text, 3 for large text / UI parts.
const PAIRS: [string, string, number][] = [
  ["text", "bg", 4.5], ["text", "surface", 4.5], ["text", "surface-muted", 4.5],
  ["text-muted", "bg", 4.5], ["text-muted", "surface", 4.5], ["text-muted", "surface-muted", 4.5],
  ["on-primary", "primary", 4.5], ["primary", "surface", 4.5], ["primary", "bg", 4.5],
  ["danger", "surface", 4.5], ["focus", "bg", 3], ["border", "surface", 1.2],
];

for (const [name, theme] of [["light", light], ["dark", dark]] as const) {
  describe(`${name} theme contrast`, () => {
    for (const [fg, bg, min] of PAIRS) {
      it(`${fg} on ${bg} ≥ ${min}`, () => {
        expect(theme[fg]).toBeDefined();
        expect(contrast(theme[fg]!, theme[bg]!)).toBeGreaterThanOrEqual(min);
      });
    }
  });
}
