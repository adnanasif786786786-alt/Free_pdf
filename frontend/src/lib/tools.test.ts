import { describe, expect, it } from "vitest";

import type { CategoryInfo, Tool } from "./api/types";
import { groupToolsByCategory } from "./tools";

function tool(slug: string, category: Tool["category"]): Tool {
  return {
    slug,
    name: slug,
    category,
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
  };
}

const categories: CategoryInfo[] = [
  { slug: "organize", name: "Organize" },
  { slug: "optimize", name: "Optimize" },
  { slug: "security", name: "Security" },
];

describe("groupToolsByCategory", () => {
  it("keeps category order and drops empty categories", () => {
    const groups = groupToolsByCategory(categories, [
      tool("protect-pdf", "security"),
      tool("merge-pdf", "organize"),
      tool("split-pdf", "organize"),
    ]);
    expect(groups.map((g) => g.category.slug)).toEqual(["organize", "security"]);
    expect(groups[0]?.tools.map((t) => t.slug)).toEqual(["merge-pdf", "split-pdf"]);
  });
});
