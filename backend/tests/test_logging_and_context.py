from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from app.core.logging import JsonFormatter, request_id_var
from app.core.request_context import RequestContextMiddleware


def _record(msg: str, **extra: Any) -> logging.LogRecord:
    record = logging.LogRecord("test", logging.INFO, __file__, 1, msg, None, None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_json_formatter_includes_request_id_and_extras() -> None:
    token = request_id_var.set("req-12345678")
    try:
        line = JsonFormatter().format(_record("hello", job_id="abc"))
    finally:
        request_id_var.reset(token)
    data = json.loads(line)
    assert data["message"] == "hello"
    assert data["level"] == "INFO"
    assert data["request_id"] == "req-12345678"
    assert data["job_id"] == "abc"


def test_json_formatter_without_request_id() -> None:
    data = json.loads(JsonFormatter().format(_record("plain")))
    assert "request_id" not in data


def _run(headers: list[tuple[bytes, bytes]]) -> tuple[list[dict[str, Any]], str | None]:
    seen: dict[str, str | None] = {}

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        seen["id"] = request_id_var.get()
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    sent: list[dict[str, Any]] = []

    async def send(message: Any) -> None:
        sent.append(message)

    async def receive() -> dict[str, Any]:
        return {"type": "http.request"}

    scope = {"type": "http", "method": "GET", "path": "/x", "headers": headers}
    asyncio.run(RequestContextMiddleware(inner)(scope, receive, send))
    return sent, seen["id"]


def _response_id(sent: list[dict[str, Any]]) -> str:
    headers: dict[bytes, bytes] = dict(sent[0]["headers"])
    return headers[b"x-request-id"].decode()


def test_middleware_generates_request_id() -> None:
    sent, inner_id = _run([])
    assert inner_id is not None and len(inner_id) == 32
    assert _response_id(sent) == inner_id
    assert request_id_var.get() is None  # reset after the request


def test_middleware_keeps_valid_incoming_id() -> None:
    sent, inner_id = _run([(b"x-request-id", b"client-id-1234")])
    assert inner_id == "client-id-1234"
    assert _response_id(sent) == "client-id-1234"


def test_middleware_replaces_unsafe_incoming_id() -> None:
    sent, inner_id = _run([(b"x-request-id", b"bad id\nwith newline")])
    assert inner_id != "bad id\nwith newline"
    assert _response_id(sent) == inner_id


def test_security_headers_middleware() -> None:
    from app.core.security_headers import SecurityHeadersMiddleware

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": [(b"x-frame-options", b"SAMEORIGIN")]})
        await send({"type": "http.response.body", "body": b""})

    def headers_for(path: str, hsts: bool) -> dict[bytes, bytes]:
        sent: list[dict[str, Any]] = []

        async def send(message: Any) -> None:
            sent.append(message)

        async def receive() -> dict[str, Any]:
            return {"type": "http.request"}

        scope = {"type": "http", "path": path, "headers": []}
        asyncio.run(SecurityHeadersMiddleware(inner, hsts=hsts)(scope, receive, send))
        return dict(sent[0]["headers"])

    api = headers_for("/api/v1/tools", hsts=True)
    assert api[b"x-content-type-options"] == b"nosniff"
    assert api[b"x-frame-options"] == b"SAMEORIGIN"  # an explicit app header wins
    assert b"default-src 'none'" in api[b"content-security-policy"]
    assert b"max-age" in api[b"strict-transport-security"]
    assert b"content-security-policy" not in headers_for("/docs", hsts=False)
    assert b"strict-transport-security" not in headers_for("/api/health", hsts=False)
