from __future__ import annotations

import json

import pytest

from app.core.errors import NotFoundError
from app.registry import (
    Category,
    Engine,
    all_tools,
    categories,
    find_tool,
    get_tool,
)

EXPECTED_COUNTS = {
    Category.ORGANIZE: 8,
    Category.OPTIMIZE: 6,
    Category.CONVERT_TO_PDF: 7,
    Category.CONVERT_FROM_PDF: 7,
    Category.IMAGES: 5,
    Category.EDIT: 9,
    Category.SECURITY: 4,
    Category.AI: 3,
}

# Tools Phase 9 will run in the browser; everything else stays on the server.
HYBRID = {
    "merge-pdf", "split-pdf", "extract-pages", "remove-pages", "organize-pages",
    "rotate-pdf", "add-blank-pages", "duplicate-pages",
    "convert-image", "compress-image", "resize-image",
}


# The 45 tools of v1. v2 must keep every one of them.
ORIGINAL_45 = frozenset(["add-blank-pages", "add-page-numbers", "compare-pdf", "compress-image", "compress-pdf", "convert-image", "crop-image", "crop-pdf", "csv-to-pdf", "duplicate-pages", "edit-pdf", "excel-to-pdf", "extract-pages", "fill-pdf-form", "flatten-pdf", "header-footer", "html-to-pdf", "image-to-pdf", "insert-pages", "merge-pdf", "ocr-pdf", "organize-pages", "pdf-to-excel", "pdf-to-html", "pdf-to-jpg", "pdf-to-pdfa", "pdf-to-png", "pdf-to-powerpoint", "pdf-to-txt", "pdf-to-word", "powerpoint-to-pdf", "protect-pdf", "redact-pdf", "remove-metadata", "remove-pages", "repair-pdf", "resize-image", "rotate-image", "rotate-pdf", "sign-pdf", "split-pdf", "txt-to-pdf", "unlock-pdf", "watermark-pdf", "word-to-pdf"])

# Tools added in v2 (advanced features).
V2_TOOLS = frozenset({"create-pdf-form", "ai-pdf-assistant", "translate-pdf", "pdf-to-audio"})


def test_registry_has_every_planned_tool_per_category() -> None:
    counts = {c: 0 for c in Category}
    for tool in all_tools():
        counts[tool.category] += 1
    assert counts == EXPECTED_COUNTS
    slugs = {t.slug for t in all_tools()}
    assert len(ORIGINAL_45) == 45
    assert slugs >= ORIGINAL_45, f"v1 tools missing: {sorted(ORIGINAL_45 - slugs)}"
    assert slugs == ORIGINAL_45 | V2_TOOLS


def test_slugs_and_names_are_unique() -> None:
    slugs = [t.slug for t in all_tools()]
    names = [t.name for t in all_tools()]
    assert len(slugs) == len(set(slugs))
    assert len(names) == len(set(names))


def test_every_tool_is_well_formed() -> None:
    for tool in all_tools():
        assert tool.description.endswith("."), tool.slug
        assert tool.keywords, tool.slug
        assert all(k == k.lower() for k in tool.keywords), tool.slug
        assert all("/" in m for m in tool.accepted_mime_types), tool.slug
        assert tool.max_files >= 1


def test_engine_plan_matches_hybrid_list() -> None:
    hybrid = {t.slug for t in all_tools() if t.engine is Engine.HYBRID}
    assert hybrid == HYBRID


def test_two_file_tools() -> None:
    assert get_tool("compare-pdf").max_files == 2
    assert get_tool("insert-pages").max_files == 2


def test_lookup_helpers() -> None:
    assert find_tool("merge-pdf") is get_tool("merge-pdf")
    assert find_tool("nope") is None
    with pytest.raises(NotFoundError) as info:
        get_tool("nope")
    assert info.value.code == "tool_not_found"
    assert info.value.status_code == 404


def test_public_dict_is_json_ready() -> None:
    data = get_tool("rotate-pdf").public_dict()
    json.dumps(data)
    assert set(data) == {
        "slug", "name", "category", "description", "keywords",
        "accepted_mime_types", "max_files", "min_files", "batch", "interactive", "note", "engine", "status", "popular",
        "options_schema", "i18n",
    }
    assert data["category"] == "organize"
    assert data["status"] == "live"
    assert set(data["options_schema"]["properties"]) == {"angle", "pages"}


def test_categories_are_ordered_and_labelled() -> None:
    cats = categories()
    assert [c["slug"] for c in cats] == [c.value for c in Category]
    assert all(c["name"] for c in cats)


def test_popular_tools() -> None:
    popular = {t.slug for t in all_tools() if t.popular}
    assert len(popular) == 8
    assert {"merge-pdf", "compress-pdf", "pdf-to-word"} <= popular


def test_every_tool_and_category_has_urdu_text() -> None:
    from app.registry.i18n_ur import CATEGORIES_UR, TOOLS_UR

    tools = all_tools()
    assert set(TOOLS_UR) == {t.slug for t in tools}
    for tool in tools:
        ur = tool.public_dict()["i18n"]["ur"]
        assert ur["name"] and ur["description"] and ur["keywords"], tool.slug
        assert (ur["note"] is None) == (tool.note is None), f"{tool.slug}: Urdu note must match English note"
        assert any("\u0600" <= ch <= "\u06ff" for ch in ur["description"]), tool.slug
    assert {c["slug"] for c in categories()} == set(CATEGORIES_UR)
    assert all(c["i18n"]["ur"]["name"] for c in categories())
