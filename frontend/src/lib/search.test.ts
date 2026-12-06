import { describe, expect, it } from "vitest";

import type { Tool } from "./api/types";
import { editDistance, normalize, searchTools } from "./search";

function tool(slug: string, name: string, keywords: string[], description = ""): Tool {
  return {
    slug,
    name,
    category: "organize",
    description,
    keywords,
    accepted_mime_types: ["application/pdf"],
    max_files: 1,
    min_files: 1,
    note: null,
    engine: "server",
    status: "coming-soon",
    popular: false,
    options_schema: {},
  };
}

const tools = [
  tool("merge-pdf", "Merge PDF", ["combine", "join"]),
  tool("split-pdf", "Split PDF", ["separate", "divide"]),
  tool("compress-pdf", "Compress PDF", ["reduce size", "shrink"]),
  tool("compress-image", "Compress image", ["smaller"]),
];

describe("searchTools", () => {
  it("returns everything for an empty query", () => {
    expect(searchTools(tools, "  ")).toEqual(tools);
  });

  it("matches names case-insensitively", () => {
    expect(searchTools(tools, "MERGE").map((t) => t.slug)).toEqual(["merge-pdf"]);
  });

  it("matches keywords", () => {
    expect(searchTools(tools, "combine").map((t) => t.slug)).toEqual(["merge-pdf"]);
    // exact keyword first, then the synonym match
    expect(searchTools(tools, "shrink").map((t) => t.slug)).toEqual(["compress-pdf", "compress-image"]);
  });

  it("requires every word to match", () => {
    expect(searchTools(tools, "compress image").map((t) => t.slug)).toEqual(["compress-image"]);
  });

  it("ranks name matches above keyword matches", () => {
    const list = [tool("a", "Alpha", ["split"]), tool("split-pdf", "Split PDF", [])];
    expect(searchTools(list, "split").map((t) => t.slug)).toEqual(["split-pdf", "a"]);
  });

  it("returns nothing when no tool matches", () => {
    expect(searchTools(tools, "zzz")).toEqual([]);
  });

  it("tolerates small typos", () => {
    expect(searchTools(tools, "compres").map((t) => t.slug)).toEqual(["compress-pdf", "compress-image"]);
    expect(searchTools(tools, "merg").map((t) => t.slug)).toEqual(["merge-pdf"]);
    expect(searchTools(tools, "mrege").map((t) => t.slug)).toEqual(["merge-pdf"]);
    expect(searchTools(tools, "compresss pdf").map((t) => t.slug)).toEqual(["compress-pdf"]);
  });

  it("does not stretch short words into typos", () => {
    expect(searchTools(tools, "pdx")).toEqual([]);
  });

  it("understands everyday synonyms", () => {
    expect(searchTools(tools, "smaller pdf").map((t) => t.slug)).toEqual(["compress-pdf"]);
  });

  it("ranks exact matches above typo matches", () => {
    const list = [tool("x", "Splot", []), tool("split-pdf", "Split PDF", [])];
    expect(searchTools(list, "split").map((t) => t.slug)).toEqual(["split-pdf", "x"]);
  });

  it("keeps non-Latin letters (Urdu)", () => {
    expect(normalize("پی ڈی ایف ضم کریں!")).toBe("پی ڈی ایف ضم کریں");
    const urdu = [tool("merge-pdf", "Merge PDF", ["ضم", "جوڑیں"])];
    expect(searchTools(urdu, "جوڑیں").map((t) => t.slug)).toEqual(["merge-pdf"]);
  });
});

describe("editDistance", () => {
  it("counts edits and stops early", () => {
    expect(editDistance("merge", "merge")).toBe(0);
    expect(editDistance("mrege", "merge")).toBe(1); // swapped letters
    expect(editDistance("compres", "compress")).toBe(1);
    expect(editDistance("a", "abcdef", 2)).toBe(3);
  });
});

describe("searchTools with registry translations", () => {
  it("finds tools by their Urdu name and keywords in any interface language", () => {
    const merge = { ...tool("merge-pdf", "Merge PDF", ["combine"]), i18n: { ur: { name: "PDF جوڑیں", description: "ایک فائل میں جوڑیں", keywords: ["ملانا"], note: null } } };
    const list = [tool("split-pdf", "Split PDF", []), merge];
    expect(searchTools(list, "جوڑیں").map((t) => t.slug)).toEqual(["merge-pdf"]);
    expect(searchTools(list, "ملانا").map((t) => t.slug)).toEqual(["merge-pdf"]);
    expect(searchTools(list, "merge").map((t) => t.slug)).toEqual(["merge-pdf"]);
  });
});

