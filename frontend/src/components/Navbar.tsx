"use client";

import Link from "next/link";
import { Menu, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useI18n } from "@/i18n/client";
import type { MessageKey } from "@/i18n";

import { LanguageToggle } from "./LanguageToggle";
import { Logo } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";

const LINKS: { href: string; label: MessageKey }[] = [
  { href: "/#tools", label: "nav.allTools" },
  { href: "/recent", label: "nav.recent" },
  { href: "/#how-it-works", label: "nav.how" },
  { href: "/#faq", label: "nav.faq" },
];

export function Navbar() {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        toggleRef.current?.focus();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-surface/95 backdrop-blur">
      <nav aria-label={t("nav.main")} className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-2">
        <Link href="/" aria-label={t("nav.home")} className="me-auto rounded-card py-1">
          <Logo />
        </Link>

        <ul className="hidden items-center gap-1 md:flex">
          {LINKS.map((link) => (
            <li key={link.href}>
              <Link
                href={link.href}
                className="inline-flex min-h-touch items-center rounded-card px-3 font-medium text-text hover:bg-surface-muted"
              >
                {t(link.label)}
              </Link>
            </li>
          ))}
        </ul>

        <LanguageToggle />
        <ThemeToggle />

        <button
          ref={toggleRef}
          type="button"
          className="grid size-touch shrink-0 place-items-center rounded-card text-text hover:bg-surface-muted md:hidden"
          aria-expanded={open}
          aria-controls="mobile-menu"
          aria-label={open ? t("nav.closeMenu") : t("nav.openMenu")}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X aria-hidden="true" className="size-6" /> : <Menu aria-hidden="true" className="size-6" />}
        </button>
      </nav>

      <div
        id="mobile-menu"
        hidden={!open}
        className="border-t border-border bg-surface px-4 pb-4 md:hidden"
      >
        <ul className="flex flex-col pt-2">
          {LINKS.map((link) => (
            <li key={link.href}>
              <Link
                href={link.href}
                onClick={() => setOpen(false)}
                className="flex min-h-touch items-center rounded-card px-3 text-lg font-medium text-text hover:bg-surface-muted"
              >
                {t(link.label)}
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </header>
  );
}
