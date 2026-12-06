"use client";

import Link from "next/link";

import { useI18n } from "@/i18n/client";

import { Logo } from "./Logo";

export function Footer() {
  const { t } = useI18n();
  return (
    <footer className="mt-16 border-t border-border bg-surface">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 sm:flex-row sm:items-center sm:justify-between">
        <Link href="/" aria-label={t("nav.home")} className="w-fit">
          <Logo />
        </Link>
        <p className="text-sm text-muted">
          {t("footer.text")}
        </p>
      </div>
    </footer>
  );
}
