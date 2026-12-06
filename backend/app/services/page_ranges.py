"""Page-range parser shared (by test vectors) with frontend/src/lib/page-ranges.ts.

Syntax (1-based, spaces ignored): ``"1-3,5,8-"``; ``"-3"`` = first three;
``"all"`` or empty = every page. The result is 0-based page indexes in the
order written, duplicates removed. Both implementations must pass
shared/page-range-cases.json.
"""

from __future__ import annotations

import re

from app.core.errors import AppError

_PART = re.compile(r"^(\d*)(-?)(\d*)$")


class PageRangeError(AppError):
    code = "invalid_page_range"


def parse_page_ranges(spec: str, page_count: int) -> list[int]:
    text = spec.replace(" ", "").lower()
    if text in {"", "all"}:
        return list(range(page_count))

    result: list[int] = []
    seen: set[int] = set()
    for part in text.split(","):
        match = _PART.match(part)
        if not part or not match or (not match.group(1) and not match.group(3)):
            raise PageRangeError(
                f'"{part}" isn\'t a valid page range. Use numbers like 1-3, 5, 8-.'
            )
        first_s, dash, last_s = match.groups()
        first = int(first_s) if first_s else 1
        last = (int(last_s) if last_s else page_count) if dash else first
        if first < 1 or last < 1:
            raise PageRangeError("Page numbers start at 1.")
        if first > page_count or last > page_count:
            raise PageRangeError(
                f"This document has {page_count} page{'s' if page_count != 1 else ''}, "
                f'so "{part}" is out of range.'
            )
        if first > last:
            raise PageRangeError(f'"{part}" goes backwards. Write the smaller page first.')
        for page in range(first - 1, last):
            if page not in seen:
                seen.add(page)
                result.append(page)
    return result
