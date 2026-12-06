"""AI / translation / speech settings for code that runs in the worker (read from the environment).

The API reads the same variables through ``Settings``; the worker process gets the
same environment (docker-compose ``env_file``), so both see one configuration.
"""

from __future__ import annotations

import os

from app.ai.providers import AIConfig


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def ai_config_from_env() -> AIConfig:
    provider = os.environ.get("AI_PROVIDER", "none").strip().lower()
    if provider not in ("anthropic", "openai"):
        provider = "none"
    return AIConfig(
        provider=provider,  # type: ignore[arg-type]
        model=os.environ.get("AI_MODEL", "claude-haiku-5-5"),
        api_key=os.environ.get("AI_API_KEY") or None,
        base_url=os.environ.get("AI_BASE_URL", ""),
        anthropic_version=os.environ.get("AI_ANTHROPIC_VERSION", "2026-10-21"),
        timeout_seconds=_int("AI_TIMEOUT_SECONDS", 60),
    )


def translation_engine() -> str:
    return os.environ.get("TRANSLATION_ENGINE", "ai").strip().lower()


def libretranslate() -> tuple[str, str | None]:
    return os.environ.get("LIBRETRANSLATE_URL", "").rstrip("/"), os.environ.get("LIBRETRANSLATE_API_KEY") or None


def translate_max_pages() -> int:
    return _int("TRANSLATE_MAX_PAGES", 50)
