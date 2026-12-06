from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pydantic_settings")

from app.core.config import Settings  # noqa: E402


def test_defaults() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.file_retention_minutes == 60
    assert settings.cors_origins == ["http://localhost:3000"]


def test_reads_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TEMP_ROOT", str(tmp_path))
    monkeypatch.setenv("FILE_RETENTION_MINUTES", "15")
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example, https://b.example")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.temp_root == tmp_path
    assert settings.file_retention_minutes == 15
    assert settings.cors_origins == ["https://a.example", "https://b.example"]


def test_rejects_invalid_retention(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FILE_RETENTION_MINUTES", "0")
    with pytest.raises(ValueError):
        Settings(_env_file=None)  # type: ignore[call-arg]
