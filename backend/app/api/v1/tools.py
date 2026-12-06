from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.api.deps import SettingsDep
from app.registry import all_tools, categories, get_tool

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("")
async def list_tools(settings: SettingsDep) -> dict[str, Any]:
    return {
        "categories": categories(),
        "tools": [tool.public_dict() for tool in all_tools()],
        "limits": {
            "max_file_size_mb": settings.max_file_size_mb,
            "max_job_size_mb": settings.max_job_size_mb,
            "retention_minutes": settings.file_retention_minutes,
        },
    }


@router.get("/{slug}")
async def read_tool(slug: str) -> dict[str, Any]:
    return get_tool(slug).public_dict()
