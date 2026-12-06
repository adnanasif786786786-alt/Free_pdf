import { describe, expect, it } from "vitest";

import type { Limits, Tool } from "./api/types";
import { acceptAttribute, checkNewFiles, formatBytes, isAcceptedFile, moveItem } from "./files";

const tool: Tool = {
  slug: "merge-pdf",
  name: "Merge PDF",
  category: "organize",
  description: "",
  keywords: [],
  accepted_mime_types: ["application/pdf"],
  max_files: 2,
  min_files: 1,
  note: null,
  engine: "server",
  status: "live",
  popular: false,
  options_schema: {},
};
const limits: Limits = { max_file_size_mb: 1, max_job_size_mb: 1.5, retention_minutes: 60 };
const f = (name: string, size = 100, type = "application/pdf") => ({ name, size, type });

describe("files", () => {
  it("builds the accept attribute from MIME types", () => {
    expect(acceptAttribute(tool)).toBe("application/pdf,.pdf");
  });

  it("accepts by MIME or extension", () => {
    expect(isAcceptedFile(tool, f("a.PDF", 1, ""))).toBe(true);
    expect(isAcceptedFile(tool, f("a.png", 1, "image/png"))).toBe(false);
  });

  it("enforces type, size, count and total", () => {
    const MB = 1024 * 1024;
    const { accepted, problems } = checkNewFiles(tool, limits, [], [
      f("a.pdf", MB),
      f("b.png", 10, "image/png"),
      f("big.pdf", 2 * MB),
      f("empty.pdf", 0),
      f("c.pdf", 0.8 * MB),
      f("d.pdf", 10),
    ]);
    expect(accepted.map((x) => x.name)).toEqual(["a.pdf", "d.pdf"]);
    expect(problems.map((p) => p.name)).toEqual(["b.png", "big.pdf", "empty.pdf", "c.pdf"]);
    expect(problems[3]?.message).toContain("1.5 MB");
  });

  it("respects files already chosen", () => {
    const { accepted, problems } = checkNewFiles(tool, limits, [f("x.pdf"), f("y.pdf")], [f("z.pdf")]);
    expect(accepted).toEqual([]);
    expect(problems[0]?.message).toContain("up to 2 files");
  });

  it("formats sizes", () => {
    expect(formatBytes(500)).toBe("500 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(15 * 1024 * 1024)).toBe("15 MB");
  });

  it("moves items", () => {
    expect(moveItem(["a", "b", "c"], 0, 2)).toEqual(["b", "c", "a"]);
    expect(moveItem(["a", "b"], 0, -1)).toEqual(["a", "b"]);
  });
});
