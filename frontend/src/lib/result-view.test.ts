import { describe, expect, it } from "vitest";

import type { JobStatus } from "./api/types";
import { sizeChange, totals, viewFromJob, viewFromLocal } from "./result-view";

const abs = (p: string | null | undefined) => (p ? `http://api${p}` : null);

function job(over: Partial<JobStatus>): JobStatus {
  return {
    job_id: "j", tool: "rotate-pdf", status: "done", progress: 100, message: "Done", error: null,
    outputs: [], summary: null, download_url: "/api/v1/jobs/j/download", ...over,
  };
}

describe("sizeChange", () => {
  it("reports smaller and larger", () => {
    expect(sizeChange(1000, 620)).toEqual({ percent: 38, smaller: true });
    expect(sizeChange(1000, 1100)).toEqual({ percent: 10, smaller: false });
  });
  it("skips unknown sizes and different file types", () => {
    expect(sizeChange(null, 5)).toBeNull();
    expect(sizeChange(0, 5)).toBeNull();
    expect(sizeChange(1000, 500, "a.pdf", "a.jpg")).toBeNull();
    expect(sizeChange(1000, 500, "a.pdf", "a-small.PDF")).toEqual({ percent: 50, smaller: true });
  });
});

describe("viewFromJob", () => {
  it("single file: input size for before/after", () => {
    const v = viewFromJob(job({
      inputs: [{ name: "a.pdf", size: 1000 }],
      outputs: [{ name: "a-compressed.pdf", size: 400, mime: "application/pdf", url: "/api/v1/jobs/j/files/0" }],
    }), abs);
    expect(v.count).toBe(1);
    expect(v.perFile).toBe(false);
    expect(v.items[0]).toMatchObject({ inputSize: 1000, url: "http://api/api/v1/jobs/j/files/0" });
    expect(totals(v)).toEqual({ before: 1000, after: 400 });
  });

  it("batch: per-file sizes and failures", () => {
    const v = viewFromJob(job({
      inputs: [{ name: "a.pdf", size: 1000 }, { name: "b.pdf", size: 50 }, { name: "c.pdf", size: 2000 }],
      outputs: [
        { name: "a-c.pdf", size: 500, mime: "application/pdf", source: "a.pdf", url: "/f/0" },
        { name: "c-c.pdf", size: 1000, mime: "application/pdf", source: "c.pdf", url: "/f/1" },
      ],
      file_results: [
        { input: "a.pdf", ok: true, error: null, outputs: [0], summary: null },
        { input: "b.pdf", ok: false, error: { code: "x", message: "Broken file." }, outputs: [], summary: null },
        { input: "c.pdf", ok: true, error: null, outputs: [1], summary: null },
      ],
    }), abs);
    expect(v.perFile).toBe(true);
    expect(v.items.map((i) => i.inputSize)).toEqual([1000, 2000]);
    expect(v.failed).toEqual([{ input: "b.pdf", message: "Broken file.", code: "x" }]);
    expect(totals(v)).toEqual({ before: 3000, after: 1500 });
  });

  it("many outputs from one input: no before size", () => {
    const v = viewFromJob(job({
      inputs: [{ name: "a.pdf", size: 1000 }],
      outputs: [
        { name: "a-1.jpg", size: 10, mime: "image/jpeg" },
        { name: "a-2.jpg", size: 10, mime: "image/jpeg" },
      ],
    }), abs);
    expect(totals(v).before).toBeNull();
    expect(v.count).toBe(2);
  });

  it("works with an older server that sends no inputs or urls", () => {
    const v = viewFromJob(job({ outputs: [{ name: "a.pdf", size: 3, mime: "application/pdf" }] }), abs);
    expect(v.items[0]!.url).toBe("http://api/api/v1/jobs/j/download");
    expect(v.items[0]!.inputSize).toBeNull();
  });
});

describe("viewFromLocal", () => {
  it("single on-device result", () => {
    const v = viewFromLocal({ name: "a-r.pdf", url: "blob:1", size: 5, count: 1, mime: "application/pdf", inputs: [{ name: "a.pdf", size: 9 }] });
    expect(v.local).toBe(true);
    expect(v.items[0]).toMatchObject({ inputSize: 9, url: "blob:1" });
  });
  it("batch on-device result", () => {
    const v = viewFromLocal({
      name: "x.zip", url: "blob:z", size: 9, count: 2, mime: "application/zip",
      items: [
        { name: "a-r.pdf", url: "blob:a", size: 4, mime: "application/pdf", source: "a.pdf", inputSize: 5 },
        { name: "b-r.pdf", url: "blob:b", size: 4, mime: "application/pdf", source: "b.pdf", inputSize: 5 },
      ],
      errors: [{ input: "c.pdf", message: "Locked." }],
    });
    expect(v.perFile).toBe(true);
    expect(v.count).toBe(2);
    expect(v.failed).toHaveLength(1);
    expect(v.allUrl).toBe("blob:z");
  });
});
