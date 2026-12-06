"use client";

import { ArrowDown, ArrowUp, FileText, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { formatBytes } from "@/lib/files";
import { thumbnailFor } from "@/lib/thumbnails";
import { useI18n } from "@/i18n/client";

export interface PickedFile {
  id: string;
  file: File;
}

function Thumbnail({ file }: { file: File }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    void thumbnailFor(file).then((url) => {
      if (!active) {
        if (url?.startsWith("blob:")) URL.revokeObjectURL(url);
        return;
      }
      if (url?.startsWith("blob:")) objectUrl = url;
      setSrc(url);
    });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [file]);

  return (
    <span className="grid h-16 w-12 shrink-0 place-items-center overflow-hidden rounded-sm border border-border bg-surface-muted">
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element -- local blob/data preview
        <img src={src} alt="" className="h-full w-full object-contain" />
      ) : (
        <FileText aria-hidden="true" className="size-5 text-muted" />
      )}
    </span>
  );
}

export function FileList({
  files,
  reorderable,
  disabled = false,
  onRemove,
  onMove,
}: {
  files: PickedFile[];
  reorderable: boolean;
  disabled?: boolean;
  onRemove: (id: string) => void;
  onMove: (from: number, to: number) => void;
}) {
  const { t } = useI18n();
  const iconButton =
    "grid size-touch place-items-center rounded-card text-muted hover:bg-surface-muted hover:text-text disabled:opacity-30";
  return (
    <ol aria-label={t("files.aria")} className="flex flex-col gap-2">
      {files.map(({ id, file }, index) => (
        <li key={id} className="flex items-center gap-3 rounded-card border border-border bg-surface p-2 pe-1">
          <Thumbnail file={file} />
          <span className="min-w-0 flex-1">
            <span className="block truncate font-medium" title={file.name}>
              {file.name}
            </span>
            <bdi dir="ltr" className="text-sm text-muted">{formatBytes(file.size)}</bdi>
          </span>
          {reorderable && (
            <>
              <button
                type="button"
                className={iconButton}
                disabled={disabled || index === 0}
                onClick={() => onMove(index, index - 1)}
                aria-label={t("files.up", { name: file.name })}
              >
                <ArrowUp aria-hidden="true" className="size-5" />
              </button>
              <button
                type="button"
                className={iconButton}
                disabled={disabled || index === files.length - 1}
                onClick={() => onMove(index, index + 1)}
                aria-label={t("files.down", { name: file.name })}
              >
                <ArrowDown aria-hidden="true" className="size-5" />
              </button>
            </>
          )}
          <button
            type="button"
            className={iconButton}
            disabled={disabled}
            onClick={() => onRemove(id)}
            aria-label={t("files.remove", { name: file.name })}
          >
            <Trash2 aria-hidden="true" className="size-5" />
          </button>
        </li>
      ))}
    </ol>
  );
}
