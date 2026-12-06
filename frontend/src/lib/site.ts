export const SITE_NAME = "FREE PDF";
export const SITE_DESCRIPTION =
  "Free PDF and image tools that work on any device: merge, split, compress, convert, sign and more. No sign-up.";

/** Public site URL used for canonical links, the sitemap and social cards. */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000").replace(
  /\/+$/,
  "",
);
