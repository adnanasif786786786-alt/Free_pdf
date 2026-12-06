import {
  FileInput,
  FileOutput,
  Gauge,
  Image as ImageIcon,
  Layers,
  PenLine,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from "lucide-react";

import type { ToolCategory } from "@/lib/api/types";

// Icons are per category (a fixed enum), so no tool list is duplicated here.
const ICONS: Record<ToolCategory, LucideIcon> = {
  organize: Layers,
  optimize: Gauge,
  "convert-to-pdf": FileInput,
  "convert-from-pdf": FileOutput,
  images: ImageIcon,
  edit: PenLine,
  security: ShieldCheck,
  ai: Sparkles,
};

export function CategoryIcon({
  category,
  className = "size-5",
}: {
  category: ToolCategory;
  className?: string;
}) {
  const Icon = ICONS[category];
  return <Icon aria-hidden="true" className={className} />;
}
