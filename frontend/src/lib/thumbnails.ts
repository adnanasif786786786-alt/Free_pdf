/** Small previews: first PDF page via pdf.js, images via object URLs. */
import { loadPdf } from "./pdf-pages";

/** Render page 1 to a data URL. Returns null if the PDF can't be read (e.g. encrypted). */
export async function pdfThumbnail(file: Blob, width = 96): Promise<string | null> {
  try {
    const pdf = await loadPdf(file);
    try {
      return await pdf.render(0, width);
    } finally {
      await pdf.close();
    }
  } catch {
    return null;
  }
}

export async function thumbnailFor(file: File): Promise<string | null> {
  if (file.type.startsWith("image/") && file.type !== "image/heic") return URL.createObjectURL(file);
  if (file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf")) {
    return pdfThumbnail(file);
  }
  return null;
}
