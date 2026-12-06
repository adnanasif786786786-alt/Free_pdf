import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { PageRangeError, parsePageRanges } from "./page-ranges";

interface Cases {
  valid: { spec: string; count: number; pages: number[] }[];
  invalid: { spec: string; count: number }[];
}

const cases: Cases = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../shared/page-range-cases.json", import.meta.url)), "utf8"),
);

describe("parsePageRanges (shared cases with backend)", () => {
  for (const c of cases.valid) {
    it(`parses ${JSON.stringify(c.spec)}`, () => {
      expect(parsePageRanges(c.spec, c.count)).toEqual(c.pages);
    });
  }
  for (const c of cases.invalid) {
    it(`rejects ${JSON.stringify(c.spec)}`, () => {
      expect(() => parsePageRanges(c.spec, c.count)).toThrow();
      try {
        parsePageRanges(c.spec, c.count);
      } catch (error) {
        expect(error).toBeInstanceOf(PageRangeError);
      }
    });
  }
});
