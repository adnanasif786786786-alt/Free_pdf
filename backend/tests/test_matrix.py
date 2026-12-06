"""Full tool × fixture matrix (slow, a few minutes): pytest -m slow"""

from __future__ import annotations

import pytest

from tests.matrix import run_matrix


@pytest.mark.slow
def test_no_tool_crashes_on_any_fixture() -> None:
    results = run_matrix()
    failures = [f"{slug} on {key}: {cell.detail.splitlines()[0]}"
                for slug, cells in results.items() for key, cell in cells.items() if cell.status == "FAIL"]
    assert failures == []
