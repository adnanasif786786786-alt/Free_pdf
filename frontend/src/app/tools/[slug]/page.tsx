import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AssistantPanel } from "@/components/AssistantPanel";
import { ComingSoonPanel } from "@/components/ComingSoonPanel";
import { LoadError } from "@/components/LoadError";
import { ToolPageLayout } from "@/components/ToolPageLayout";
import { ToolRunner } from "@/components/ToolRunner";
import { ApiError } from "@/lib/api/client";
import { serverApi } from "@/lib/api/server";
import type { ToolsResponse } from "@/lib/api/types";
import { getI18n } from "@/i18n/server";

export const dynamic = "force-dynamic";

type Props = { params: Promise<{ slug: string }> };

async function loadRegistry(): Promise<ToolsResponse | ApiError> {
  try {
    return await serverApi().getTools();
  } catch (error) {
    if (error instanceof ApiError) return error;
    throw error;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const [registry, i18n] = await Promise.all([loadRegistry(), getI18n()]);
  if (registry instanceof ApiError) return { title: "FREE PDF" };
  const tool = registry.tools.find((t) => t.slug === slug);
  if (!tool) return { title: i18n.t("page.notFound") };
  const title = i18n.t("page.titleSuffix", { name: i18n.toolName(tool) });
  const description = i18n.toolDescription(tool);
  return {
    title,
    description,
    keywords: tool.keywords,
    alternates: { canonical: `/tools/${tool.slug}` },
    openGraph: { title, description, url: `/tools/${tool.slug}` },
  };
}

export default async function ToolPage({ params }: Props) {
  const { slug } = await params;
  const [registry, i18n] = await Promise.all([loadRegistry(), getI18n()]);
  if (registry instanceof ApiError) {
    return <LoadError title={i18n.t("page.loadError")} message={i18n.error(registry.code, registry.message)} />;
  }
  const tool = registry.tools.find((t) => t.slug === slug);
  if (!tool) notFound();
  const category = registry.categories.find((c) => c.slug === tool.category);
  const categoryName = category ? i18n.categoryName(category) : "";

  return (
    <ToolPageLayout tool={tool} categoryName={categoryName} locale={i18n.locale}>
      {tool.status === "live" && tool.interactive ? (
        <AssistantPanel limits={registry.limits} />
      ) : tool.status === "live" ? (
        <ToolRunner tool={tool} limits={registry.limits} />
      ) : (
        <ComingSoonPanel tool={tool} locale={i18n.locale} />
      )}
    </ToolPageLayout>
  );
}
