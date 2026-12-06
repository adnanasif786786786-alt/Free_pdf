"use client";

import { Share2 } from "lucide-react";
import { useEffect, useState } from "react";

import { pdfThumbnail } from "@/lib/thumbnails";

import { buttonClasses } from "./Button";
import { useI18n } from "@/i18n/client";

/** First-page (or image) preview of the result, plus Web Share where supported. */
export function ResultPreview({ url, name, mime, share = true }: { url: string; name: string; mime: string; share?: boolean }) {
  const { t } = useI18n();
  const [src, setSrc] = useState<string | null>(null);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [canShare, setCanShare] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    void fetch(url).then(async (response) => {
      if (!response.ok) return;
      const data = await response.blob();
      if (!active) return;
      setBlob(data);
      const file = new File([data], name, { type: mime });
      setCanShare(typeof navigator.canShare === "function" && navigator.canShare({ files: [file] }));
      if (mime === "application/pdf") setSrc(await pdfThumbnail(data, 160));
      else if (mime.startsWith("image/") || mime.startsWith("audio/")) setSrc((objectUrl = URL.createObjectURL(data)));
    }, () => undefined);
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url, name, mime]);

  return (
    <div className="flex w-full flex-col items-center gap-3">
      {src && mime.startsWith("audio/") && (
        <audio controls preload="metadata" src={src} className="w-full max-w-md" aria-label={t("result.listen", { name })} />
      )}
      {src && !mime.startsWith("audio/") && (
        // eslint-disable-next-line @next/next/no-img-element -- local preview
        <img src={src} alt={t("result.previewOf", { name })} className="max-h-56 rounded-card border border-border bg-white shadow-card" />
      )}
      {share && canShare && blob && (
        <button type="button" className={buttonClasses("secondary", "w-full sm:w-auto")}
          onClick={() => void navigator.share({ files: [new File([blob], name, { type: mime })], title: name }).catch(() => undefined)}>
          <Share2 aria-hidden="true" className="size-5" />
          {t("result.share")}
        </button>
      )}
    </div>
  );
}
