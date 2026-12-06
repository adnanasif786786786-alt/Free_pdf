"""Types that describe a tool in the registry."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.registry.i18n_ur import tool_i18n


class Category(StrEnum):
    ORGANIZE = "organize"
    OPTIMIZE = "optimize"
    CONVERT_TO_PDF = "convert-to-pdf"
    CONVERT_FROM_PDF = "convert-from-pdf"
    IMAGES = "images"
    EDIT = "edit"
    SECURITY = "security"
    AI = "ai"


CATEGORY_LABELS: dict[Category, str] = {
    Category.ORGANIZE: "Organize",
    Category.AI: "AI tools",
    Category.OPTIMIZE: "Optimize",
    Category.CONVERT_TO_PDF: "Convert to PDF",
    Category.CONVERT_FROM_PDF: "Convert from PDF",
    Category.IMAGES: "Images",
    Category.EDIT: "Edit",
    Category.SECURITY: "Security",
}


class Engine(StrEnum):
    BROWSER = "browser"
    SERVER = "server"
    HYBRID = "hybrid"


class ToolStatus(StrEnum):
    LIVE = "live"
    COMING_SOON = "coming-soon"


class ToolOptions(BaseModel):
    """Base for every tool's options model. Unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ToolDefinition(BaseModel):
    """One registry entry. ``options_model`` is internal; clients get its JSON schema."""

    model_config = ConfigDict(frozen=True)

    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str
    category: Category
    description: str
    keywords: tuple[str, ...]
    accepted_mime_types: tuple[str, ...] = Field(min_length=1)
    max_files: int = Field(ge=1)
    #: 0 lets a tool run without files (HTML to PDF from a URL).
    min_files: int = Field(default=1, ge=0)
    #: Shown on converter pages: what may not convert perfectly.
    note: str | None = None
    engine: Engine
    status: ToolStatus = ToolStatus.COMING_SOON
    #: Shown in the homepage "Popular tools" row.
    popular: bool = False
    #: Heavy tools run in the RQ worker; light tools run inline in the API.
    heavy: bool = False
    #: Batch tools take several files and run once per file (per-file results).
    batch: bool = False
    #: Interactive tools have their own page and API (e.g. the AI assistant), not the job runner.
    interactive: bool = False
    options_model: type[ToolOptions] = ToolOptions

    def public_dict(self) -> dict[str, Any]:
        """Shape returned by the API (and consumed by the frontend)."""
        return {
            "slug": self.slug,
            "name": self.name,
            "category": self.category.value,
            "description": self.description,
            "keywords": list(self.keywords),
            "accepted_mime_types": list(self.accepted_mime_types),
            "max_files": self.max_files,
            "min_files": self.min_files,
            "batch": self.batch,
            "interactive": self.interactive,
            "note": self.note,
            "engine": self.engine.value,
            "status": self.status.value,
            "popular": self.popular,
            "options_schema": self.options_model.model_json_schema(),
            "i18n": tool_i18n(self.slug),
        }
