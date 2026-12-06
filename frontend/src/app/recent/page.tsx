import { RecentFiles } from "@/components/RecentFiles";
import { getI18n } from "@/i18n/server";

export async function generateMetadata() {
  const { t } = await getI18n();
  return { title: t("recent.title"), description: t("recent.pageDesc"), robots: { index: false } };
}

export default function RecentPage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 py-6">
      <RecentFiles />
    </div>
  );
}
