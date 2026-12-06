import { describe, expect, it } from "vitest";

import { ApiError, createApiClient } from "./client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function clientReturning(response: Response | Error) {
  const calls: string[] = [];
  const fetchImpl = (async (input: RequestInfo | URL) => {
    calls.push(String(input));
    if (response instanceof Error) throw response;
    return response;
  }) as typeof fetch;
  return { api: createApiClient({ baseUrl: "http://api.test/", fetchImpl }), calls };
}

describe("createApiClient", () => {
  it("fetches tools from the versioned endpoint", async () => {
    const body = { categories: [{ slug: "organize", name: "Organize" }], tools: [] };
    const { api, calls } = clientReturning(jsonResponse(body));
    await expect(api.getTools()).resolves.toEqual(body);
    expect(calls).toEqual(["http://api.test/api/v1/tools"]);
  });

  it("returns health", async () => {
    const { api } = clientReturning(jsonResponse({ status: "ok", version: "0.1.0" }));
    await expect(api.getHealth()).resolves.toMatchObject({ status: "ok" });
  });

  it("turns {code, message} errors into ApiError", async () => {
    const { api } = clientReturning(
      jsonResponse({ code: "tool_not_found", message: "No such tool." }, 404),
    );
    const error = await api.getTools().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: "tool_not_found", message: "No such tool.", status: 404 });
  });

  it("reports network failures with a friendly message", async () => {
    const { api } = clientReturning(new TypeError("fetch failed"));
    await expect(api.getTools()).rejects.toMatchObject({ code: "network_error", status: 0 });
  });

  it("rejects unexpected bodies", async () => {
    const { api } = clientReturning(jsonResponse({ hello: "world" }));
    await expect(api.getTools()).rejects.toMatchObject({ code: "invalid_response" });
  });

  it("handles non-JSON error pages", async () => {
    const { api } = clientReturning(new Response("<html>502</html>", { status: 502 }));
    await expect(api.getTools()).rejects.toMatchObject({ code: "http_error", status: 502 });
  });
});
