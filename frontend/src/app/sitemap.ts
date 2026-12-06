import type { MetadataRoute } from "next";

import { serverApi } from "@/lib/api/server";
import { SITE_URL } from "@/lib/site";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const home = { url: `${SITE_URL}/`, changeFrequency: "weekly" as const, priority: 1 };
  try {
    const { tools } = await serverApi().getTools();
    return [
      home,
      ...tools.map((tool) => ({
        url: `${SITE_URL}/tools/${tool.slug}`,
        changeFrequency: "monthly" as const,
        priority: tool.status === "live" ? 0.8 : 0.3,
      })),
    ];
  } catch {
    return [home];
  }
}
