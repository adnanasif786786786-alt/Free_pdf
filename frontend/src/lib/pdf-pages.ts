/** Load a PDF once with pdf.js and render any page to an image on demand. */

let pdfjsPromise: Promise<typeof import("pdfjs-dist")> | null = null;

export function loadPdfjs() {
  pdfjsPromise ??= import("pdfjs-dist").then((pdfjs) => {
    pdfjs.GlobalWorkerOptions.workerSrc = new URL(
      "pdfjs-dist/build/pdf.worker.min.mjs",
      import.meta.url,
    ).toString();
    return pdfjs;
  });
  return pdfjsPromise;
}

export interface LoadedPdf {
  pageCount: number;
  /** PNG data URL of page `index` (0-based), `width` CSS pixels wide (rendered at 2x). */
  render(index: number, width: number): Promise<string>;
  /** Displayed (rotation applied) width/height ratio of a page. */
  aspect(index: number): Promise<number>;
  /** Fillable AcroForm fields by name. */
  fields(): Promise<FormField[]>;
  close(): Promise<void>;
}

/** What pdf.js getFieldObjects() gives per widget (only the parts we use). */
export interface RawField {
  type?: string; value?: unknown; checkBox?: boolean; radioButton?: boolean;
  exportValues?: string; items?: { displayValue?: string }[];
}

/** One form field from pdf.js's widget list. Radio groups list each button as a widget. */
export function fieldFromPdfJs(name: string, widgets: RawField[]): FormField {
  // pdf.js may list a group's parent first (with an empty type), then each widget.
  const radios = widgets.filter((w) => w.type === "radiobutton" || w.radioButton);
  if (radios.length) {
    const options = [...new Set(radios.map((w) => w.exportValues ?? "").filter(Boolean))];
    const value = String(radios[0]!.value ?? "");
    return { name, type: "radio", value: value === "Off" ? "" : value, options };
  }
  const first = widgets.find((w) => w.type) ?? widgets[0];
  const kind = first?.type === "text" ? "text" : first?.type === "checkbox" || first?.checkBox ? "checkbox"
    : first?.type === "combobox" || first?.type === "listbox" ? "choice" : "other";
  const value = kind === "checkbox" ? Boolean(first?.value && first.value !== "Off") : String(first?.value ?? "");
  return { name, type: kind, value, options: (first?.items ?? []).map((i) => i.displayValue ?? "") };
}

export interface FormField {
  name: string;
  type: "text" | "checkbox" | "choice" | "radio" | "other";
  value: string | boolean;
  options: string[];
}

export class PdfLoadError extends Error {
  constructor(readonly reason: "password" | "invalid") {
    super(
      reason === "password"
        ? "This PDF is password protected. Unlock it first with Unlock PDF."
        : "This PDF couldn't be read. It may be damaged.",
    );
  }
}

export async function loadPdf(file: Blob): Promise<LoadedPdf> {
  const pdfjs = await loadPdfjs();
  const task = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) });
  let doc: Awaited<typeof task.promise>;
  try {
    doc = await task.promise;
  } catch (error) {
    await task.destroy();
    const name = (error as { name?: string } | null)?.name;
    throw new PdfLoadError(name === "PasswordException" ? "password" : "invalid");
  }
  return {
    pageCount: doc.numPages,
    async render(index, width) {
      const page = await doc.getPage(index + 1);
      const base = page.getViewport({ scale: 1 });
      const viewport = page.getViewport({ scale: (width * 2) / base.width });
      const canvas = document.createElement("canvas");
      canvas.width = Math.ceil(viewport.width);
      canvas.height = Math.ceil(viewport.height);
      await page.render({ canvas, viewport }).promise;
      page.cleanup();
      return canvas.toDataURL("image/png");
    },
    async aspect(index) {
      const viewport = (await doc.getPage(index + 1)).getViewport({ scale: 1 });
      return viewport.width / viewport.height;
    },
    async fields() {
      const raw = ((await doc.getFieldObjects()) ?? {}) as Record<string, RawField[]>;
      return Object.entries(raw).map(([name, widgets]) => fieldFromPdfJs(name, widgets));
    },
    close: () => task.destroy(),
  };
}
