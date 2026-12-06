import { ImageResponse } from "next/og";

export const alt = "FREE PDF — free PDF and image tools";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: 80,
          background: "#0f1513",
          color: "#e8efec",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
          <div
            style={{
              width: 96,
              height: 96,
              borderRadius: 22,
              background: "#0e7c6b",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <div style={{ width: 46, height: 60, borderRadius: 6, background: "#ffffff", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <div style={{ width: 28, height: 8, borderRadius: 4, background: "#f2a541" }} />
            </div>
          </div>
          <div style={{ fontSize: 72, fontWeight: 800, display: "flex" }}>
            FREE&nbsp;<span style={{ color: "#3cc4a8" }}>PDF</span>
          </div>
        </div>
        <div style={{ fontSize: 40, marginTop: 40, color: "#a7b5af" }}>
          Merge, split, compress, convert and sign. Free, on any device.
        </div>
      </div>
    ),
    size,
  );
}
