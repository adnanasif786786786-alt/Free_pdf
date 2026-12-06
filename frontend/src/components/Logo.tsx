/** FREE PDF logo: a folded page with a "free" ribbon, plus the wordmark. */
export function LogoMark({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true" focusable="false">
      <rect width="64" height="64" rx="14" fill="var(--fp-primary)" />
      <path
        d="M20 13h17l10 10v27a3 3 0 0 1-3 3H20a3 3 0 0 1-3-3V16a3 3 0 0 1 3-3z"
        fill="var(--fp-surface)"
      />
      <path d="M37 13v10h10" fill="var(--fp-surface-muted)" />
      <rect x="23" y="31" width="18" height="5" rx="2.5" fill="var(--fp-accent)" />
      <rect x="23" y="40" width="12" height="4" rx="2" fill="var(--fp-primary)" />
    </svg>
  );
}

export function Logo() {
  return (
    <span className="inline-flex items-center gap-2">
      <LogoMark />
      <span className="text-lg font-extrabold tracking-tight text-text">
        FREE <span className="text-primary">PDF</span>
      </span>
    </span>
  );
}
