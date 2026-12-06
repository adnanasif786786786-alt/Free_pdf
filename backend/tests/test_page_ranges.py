from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.services.page_ranges import PageRangeError, parse_page_ranges

CASES: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parents[2] / "shared" / "page-range-cases.json").read_text()
)


@pytest.mark.parametrize("case", CASES["valid"], ids=lambda c: repr(c["spec"]))
def test_valid(case: dict[str, Any]) -> None:
    assert parse_page_ranges(case["spec"], case["count"]) == case["pages"]


@pytest.mark.parametrize("case", CASES["invalid"], ids=lambda c: repr(c["spec"]))
def test_invalid(case: dict[str, Any]) -> None:
    with pytest.raises(PageRangeError) as info:
        parse_page_ranges(case["spec"], case["count"])
    assert info.value.code == "invalid_page_range"
