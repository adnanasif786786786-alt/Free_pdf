"""AI providers behind one small interface. Keys stay on the server.

- ``AnthropicProvider``: Claude Messages API (``POST /v1/messages``).
- ``OpenAICompatibleProvider``: any ``/chat/completions`` endpoint (OpenAI-style),
  e.g. a self-hosted Ollama at ``http://ollama:11434/v1`` (no per-use cost).

Standard library HTTP only (no SDK dependency). Never returns made-up text:
any failure raises an ``AIError`` the API turns into a clear message.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from app.core.errors import AppError

logger = logging.getLogger(__name__)

Role = Literal["user", "assistant"]


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True)
class AIResult:
    text: str
    input_tokens: int
    output_tokens: int
    stopped_early: bool  # hit the output limit


@dataclass(frozen=True)
class AIConfig:
    provider: Literal["none", "anthropic", "openai"]
    model: str
    api_key: str | None
    base_url: str
    anthropic_version: str = "2026-10-21"
    timeout_seconds: int = 60
    max_retries: int = 2


class AIError(AppError):
    status_code = 502
    code = "ai_failed"


class AIProvider(Protocol):
    name: str

    def complete(self, system: str, messages: list[ChatMessage], max_tokens: int) -> AIResult: ...


Transport = Callable[[urllib.request.Request, float], tuple[int, dict[str, str], bytes]]


def _urllib_transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (URL is from server config)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in (error.headers or {}).items()}, error.read()


class _HttpProvider:
    name = "http"

    def __init__(self, config: AIConfig, transport: Transport = _urllib_transport,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.config = config
        self.transport = transport
        self.sleep = sleep

    def _post(self, url: str, headers: dict[str, str], body: dict[str, object]) -> dict[str, object]:
        data = json.dumps(body).encode()
        attempts = self.config.max_retries + 1
        for attempt in range(attempts):
            request = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (https URL from server config)
                                             headers={"content-type": "application/json", **headers})
            try:
                status, resp_headers, raw = self.transport(request, self.config.timeout_seconds)
            except (TimeoutError, urllib.error.URLError, OSError) as error:
                logger.warning("ai_transport_error", extra={"attempt": attempt, "error": type(error).__name__})
                if attempt + 1 < attempts:
                    self.sleep(min(8.0, 0.5 * 2**attempt))
                    continue
                raise AIError("The AI service couldn't be reached. Please try again in a minute.",
                              code="ai_unreachable", status_code=503) from None
            if 200 <= status < 300:
                try:
                    parsed: dict[str, object] = json.loads(raw)
                except ValueError:
                    raise AIError("The AI service sent an unexpected reply.") from None
                return parsed
            should_retry = resp_headers.get("x-should-retry")
            retryable = status in (408, 409, 429) or status >= 500
            if should_retry is not None:
                retryable = should_retry.lower() == "true"
            logger.warning("ai_http_error", extra={"status": status, "attempt": attempt, "retry": retryable})
            if retryable and attempt + 1 < attempts:
                wait = resp_headers.get("retry-after")
                try:
                    delay = min(8.0, float(wait)) if wait else min(8.0, 0.5 * 2**attempt)
                except ValueError:
                    delay = 1.0
                self.sleep(delay)
                continue
            raise _error_for(status, raw)
        raise AIError("The AI service didn't answer. Please try again.")  # pragma: no cover


def _error_for(status: int, raw: bytes) -> AIError:
    detail = ""
    try:
        body = json.loads(raw)
        error = body.get("error") if isinstance(body, dict) else None
        if isinstance(error, dict):
            detail = str(error.get("type") or error.get("code") or "")
    except ValueError:
        pass
    if status in (401, 403):
        logger.error("ai_auth_failed", extra={"status": status})
        return AIError("The AI service isn't set up correctly on this server.", code="ai_not_configured", status_code=503)
    if status == 429:
        return AIError("The AI service is busy right now. Please try again in a few minutes.",
                       code="ai_busy", status_code=503)
    if status == 529 or detail == "overloaded_error":
        return AIError("The AI service is overloaded right now. Please try again shortly.", code="ai_busy", status_code=503)
    if status == 413:
        return AIError("This document is too long to send to the AI service.", code="ai_too_long", status_code=413)
    return AIError("The AI service couldn't answer. Please try again.")


class AnthropicProvider(_HttpProvider):
    name = "anthropic"

    def complete(self, system: str, messages: list[ChatMessage], max_tokens: int) -> AIResult:
        base = (self.config.base_url or "https://api.anthropic.com").rstrip("/")
        body: dict[str, object] = {
            "model": self.config.model,
            "max_tokens": max_tokens,
            # The document goes in the system prompt, which is cached across follow-up questions.
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        data = self._post(f"{base}/v1/messages", {
            "x-api-key": self.config.api_key or "",
            "anthropic-version": self.config.anthropic_version,
        }, body)
        blocks = data.get("content")
        text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text") \
            if isinstance(blocks, list) else ""
        if data.get("stop_reason") == "refusal" or not text.strip():
            raise AIError("The AI service didn't give an answer for this request.", code="ai_no_answer", status_code=422)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        assert isinstance(usage, dict)
        input_tokens = sum(int(usage.get(k) or 0) for k in
                           ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        return AIResult(text.strip(), input_tokens, int(usage.get("output_tokens") or 0),
                        data.get("stop_reason") == "max_tokens")


class OpenAICompatibleProvider(_HttpProvider):
    name = "openai"

    def complete(self, system: str, messages: list[ChatMessage], max_tokens: int) -> AIResult:
        base = self.config.base_url.rstrip("/")
        headers = {"authorization": f"Bearer {self.config.api_key}"} if self.config.api_key else {}
        body: dict[str, object] = {
            "model": self.config.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}] + [{"role": m.role, "content": m.content} for m in messages],
        }
        data = self._post(f"{base}/chat/completions", headers, body)
        choices = data.get("choices")
        first = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        message = first.get("message") if isinstance(first.get("message"), dict) else {}
        assert isinstance(message, dict)
        text = str(message.get("content") or "")
        if not text.strip():
            raise AIError("The AI service didn't give an answer for this request.", code="ai_no_answer", status_code=422)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        assert isinstance(usage, dict)
        return AIResult(text.strip(), int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0),
                        first.get("finish_reason") == "length")


def make_provider(config: AIConfig, transport: Transport = _urllib_transport,
                  sleep: Callable[[float], None] = time.sleep) -> AIProvider | None:
    """The configured provider, or None when AI is switched off."""
    if config.provider == "anthropic" and config.api_key:
        return AnthropicProvider(config, transport, sleep)
    if config.provider == "openai" and config.base_url:
        return OpenAICompatibleProvider(config, transport, sleep)
    return None
