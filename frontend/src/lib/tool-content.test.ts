import { describe, expect, it } from "vitest";

import type { Tool } from "./api/types";
import { acceptedLabel, howToSteps, toolFaq } from "./tool-content";

function tool(overrides: Partial<Tool>): Tool {
  return {
    slug: "x",
    name: "X",
    category: "organize",
    description: "",
    keywords: [],
    accepted_mime_types: ["application/pdf"],
    max_files: 1,
    min_files: 1,
    note: null,
    engine: "server",
    status: "coming-soon",
    popular: false,
    options_schema: {},
    ...overrides,
  };
}

describe("tool content", () => {
  it("labels accepted types", () => {
    expect(acceptedLabel(tool({}))).toBe("PDF");
    expect(
      acceptedLabel(tool({ accepted_mime_types: ["image/jpeg", "image/png", "image/webp"] })),
    ).toBe("JPG, PNG or WebP");
  });

  it("mentions file count in steps", () => {
    expect(howToSteps(tool({ max_files: 50 }))[0]?.text).toContain("up to 50 files");
    expect(howToSteps(tool({}))[0]?.text).toContain("one file");
  });

  it("describes processing location by engine", () => {
    expect(toolFaq(tool({ engine: "server" }))[2]?.answer).toContain("on our server");
    expect(toolFaq(tool({ engine: "hybrid" }))[2]?.answer).toContain("in your browser");
  });
});
