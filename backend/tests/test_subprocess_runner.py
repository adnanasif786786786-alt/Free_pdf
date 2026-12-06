from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.security.subprocess_runner import (
    BinaryFailedError,
    BinaryNotFoundError,
    BinaryTimeoutError,
    ErrorHint,
    run_binary,
)

PY = sys.executable


def test_success_captures_stdout_and_uses_workdir(tmp_path: Path) -> None:
    result = run_binary(
        [PY, "-c", "import os; print(os.getcwd())"], workdir=tmp_path, timeout_seconds=10
    )
    assert result.returncode == 0
    assert Path(result.stdout.strip()).resolve() == tmp_path.resolve()


def test_environment_is_minimal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FREE_PDF_SECRET", "do-not-leak")
    result = run_binary(
        [PY, "-c", "import os; print(os.environ.get('FREE_PDF_SECRET', 'absent'))"],
        workdir=tmp_path,
        timeout_seconds=10,
    )
    assert result.stdout.strip() == "absent"


def test_shell_metacharacters_are_not_interpreted(tmp_path: Path) -> None:
    marker = tmp_path / "pwned"
    result = run_binary(
        [PY, "-c", "import sys; print(sys.argv[1])", f"x; touch {marker}"],
        workdir=tmp_path,
        timeout_seconds=10,
    )
    assert result.stdout.strip() == f"x; touch {marker}"
    assert not marker.exists()


def test_rejects_string_command(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        run_binary("echo hi", workdir=tmp_path, timeout_seconds=5)
    with pytest.raises(TypeError):
        run_binary([], workdir=tmp_path, timeout_seconds=5)


def test_rejects_missing_workdir(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        run_binary([PY, "-c", "pass"], workdir=tmp_path / "missing", timeout_seconds=5)


def test_missing_binary_gives_clear_error(tmp_path: Path) -> None:
    with pytest.raises(BinaryNotFoundError) as info:
        run_binary(["definitely-not-installed-xyz"], workdir=tmp_path, timeout_seconds=5)
    assert info.value.status_code == 503
    assert "not installed" in info.value.message


def test_failure_maps_stderr_hint(tmp_path: Path) -> None:
    script = "import sys; sys.stderr.write('ERROR: file is encrypted\\n'); sys.exit(2)"
    with pytest.raises(BinaryFailedError) as info:
        run_binary(
            [PY, "-c", script],
            workdir=tmp_path,
            timeout_seconds=10,
            error_hints=[ErrorHint("ENCRYPTED", "This PDF is password protected.")],
        )
    assert info.value.message == "This PDF is password protected."


def test_failure_without_hint_has_generic_message_and_no_stderr(tmp_path: Path) -> None:
    script = "import sys; sys.stderr.write('Traceback secret path /etc/x'); sys.exit(1)"
    with pytest.raises(BinaryFailedError) as info:
        run_binary([PY, "-c", script], workdir=tmp_path, timeout_seconds=10)
    assert "Traceback" not in info.value.message
    assert "/etc/x" not in info.value.message


def _process_alive(pid: int) -> bool:
    """True while ``pid`` is still running; a killed-but-unreaped child counts as gone."""
    if sys.platform == "win32":
        # os.kill(pid, 0) never raises here, so ask Windows for the process list.
        tasklist = shutil.which("tasklist") or "tasklist"
        listing = subprocess.run(
            [tasklist, "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        )
        return str(pid) in listing.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A killed child may linger as a zombie until reaped by init.
    stat = Path(f"/proc/{pid}/stat")
    return not (stat.exists() and stat.read_text(encoding="utf-8").split()[2] == "Z")


def test_timeout_kills_whole_process_group(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    # Parent spawns a long-running child, records its PID, then sleeps.
    script = (
        "import subprocess, sys, time;"
        "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
        f"open({str(pid_file)!r}, 'w').write(str(c.pid));"
        "time.sleep(60)"
    )
    started = time.monotonic()
    with pytest.raises(BinaryTimeoutError):
        run_binary([PY, "-c", script], workdir=tmp_path, timeout_seconds=1.5)
    assert time.monotonic() - started < 10

    child_pid = int(pid_file.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if not _process_alive(child_pid):
            break
        time.sleep(0.1)
    else:
        pytest.fail("child process survived the timeout")


@pytest.mark.skipif(__import__("shutil").which("prlimit") is None, reason="untested - needs prlimit")
def test_memory_cap_stops_runaway_binary(tmp_path: Path) -> None:
    hog = "x = bytearray(1024 * 1024 * 1024); print('allocated')"  # 1 GB
    with pytest.raises(BinaryFailedError):
        run_binary([PY, "-c", hog], workdir=tmp_path, timeout_seconds=20, memory_mb=256)
    ok = run_binary([PY, "-c", "x = bytearray(10 * 1024 * 1024); print('fine')"], workdir=tmp_path, timeout_seconds=20, memory_mb=512)
    assert ok.stdout.strip() == "fine"


def test_no_shell_anywhere_in_app() -> None:
    """Audit: external programs only run through run_binary (argument lists, no shell)."""
    import re

    app_dir = Path(__file__).resolve().parents[1] / "app"
    offenders = []
    for path in app_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if re.search(r"shell\s*=\s*True|os\.system\(|os\.popen\(", text.replace("``shell=True``", "")):
            offenders.append(path.name)
        if "subprocess." in text and path.name not in {"subprocess_runner.py", "ocr_languages.py"}:
            offenders.append(path.name)
    assert offenders == []
