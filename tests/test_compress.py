"""Tests for the compression pipeline in ``app/core/compress.py``.

The real Ghostscript tests use ``tests/fixtures/sample.pdf``: three pages with
uncompressed streams, so a real compression run has something to shrink.
"""

from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pikepdf
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core import compress as compress_module
from app.core.compress import CompressionProfile, compress_pdf
from app.core.exceptions import CompressionFailed

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "sample.pdf"
REQUIRES_GS = pytest.mark.skipif(
    shutil.which("gs") is None, reason="ghostscript is not installed"
)


def _page_count(path: Path) -> int:
    with pikepdf.open(path) as pdf:
        return len(pdf.pages)


def _gs_output_path(cmd: list[str]) -> Path:
    """Extract the -sOutputFile= target from a Ghostscript command line."""
    for argument in cmd:
        if argument.startswith("-sOutputFile="):
            return Path(argument.split("=", 1)[1])
    raise AssertionError(f"no -sOutputFile in command: {cmd}")


def _install_fake_tools(monkeypatch, run, *, gs: bool = True, qpdf: bool = False) -> None:
    """Replace the process runner and the binary lookup used by the module."""
    monkeypatch.setattr(
        compress_module,
        "subprocess",
        SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired),
    )
    available = {"gs": gs, "qpdf": qpdf}
    monkeypatch.setattr(
        compress_module.shutil,
        "which",
        lambda name: f"/usr/bin/{name}" if available.get(name) else None,
    )


@REQUIRES_GS
def test_compression_never_grows_output_and_keeps_pages(tmp_path: Path) -> None:
    output = tmp_path / "compressed.pdf"

    result = compress_pdf(FIXTURE, output, CompressionProfile.EBOOK)

    assert output.exists()
    assert result.output_size <= result.original_size
    assert output.stat().st_size <= FIXTURE.stat().st_size
    assert _page_count(output) == _page_count(FIXTURE)
    assert result.method in {"ghostscript", "ghostscript+qpdf"}


def test_larger_output_is_discarded_and_original_returned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "input.pdf"
    shutil.copyfile(FIXTURE, source)
    output = tmp_path / "compressed.pdf"
    original_size = source.stat().st_size

    def run(cmd, **kwargs):
        # Ghostscript "succeeds" but writes a file larger than the input.
        _gs_output_path(cmd).write_bytes(b"x" * (original_size + 4096))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    _install_fake_tools(monkeypatch, run, gs=True, qpdf=False)

    result = compress_pdf(source, output, CompressionProfile.EBOOK)

    assert result.method == "original"
    assert result.profile is None
    assert result.output_size == original_size
    assert output.read_bytes() == source.read_bytes()
    assert any("larger than the input" in warning for warning in result.warnings)


def test_ghostscript_stderr_reaches_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4\nthis is not a real pdf\n")
    output = tmp_path / "out.pdf"

    def run(cmd, **kwargs):
        assert cmd[0] == "gs", f"unexpected tool: {cmd[0]}"
        return subprocess.CompletedProcess(
            cmd,
            1,
            "",
            "GPL Ghostscript: **** Error: invalidfont\n"
            "**** File has an invalid structure",
        )

    _install_fake_tools(monkeypatch, run, gs=True, qpdf=False)

    with pytest.raises(CompressionFailed) as excinfo:
        compress_pdf(broken, output, CompressionProfile.EBOOK)

    message = str(excinfo.value)
    assert "exit code 1" in message
    assert "invalidfont" in message
    assert "pikepdf fallback also failed" in message


def test_qpdf_exit_code_3_is_success_with_warnings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "input.pdf"
    shutil.copyfile(FIXTURE, source)
    output = tmp_path / "out.pdf"
    qpdf_commands: list[list[str]] = []

    def run(cmd, **kwargs):
        if cmd[0] == "gs":
            _gs_output_path(cmd).write_bytes(b"candidate-bytes")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[0] == "qpdf":
            qpdf_commands.append(cmd)
            Path(cmd[-1]).write_bytes(b"smaller")
            return subprocess.CompletedProcess(
                cmd,
                3,
                "",
                "qpdf: operation succeeded with warnings; some object streams",
            )
        raise AssertionError(f"unexpected tool: {cmd[0]}")

    _install_fake_tools(monkeypatch, run, gs=True, qpdf=True)

    result = compress_pdf(source, output, CompressionProfile.EBOOK)

    assert result.method == "ghostscript+qpdf"
    assert output.read_bytes() == b"smaller"
    assert len(qpdf_commands) == 1
    assert "--linearize" in qpdf_commands[0]
    assert "--object-streams=generate" in qpdf_commands[0]
    assert result.warnings
    assert any("exit code 3" in warning for warning in result.warnings)


@REQUIRES_GS
def test_qpdf_is_skipped_when_not_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        compress_module.shutil,
        "which",
        lambda name: "/usr/bin/gs" if name == "gs" else None,
    )
    output = tmp_path / "out.pdf"

    result = compress_pdf(FIXTURE, output, CompressionProfile.SCREEN)

    assert "qpdf" not in result.method
    assert result.output_size <= result.original_size


def _install_size_faking_ghostscript(
    monkeypatch: pytest.MonkeyPatch, original_size: int, seen: list[str]
) -> None:
    ratios = {
        CompressionProfile.PREPRESS: 0.8,
        CompressionProfile.PRINTER: 0.5,
        CompressionProfile.EBOOK: 0.2,
        CompressionProfile.SCREEN: 0.05,
    }

    def fake_ghostscript(input_pdf, output_pdf, profile):
        seen.append(profile.value)
        Path(output_pdf).write_bytes(b"x" * int(original_size * ratios[profile]))

    monkeypatch.setattr(
        compress_module, "_compress_with_ghostscript", fake_ghostscript
    )
    monkeypatch.setattr(compress_module, "_check_ghostscript", lambda: None)
    monkeypatch.setattr(compress_module.shutil, "which", lambda name: None)


def test_target_size_iterates_profiles_until_reached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "input.pdf"
    shutil.copyfile(FIXTURE, source)
    original_size = source.stat().st_size
    output = tmp_path / "out.pdf"
    seen: list[str] = []
    _install_size_faking_ghostscript(monkeypatch, original_size, seen)

    result = compress_pdf(
        source,
        output,
        CompressionProfile.PREPRESS,
        target_size=int(original_size * 0.45),
    )

    assert seen == ["prepress", "printer", "ebook"]
    assert result.attempts == ["prepress", "printer", "ebook"]
    assert result.profile is CompressionProfile.EBOOK
    assert result.output_size < original_size


def test_unreachable_target_stops_at_most_aggressive_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "input.pdf"
    shutil.copyfile(FIXTURE, source)
    original_size = source.stat().st_size
    output = tmp_path / "out.pdf"
    seen: list[str] = []
    _install_size_faking_ghostscript(monkeypatch, original_size, seen)

    result = compress_pdf(
        source, output, CompressionProfile.PREPRESS, target_size=1
    )

    assert seen == ["prepress", "printer", "ebook", "screen"]
    assert result.attempts == ["prepress", "printer", "ebook", "screen"]
    assert result.profile is CompressionProfile.SCREEN
    assert result.output_size < original_size
