import { WifiOff } from "lucide-react";

import { getI18n } from "@/i18n/server";

export async function generateMetadata() {
  const { t } = await getI18n();
  return { title: t("offline.title") };
}

export default async function OfflinePage() {
  const { t } = await getI18n();
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-4 py-16 text-center">
      <WifiOff aria-hidden="true" className="size-12 text-muted" />
      <h1 className="text-3xl font-extrabold">{t("offline.title")}</h1>
      <p className="text-muted">{t("offline.text")}</p>
      <a href="/" className="inline-flex min-h-touch items-center rounded-card bg-primary px-5 font-semibold text-on-primary">
        {t("offline.retry")}
      </a>
    </div>
  );
}
