from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from app.core.errors import AppError, NotFoundError, NotImplementedYetError
from app.services.dispatch import JobDispatcher
from app.services.job_store import InMemoryJobStore, JobState
from app.services.jobs import UnsupportedFileError, build_job_record
from app.services.storage import JobPaths, JobStorage
from app.services.uploads import ReceivedFile, ReceivedForm
from tests.fixtures.generate import make_png


def form_with(
    tmp_path: Path, tool: str, files: list[tuple[str, Path]], options: str | None = None
) -> tuple[JobStorage, JobPaths, ReceivedForm]:
    storage = JobStorage(tmp_path / "jobs")
    job = storage.create_job()
    form = ReceivedForm(fields={"tool": tool})
    if options is not None:
        form.fields["options"] = options
    for name, source in files:
        stored = storage.allocate_input(job, name)
        stored.path.write_bytes(source.read_bytes())
        form.files.append(ReceivedFile(stored.path, stored.display_name, stored.path.stat().st_size))
    return storage, job, form


def test_valid_rotate_upload(tmp_path: Path, pdf3: Path) -> None:
    _, job, form = form_with(tmp_path, "rotate-pdf", [("a.pdf", pdf3)], '{"angle": 180}')
    record, _ = build_job_record(job, form)
    assert record.tool == "rotate-pdf"
    assert record.options == {"angle": 180, "pages": "all"}
    assert record.input_names == ["a.pdf"]


def test_unknown_tool(tmp_path: Path, pdf3: Path) -> None:
    _, job, form = form_with(tmp_path, "nope", [("a.pdf", pdf3)])
    with pytest.raises(NotFoundError):
        build_job_record(job, form)


def test_coming_soon_tool(tmp_path: Path, pdf3: Path) -> None:
    _, job, form = form_with(tmp_path, "rotate-pdf", [("a.pdf", pdf3)])
    from tests.test_processors import coming_soon_slug

    form.fields["tool"] = coming_soon_slug()  # skips once every tool is live
    with pytest.raises(NotImplementedYetError):
        build_job_record(job, form)


def test_wrong_type_rejected_by_content(tmp_path: Path) -> None:
    png = make_png(tmp_path / "x.png")
    _, job, form = form_with(tmp_path, "rotate-pdf", [("looks-like.pdf", png)])
    with pytest.raises(UnsupportedFileError) as info:
        build_job_record(job, form)
    assert info.value.status_code == 415
    assert "looks-like.pdf" in info.value.message


def test_file_count_rules(tmp_path: Path, pdf3: Path) -> None:
    _, job, form = form_with(tmp_path, "split-pdf", [("a.pdf", pdf3), ("b.pdf", pdf3)])
    with pytest.raises(AppError) as info:
        build_job_record(job, form)
    assert info.value.code == "too_many_files"
    _, job, form = form_with(tmp_path, "rotate-pdf", [])
    with pytest.raises(AppError) as info:
        build_job_record(job, form)
    assert info.value.code == "no_files"


@pytest.mark.parametrize("options", ["not json", "[1]", '{"angle": 45}', '{"extra": 1}'])
def test_bad_options(tmp_path: Path, pdf3: Path, options: str) -> None:
    _, job, form = form_with(tmp_path, "rotate-pdf", [("a.pdf", pdf3)], options)
    with pytest.raises(AppError) as info:
        build_job_record(job, form)
    assert info.value.code == "invalid_options"
    assert info.value.status_code == 422


def test_dispatch_runs_light_job_inline(tmp_path: Path, pdf3: Path) -> None:
    storage, job, form = form_with(tmp_path, "rotate-pdf", [("a.pdf", pdf3)], json.dumps({"angle": 90}))
    record, _ = build_job_record(job, form)
    store = InMemoryJobStore()
    store.save(record)

    async def scenario() -> None:
        dispatcher = JobDispatcher(store, storage)
        dispatcher.dispatch(record)
        await dispatcher.drain()

    asyncio.run(scenario())
    done = store.get(job.job_id)
    assert done is not None and done.state is JobState.DONE
    out = job.output_dir / done.outputs[0].file
    assert [p.rotation for p in PdfReader(out).pages] == [90, 90, 90]


class FakeQueue:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def enqueue(self, func: str, *args: object, **kwargs: object) -> None:
        self.calls.append((func, args))


def test_heavy_jobs_go_to_queue(tmp_path: Path, pdf3: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    storage, job, form = form_with(tmp_path, "rotate-pdf", [("a.pdf", pdf3)])
    record, _ = build_job_record(job, form)
    from app.registry import get_tool

    heavy_tool = get_tool("rotate-pdf").model_copy(update={"heavy": True})
    monkeypatch.setattr("app.services.dispatch.get_tool", lambda slug: heavy_tool)
    queue = FakeQueue()
    JobDispatcher(InMemoryJobStore(), storage, queue).dispatch(record)
    assert queue.calls == [("app.workers.tasks.run_job_task", (job.job_id,))]


def test_passwords_never_stored(tmp_path: Path, pdf3: Path) -> None:
    _, job, form = form_with(tmp_path, "protect-pdf", [("a.pdf", pdf3)], '{"password": "s3cret-pw"}')
    record, secrets = build_job_record(job, form)
    assert secrets == {"password": "s3cret-pw", "owner_password": ""}
    assert "s3cret" not in record.model_dump_json()


def test_tools_with_secrets_are_light() -> None:
    from app.registry import all_tools
    from app.services.jobs import secret_fields

    for tool in all_tools():
        if secret_fields(tool):
            assert not tool.heavy, tool.slug


def test_protect_job_end_to_end_through_runner(tmp_path: Path, pdf3: Path) -> None:
    """Regression: the runner's output check must accept a locked PDF."""
    from pypdf import PdfReader

    from app.services.job_runner import run_job

    storage, job, form = form_with(tmp_path, "protect-pdf", [("a.pdf", pdf3)], '{"password": "pw-1234"}')
    record, secrets = build_job_record(job, form)
    store = InMemoryJobStore()
    store.save(record)
    run_job(job.job_id, store, storage, secrets)
    done = store.get(job.job_id)
    assert done is not None
    assert done.state is JobState.DONE, done.error
    out = job.output_dir / done.outputs[0].file
    reader = PdfReader(out)
    assert reader.is_encrypted and reader.decrypt("pw-1234") != 0
    assert "pw-1234" not in done.model_dump_json()
