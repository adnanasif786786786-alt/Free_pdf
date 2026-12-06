import { createApiClient } from "./client";

/**
 * API client for Server Components.
 *
 * Inside Docker the web container reaches the API by service name
 * (API_INTERNAL_URL); in local dev both fall back to the public URL.
 */
export function serverApi() {
  const baseUrl =
    process.env.API_INTERNAL_URL ??
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    "http://localhost:8000";
  return createApiClient({ baseUrl, init: { cache: "no-store" } });
}
