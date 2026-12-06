/** Browser client for the AI assistant API. No keys here: the server holds them. */
import { ApiError } from "./client";
import { browserApiBase } from "./jobs";

export interface AiStatus { enabled: boolean; provider: "anthropic" | "openai" | null; model: string | null; max_pages: number }
export interface AiSession { session_id: string; name: string; pages: number; words: number; mode: "full" | "retrieval"; expires_at: string }
export type AiAction = "ask" | "summary" | "key_points" | "explain" | "quiz";
export interface AiTurn { role: "user" | "assistant"; content: string }
export interface AiAnswer {
  answer: string; pages: number[]; sources: number[]; mode: "full" | "retrieval"; truncated: boolean;
  usage: { input_tokens: number; output_tokens: number; calls: number };
}

async function json<T>(response: Response): Promise<T> {
  const text = await response.text();
  if (!response.ok) {
    try {
      const body = JSON.parse(text) as { code?: string; message?: string };
      if (body.code && body.message) throw new ApiError(body.code, body.message, response.status);
    } catch (error) {
      if (error instanceof ApiError) throw error;
    }
    throw new ApiError("http_error", "The server couldn't handle that. Please try again.", response.status);
  }
  return JSON.parse(text) as T;
}

async function call<T>(input: string, init?: RequestInit, fetchImpl: typeof fetch = fetch): Promise<T> {
  let response: Response;
  try {
    response = await fetchImpl(input, { cache: "no-store", ...init });
  } catch {
    throw new ApiError("network_error", "Couldn't reach the server. Check your connection and try again.", 0);
  }
  return json<T>(response);
}

export function getAiStatus(base = browserApiBase(), fetchImpl: typeof fetch = fetch): Promise<AiStatus> {
  return call<AiStatus>(`${base}/api/v1/ai/status`, undefined, fetchImpl);
}

export function createAiSession(file: File, consent: boolean, base = browserApiBase(), fetchImpl: typeof fetch = fetch): Promise<AiSession> {
  const form = new FormData();
  form.append("consent", consent ? "true" : "false");
  form.append("file", file, file.name);
  return call<AiSession>(`${base}/api/v1/ai/sessions`, { method: "POST", body: form }, fetchImpl);
}

export function sendAiMessage(
  sessionId: string,
  body: { action: AiAction; question?: string; passage?: string; language: "en" | "ur"; history?: AiTurn[]; count?: number },
  base = browserApiBase(), fetchImpl: typeof fetch = fetch,
): Promise<AiAnswer> {
  return call<AiAnswer>(`${base}/api/v1/ai/sessions/${encodeURIComponent(sessionId)}/messages`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  }, fetchImpl);
}

export async function endAiSession(sessionId: string, base = browserApiBase(), fetchImpl: typeof fetch = fetch): Promise<void> {
  try {
    const r = await fetchImpl(`${base}/api/v1/ai/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
    if (!r.ok && r.status !== 404) throw new ApiError("http_error", "Couldn't delete. Please try again.", r.status);
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError("network_error", "Couldn't reach the server. Check your connection and try again.", 0);
  }
}

/** Last few turns to send with a follow-up question (the server keeps no conversation). */
export function recentHistory(turns: AiTurn[], max = 6): AiTurn[] {
  const recent = turns.slice(-max);
  while (recent.length && recent[0]!.role !== "user") recent.shift();
  return recent.map((t) => ({ role: t.role, content: t.content.slice(0, 2000) }));
}
