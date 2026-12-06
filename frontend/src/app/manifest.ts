import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "FREE PDF",
    short_name: "FREE PDF",
    description: "Free PDF and image tools for any device.",
    start_url: "/",
    display: "standalone",
    background_color: "#f7f8f6",
    theme_color: "#0e7c6b",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
