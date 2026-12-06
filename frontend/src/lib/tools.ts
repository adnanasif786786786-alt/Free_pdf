import type { CategoryInfo, Tool } from "./api/types";

export interface CategoryGroup {
  category: CategoryInfo;
  tools: Tool[];
}

/** Group tools under their categories, in the order the API lists categories. */
export function groupToolsByCategory(categories: CategoryInfo[], tools: Tool[]): CategoryGroup[] {
  return categories
    .map((category) => ({
      category,
      tools: tools.filter((tool) => tool.category === category.slug),
    }))
    .filter((group) => group.tools.length > 0);
}
