/**
 * Browser-side image tools with OffscreenCanvas (runs inside a Web Worker).
 * Only used for images without EXIF/ICC (see engine.ts), so nothing is lost.
 * Size rules match backend/app/processors/images.py.
 */
import { ClientToolError, type OutputFile } from "./pdf-ops";

const MIME: Record<string, string> = { jpg: "image/jpeg", png: "image/png", webp: "image/webp" };
const KEY: Record<string, string> = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };

export interface ResizeRules {
  mode: "pixels" | "percent";
  width: number;
  height: number;
  percent: number;
  keep_aspect: boolean;
  allow_upscale: boolean;
}

/** Same arithmetic as the server's target_size(). */
export function targetSize(w: number, h: number, o: ResizeRules): [number, number] {
  let nw: number;
  let nh: number;
  if (o.mode === "percent") {
    nw = Math.round((w * o.percent) / 100);
    nh = Math.round((h * o.percent) / 100);
  } else {
    if (!o.width && !o.height) throw new ClientToolError("Enter a width or a height.");
    if (o.keep_aspect) {
      const scale = Math.min(o.width ? o.width / w : Infinity, o.height ? o.height / h : Infinity);
      nw = Math.round(w * scale);
      nh = Math.round(h * scale);
    } else {
      nw = o.width || w;
      nh = o.height || h;
    }
  }
  if (!o.allow_upscale && (nw > w || nh > h)) {
    const f = Math.min(w / nw, h / nh, 1);
    nw = Math.round(nw * f);
    nh = Math.round(nh * f);
  }
  return [Math.max(1, nw), Math.max(1, nh)];
}

async function decode(bytes: Uint8Array, type: string): Promise<ImageBitmap> {
  return createImageBitmap(new Blob([bytes as BlobPart], { type }), { imageOrientation: "from-image" });
}

async function encode(bitmap: ImageBitmap, w: number, h: number, key: string, quality: number, background = "#ffffff"): Promise<Uint8Array> {
  const canvas = new OffscreenCanvas(w, h);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("no 2d context");
  if (key === "jpg") {
    ctx.fillStyle = background;
    ctx.fillRect(0, 0, w, h);
  }
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(bitmap, 0, 0, w, h);
  const blob = await canvas.convertToBlob({ type: MIME[key], quality: quality / 100 });
  if (blob.type !== MIME[key]) throw new Error(`browser can't write ${key}`); // fall back to server
  return new Uint8Array(await blob.arrayBuffer());
}

type ImageOp = (inputs: Uint8Array[], types: string[], o: Record<string, unknown>) => Promise<OutputFile[]>;

function named(base: string, key: string, i: number, total: number) {
  return total === 1 ? `${base}.${key}` : `${base}-${i + 1}.${key}`;
}

export const IMAGE_OPS: Record<string, ImageOp> = {
  async "convert-image"(inputs, types, o) {
    const key = String(o.format ?? "jpg");
    const quality = key === "jpg" ? Number(o.quality ?? 90) : key === "webp" ? 90 : 100;
    return Promise.all(inputs.map(async (bytes, i) => {
      const bmp = await decode(bytes, types[i]!);
      return { name: named("converted", key, i, inputs.length), mime: MIME[key]!, bytes: await encode(bmp, bmp.width, bmp.height, key, quality, String(o.background ?? "#ffffff")) };
    }));
  },
  async "resize-image"(inputs, types, o) {
    return Promise.all(inputs.map(async (bytes, i) => {
      const key = KEY[types[i]!]!;
      const bmp = await decode(bytes, types[i]!);
      const [w, h] = targetSize(bmp.width, bmp.height, { ...(o as unknown as ResizeRules) });
      return { name: named("resized", key, i, inputs.length), mime: MIME[key]!, bytes: await encode(bmp, w, h, key, 92) };
    }));
  },
  async "compress-image"(inputs, types, o) {
    return Promise.all(inputs.map(async (bytes, i) => {
      const key = KEY[types[i]!]!;
      const bmp = await decode(bytes, types[i]!);
      const target = Number(o.target_kb ?? 0) * 1024;
      let best = await encode(bmp, bmp.width, bmp.height, key, Number(o.quality ?? 75));
      if (target) {
        let [lo, hi] = [5, 95];
        while (lo <= hi) {
          const mid = (lo + hi) >> 1;
          const data = await encode(bmp, bmp.width, bmp.height, key, mid);
          if (data.length <= target) { best = data; lo = mid + 1; } else hi = mid - 1;
        }
      }
      // Never return a bigger file than the original.
      return { name: named("compressed", key, i, inputs.length), mime: MIME[key]!, bytes: best.length < bytes.length ? best : bytes };
    }));
  },
};
