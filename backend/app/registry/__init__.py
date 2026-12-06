"""Read-only access to the tool registry."""

from __future__ import annotations

from app.core.errors import NotFoundError
from app.registry.models import (
    CATEGORY_LABELS,
    Category,
    Engine,
    ToolDefinition,
    ToolOptions,
    ToolStatus,
)
from app.registry.tools import TOOLS

_BY_SLUG: dict[str, ToolDefinition] = {tool.slug: tool for tool in TOOLS}


def all_tools() -> tuple[ToolDefinition, ...]:
    return TOOLS


def find_tool(slug: str) -> ToolDefinition | None:
    return _BY_SLUG.get(slug)


def get_tool(slug: str) -> ToolDefinition:
    tool = find_tool(slug)
    if tool is None:
        raise NotFoundError(
            f'There is no tool called "{slug}". Pick a tool from the list and try again.',
            code="tool_not_found",
        )
    return tool


def categories() -> list[dict[str, object]]:
    from app.registry.i18n_ur import CATEGORIES_UR

    return [
        {"slug": c.value, "name": CATEGORY_LABELS[c], "i18n": {"ur": {"name": CATEGORIES_UR[c.value]}}}
        for c in Category
    ]


__all__ = [
    "Category",
    "Engine",
    "ToolDefinition",
    "ToolOptions",
    "ToolStatus",
    "all_tools",
    "categories",
    "find_tool",
    "get_tool",
]
