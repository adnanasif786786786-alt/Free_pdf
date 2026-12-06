import { describe, expect, it } from "vitest";

import { recentHistory } from "./api/ai";
import { formatAnswer, inline } from "./answer-format";

describe("formatAnswer", () => {
  it("makes headings, paragraphs and lists without HTML", () => {
    const blocks = formatAnswer("## Overview\nThe contract **ends** in May (p. 2).\n- Fee: 2% (p. 3)\n- Notice: 30 days\n1. First\n2. Second\n<script>x</script>");
    expect(blocks.map((b) => b.kind)).toEqual(["heading", "paragraph", "list", "list", "paragraph"]);
    expect(blocks[1]).toEqual({ kind: "paragraph", parts: [
      { text: "The contract ", strong: false }, { text: "ends", strong: true }, { text: " in May (p. 2).", strong: false }] });
    expect(blocks[2]).toMatchObject({ ordered: false });
    expect((blocks[2] as { items: unknown[] }).items).toHaveLength(2);
    expect(blocks[3]).toMatchObject({ ordered: true });
    expect(blocks[4]).toEqual({ kind: "paragraph", parts: [{ text: "<script>x</script>", strong: false }] });
  });

  it("handles plain text", () => {
    expect(inline("plain")).toEqual([{ text: "plain", strong: false }]);
    expect(formatAnswer("")).toEqual([]);
  });
});

describe("recentHistory", () => {
  it("keeps the last turns, starting with the user", () => {
    const turns = [
      { role: "user" as const, content: "a" }, { role: "assistant" as const, content: "b" },
      { role: "user" as const, content: "c" }, { role: "assistant" as const, content: "d".repeat(3000) },
    ];
    expect(recentHistory(turns, 3).map((t) => t.content.length)).toEqual([1, 2000]);
    expect(recentHistory(turns, 3)[0]!.role).toBe("user");
  });
});
