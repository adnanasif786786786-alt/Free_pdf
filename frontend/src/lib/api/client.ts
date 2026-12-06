import type { ApiErrorBody, HealthResponse, ToolsResponse } from "./types";

/** An error that is always safe to show to the user. */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

const NETWORK_MESSAGE =
  "We couldn't reach the FREE PDF server. Check your connection and try again.";
const UNEXPECTED_MESSAGE =
  "The server sent an unexpected reply. Please refresh the page and try again.";

function isErrorBody(value: unknown): value is ApiErrorBody {
  return (
    typeof value === "object" &&
    value !== null &&
    typeof (value as ApiErrorBody).code === "string" &&
    typeof (value as ApiErrorBody).message === "string"
  );
}

function isToolsResponse(value: unknown): value is ToolsResponse {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Partial<ToolsResponse>;
  return Array.isArray(v.tools) && Array.isArray(v.categories);
}

function isHealthResponse(value: unknown): value is HealthResponse {
  return (
    typeof value === "object" && value !== null && (value as HealthResponse).status === "ok"
  );
}

type Guard<T> = (value: unknown) => value is T;

export interface ApiClient {
  getHealth(): Promise<HealthResponse>;
  getTools(): Promise<ToolsResponse>;
}

export interface ApiClientOptions {
  baseUrl: string;
  fetchImpl?: typeof fetch;
  init?: RequestInit;
}

export function createApiClient({ baseUrl, fetchImpl = fetch, init }: ApiClientOptions): ApiClient {
  const root = baseUrl.replace(/\/+$/, "");

  async function getJson<T>(path: string, guard: Guard<T>): Promise<T> {
    const headers = new Headers(init?.headers);
    headers.set("Accept", "application/json");
    let response: Response;
    try {
      response = await fetchImpl(`${root}${path}`, { ...init, headers });
    } catch {
      throw new ApiError("network_error", NETWORK_MESSAGE, 0);
    }

    let body: unknown;
    try {
      body = await response.json();
    } catch {
      body = undefined;
    }

    if (!response.ok) {
      if (isErrorBody(body)) throw new ApiError(body.code, body.message, response.status);
      throw new ApiError("http_error", UNEXPECTED_MESSAGE, response.status);
    }
    if (!guard(body)) throw new ApiError("invalid_response", UNEXPECTED_MESSAGE, response.status);
    return body;
  }

  return {
    getHealth: () => getJson("/api/health", isHealthResponse),
    getTools: () => getJson("/api/v1/tools", isToolsResponse),
  };
}
