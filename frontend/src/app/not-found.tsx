import Link from "next/link";

import { buttonClasses } from "@/components/Button";
import { getI18n } from "@/i18n/server";

export default async function NotFound() {
  const { t } = await getI18n();
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-4 py-16 text-center">
      <h1 className="text-3xl font-extrabold">{t("notFound.title")}</h1>
      <p className="text-muted">{t("notFound.text")}</p>
      <Link href="/#tools" className={buttonClasses("primary")}>
        {t("notFound.cta")}
      </Link>
    </div>
  );
}
