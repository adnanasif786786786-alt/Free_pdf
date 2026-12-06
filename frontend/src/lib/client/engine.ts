/** Decide where a job runs: on the device (browser) or on the server. */
import type { Tool } from "../api/types";

export const BROWSER_PDF_TOOLS = new Set([
  "merge-pdf", "split-pdf", "rotate-pdf", "extract-pages", "remove-pages",
  "organize-pages", "add-blank-pages", "duplicate-pages",
]);
export const BROWSER_IMAGE_TOOLS = new Set(["convert-image", "resize-image", "compress-image"]);

export interface DeviceInfo {
  /** navigator.deviceMemory in GB (undefined when the browser doesn't say). */
  memoryGb?: number;
  workers: boolean;
}

const MB = 1024 * 1024;

/** Largest total input the device should handle locally. */
export function browserLimitBytes(device: DeviceInfo): number {
  if (device.memoryGb !== undefined && device.memoryGb <= 2) return 15 * MB;
  if (device.memoryGb !== undefined && device.memoryGb <= 4) return 40 * MB;
  return 80 * MB;
}

/**
 * True if image bytes carry EXIF or a color profile (JPEG APP1/APP2, PNG
 * iCCP/eXIf, WebP ICCP/EXIF). Canvas re-encoding would drop them, so such
 * images go to the server unless the user asked to remove photo details.
 */
export function hasImageMetadata(head: Uint8Array): boolean {
  const text = new TextDecoder("latin1").decode(head);
  return ["Exif\u0000\u0000", "ICC_PROFILE", "iCCP", "eXIf", "ICCP", "EXIF"].some((m) => text.includes(m));
}

export function chooseEngine(
  tool: Tool,
  files: { size: number; type: string; name: string }[],
  device: DeviceInfo,
  { options = {}, imagesHaveMetadata = false }: { options?: Record<string, unknown>; imagesHaveMetadata?: boolean } = {},
): "browser" | "server" {
  if (tool.engine === "server" || !device.workers) return "server";
  const supported = BROWSER_PDF_TOOLS.has(tool.slug) || BROWSER_IMAGE_TOOLS.has(tool.slug);
  if (!supported) return "server";
  if (BROWSER_IMAGE_TOOLS.has(tool.slug)) {
    if (files.some((f) => !/^image\/(jpeg|png|webp)$/.test(f.type))) return "server";
    if (imagesHaveMetadata && options.strip_metadata !== true) return "server";
    // PNG compression needs palette reduction, which canvas can't do.
    if (tool.slug === "compress-image" && files.some((f) => f.type === "image/png")) return "server";
  }
  const total = files.reduce((sum, f) => sum + f.size, 0);
  return total <= browserLimitBytes(device) ? "browser" : "server";
}

export function currentDevice(): DeviceInfo {
  const nav = typeof navigator !== "undefined" ? (navigator as Navigator & { deviceMemory?: number }) : undefined;
  return { memoryGb: nav?.deviceMemory, workers: typeof Worker !== "undefined" };
}
