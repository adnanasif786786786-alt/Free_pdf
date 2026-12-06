from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.errors import NotFoundError, NotImplementedYetError
from app.processors import Processor, get_processor, register, registered_slugs, unregister
from app.registry import ToolOptions, ToolStatus, all_tools, get_tool
from app.services.jobs import resolve_runnable_tool
from tests.conftest import coming_soon_slug


class CopyProcessor(Processor[ToolOptions]):
    slug = "merge-pdf"

    def process(self, inputs: list[Path], options: ToolOptions, workdir: Path) -> list[Path]:
        out = workdir / "out.bin"
        out.write_bytes(b"".join(p.read_bytes() for p in inputs))
        return [out]


@pytest.fixture
def copy_processor() -> Iterator[CopyProcessor]:
    processor = CopyProcessor()
    processor.slug = coming_soon_slug()  # type: ignore[misc]
    register(processor)
    yield processor
    unregister(processor.slug)


def test_live_status_matches_registered_processors() -> None:
    # (the copy_processor fixture is not active here)
    """A tool is live if and only if a processor exists for it."""
    live = {t.slug for t in all_tools() if t.status is ToolStatus.LIVE and not t.interactive}
    assert live == set(registered_slugs())


def test_processor_interface(tmp_path: Path, copy_processor: CopyProcessor) -> None:
    src = tmp_path / "a.bin"
    src.write_bytes(b"abc")
    work = tmp_path / "work"
    work.mkdir()
    outputs = copy_processor.process([src], ToolOptions(), work)
    assert outputs == [work / "out.bin"]
    assert outputs[0].read_bytes() == b"abc"
    assert get_processor(copy_processor.slug) is copy_processor


def test_register_rejects_unknown_and_duplicate(copy_processor: CopyProcessor) -> None:
    with pytest.raises(ValueError, match="already registered"):
        register(CopyProcessor())

    class Unknown(CopyProcessor):
        slug = "not-a-tool"

    with pytest.raises(ValueError, match="unknown tool"):
        register(Unknown())


def test_options_reject_unknown_fields() -> None:
    with pytest.raises(ValueError):
        ToolOptions.model_validate({"surprise": 1})


def test_resolve_unknown_tool_is_404() -> None:
    with pytest.raises(NotFoundError):
        resolve_runnable_tool("nope")


def test_resolve_coming_soon_tool_is_501() -> None:
    slug = coming_soon_slug()
    with pytest.raises(NotImplementedYetError) as info:
        resolve_runnable_tool(slug)
    assert info.value.status_code == 501
    assert info.value.code == "tool_not_available"
    assert get_tool(slug).name in info.value.message


def test_resolve_live_tool() -> None:
    tool, processor = resolve_runnable_tool("rotate-pdf")
    assert tool.slug == processor.slug == "rotate-pdf"


def test_processor_options_match_registry() -> None:
    for slug in registered_slugs():
        processor = get_processor(slug)
        assert processor is not None
        assert processor.options_model is get_tool(slug).options_model, slug


def test_resolve_still_501_when_processor_exists_but_tool_not_live(
    copy_processor: CopyProcessor,
) -> None:
    with pytest.raises(NotImplementedYetError):
        resolve_runnable_tool(copy_processor.slug)
