from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfWriter
from reportlab.lib.pagesizes import A4, LETTER, landscape

from app.core.errors import AppError
from app.processors.organize import (
    AddBlankProcessor,
    DuplicateProcessor,
    ExtractProcessor,
    MergeProcessor,
    OrganizeProcessor,
    RemoveProcessor,
    SplitProcessor,
)
from app.registry.options import (
    AddBlankOptions,
    DuplicateOptions,
    ExtractOptions,
    MergeOptions,
    OrganizeOptions,
    PageInstruction,
    RemoveOptions,
    SplitOptions,
)
from app.services.page_ranges import PageRangeError
from tests.fixtures.generate import make_pdf
from tests.pdf_assertions import assert_valid_pdf, rotations, sizes, texts


@pytest.fixture
def five(tmp_path: Path) -> Path:
    """5 pages, mixed A4 / Letter / landscape A4, with images."""
    return make_pdf(tmp_path / "five.pdf", 5, sizes=[A4, LETTER, landscape(A4)], with_image=True)


@pytest.fixture
def work(tmp_path: Path) -> Path:
    d = tmp_path / "work"
    d.mkdir()
    return d


def P(*numbers: int) -> list[str]:
    return [f"Page {n}" for n in numbers]


# -- Merge -------------------------------------------------------------------
def test_merge_keeps_file_and_page_order(tmp_path: Path, work: Path, five: Path) -> None:
    other = make_pdf(tmp_path / "b.pdf", 2, text_prefix="Other")
    [out] = MergeProcessor().process([other, five], MergeOptions(), work)
    assert texts(out) == ["Other 1", "Other 2", *P(1, 2, 3, 4, 5)]
    assert sizes(out)[2:] == sizes(five)
    assert_valid_pdf(out)


def test_merge_needs_two_files(work: Path, five: Path) -> None:
    with pytest.raises(AppError):
        MergeProcessor().process([five], MergeOptions(), work)


def test_merge_keeps_rotation(tmp_path: Path, work: Path, five: Path) -> None:
    w = PdfWriter(clone_from=five)
    w.pages[0].rotate(90)
    w.write(tmp_path / "rot.pdf")
    [out] = MergeProcessor().process([tmp_path / "rot.pdf", five], MergeOptions(), work)
    assert rotations(out)[:6] == [90, 0, 0, 0, 0, 0]


# -- Split -------------------------------------------------------------------
def test_split_by_ranges(work: Path, five: Path) -> None:
    outs = SplitProcessor().process([five], SplitOptions(mode="ranges", ranges="1-2, 4, 3-5"), work)
    assert [o.name for o in outs] == ["pages-1-2.pdf", "page-4.pdf", "pages-3-5.pdf"]
    assert [texts(o) for o in outs] == [P(1, 2), P(4), P(3, 4, 5)]
    for o in outs:
        assert_valid_pdf(o)


def test_split_every_n(work: Path, five: Path) -> None:
    outs = SplitProcessor().process([five], SplitOptions(mode="every", every=2), work)
    assert [texts(o) for o in outs] == [P(1, 2), P(3, 4), P(5)]


def test_split_each_page_keeps_sizes(work: Path, five: Path) -> None:
    outs = SplitProcessor().process([five], SplitOptions(mode="each"), work)
    assert len(outs) == 5
    assert [sizes(o)[0] for o in outs] == sizes(five)


def test_split_bad_range(work: Path, five: Path) -> None:
    with pytest.raises(PageRangeError):
        SplitProcessor().process([five], SplitOptions(ranges="2-9"), work)


# -- Extract / Remove ----------------------------------------------------------
def test_extract_in_given_order(work: Path, five: Path) -> None:
    [out] = ExtractProcessor().process([five], ExtractOptions(pages="5, 1-2"), work)
    assert texts(out) == P(5, 1, 2)
    assert_valid_pdf(out)


def test_remove_pages(work: Path, five: Path) -> None:
    [out] = RemoveProcessor().process([five], RemoveOptions(pages="2, 4-5"), work)
    assert texts(out) == P(1, 3)


def test_remove_all_is_refused(work: Path, five: Path) -> None:
    with pytest.raises(AppError) as info:
        RemoveProcessor().process([five], RemoveOptions(pages="all"), work)
    assert info.value.code == "no_pages_left"


# -- Organize --------------------------------------------------------------------
def test_organize_reorders_rotates_and_drops(work: Path, five: Path) -> None:
    opts = OrganizeOptions(
        pages=[PageInstruction(page=3, rotate=90), PageInstruction(page=1), PageInstruction(page=5, rotate=180)]
    )
    [out] = OrganizeProcessor().process([five], opts, work)
    assert texts(out) == P(3, 1, 5)
    assert rotations(out) == [90, 0, 180]
    assert_valid_pdf(out)


def test_organize_rejects_missing_page(work: Path, five: Path) -> None:
    with pytest.raises(PageRangeError):
        OrganizeProcessor().process([five], OrganizeOptions(pages=[PageInstruction(page=9)]), work)


# -- Add blank ---------------------------------------------------------------------
def test_add_blank_after_pages_matching_size(work: Path, five: Path) -> None:
    [out] = AddBlankProcessor().process([five], AddBlankOptions(after="2, 5", count=2), work)
    assert texts(out) == ["Page 1", "Page 2", "", "", "Page 3", "Page 4", "Page 5", "", ""]
    assert sizes(out)[2] == sizes(five)[1]  # blank matches the Letter page before it
    assert_valid_pdf(out)


def test_add_blank_at_start_a4(work: Path, five: Path) -> None:
    [out] = AddBlankProcessor().process([five], AddBlankOptions(after="0", size="a4"), work)
    assert texts(out)[:2] == ["", "Page 1"]
    assert sizes(out)[0] == (595, 842)


# -- Duplicate ---------------------------------------------------------------------
def test_duplicate_after_each(work: Path, five: Path) -> None:
    [out] = DuplicateProcessor().process([five], DuplicateOptions(pages="2, 4", copies=2), work)
    assert texts(out) == P(1, 2, 2, 2, 3, 4, 4, 4, 5)
    assert_valid_pdf(out)


def test_duplicate_at_end(work: Path, five: Path) -> None:
    [out] = DuplicateProcessor().process([five], DuplicateOptions(pages="1", placement="end"), work)
    assert texts(out) == P(1, 2, 3, 4, 5, 1)
