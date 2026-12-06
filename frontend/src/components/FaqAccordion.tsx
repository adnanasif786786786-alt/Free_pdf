import { ChevronDown } from "lucide-react";

export interface FaqItem {
  question: string;
  answer: string;
}

/** Native <details> elements: keyboard and screen-reader friendly with no JS. */
export function FaqAccordion({ items }: { items: FaqItem[] }) {
  return (
    <div className="divide-y divide-border rounded-panel border border-border bg-surface">
      {items.map((item) => (
        <details key={item.question} className="group">
          <summary className="flex min-h-touch cursor-pointer list-none items-center justify-between gap-4 px-4 py-3 font-medium [&::-webkit-details-marker]:hidden">
            {item.question}
            <ChevronDown
              aria-hidden="true"
              className="size-5 shrink-0 text-muted transition-transform group-open:rotate-180"
            />
          </summary>
          <p className="px-4 pb-4 text-muted">{item.answer}</p>
        </details>
      ))}
    </div>
  );
}
