from __future__ import annotations

from pathlib import Path

import pytest

from app.registry import ToolStatus, all_tools
from tests.fixtures.generate import make_pdf


@pytest.fixture
def pdf3(tmp_path: Path) -> Path:
    return make_pdf(tmp_path / "three.pdf", 3)


def coming_soon_slug() -> str:
    """Any tool that is not live yet (skips once every tool is live)."""
    for tool in all_tools():
        if tool.status is ToolStatus.COMING_SOON:
            return tool.slug
    pytest.skip("every tool is live")
