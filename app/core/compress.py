"""PDF compression functionality.

Compression pipeline, from best real compression to safest fallback:

1. Ghostscript (``gs``) with a PDFSETTINGS profile.
2. Optional finishing pass with ``qpdf`` (``--linearize`` plus
   ``--object-streams=generate``), applied only when the binary is installed.
3. ``pikepdf`` as a last-resort fallback when Ghostscript is unavailable or
   fails.

Two invariants taken from Stirling-PDF:

* Compressing never grows a file. If the produced candidate is larger than the
  input, it is discarded and the original bytes are returned.
* A target size may be requested. Profiles are then tried from the least to the
  most aggressive one, stopping at the first candidate that reaches the target,
  or at the most aggressive profile when none does.
"""

from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
import subprocess
import shutil
import tempfile
import pikepdf

from .exceptions import (
    CompressionFailed,
    GhostscriptNotAvailable,
)


class CompressionProfile(str, Enum):
    """Compression profiles for Ghostscript.
    
    Maps directly to Ghostscript /screen, /ebook, /printer, /prepress.
    """
    SCREEN = "screen"
    EBOOK = "ebook"
    PRINTER = "printer"
    PREPRESS = "prepress"


GS_PROFILES = {
    CompressionProfile.SCREEN: "/screen",
    CompressionProfile.EBOOK: "/ebook",
    CompressionProfile.PRINTER: "/printer",
    CompressionProfile.PREPRESS: "/prepress",
}

#: Profiles ordered from the least to the most aggressive compression.
#: ``/prepress`` keeps the highest image quality, ``/screen`` the lowest.
PROFILE_AGGRESSIVENESS = (
    CompressionProfile.PREPRESS,
    CompressionProfile.PRINTER,
    CompressionProfile.EBOOK,
    CompressionProfile.SCREEN,
)

GS_TIMEOUT = 60  # seguridad
QPDF_TIMEOUT = 60

#: qpdf returns 3 when a file was written but warnings were reported.
QPDF_WARNING_EXIT_CODE = 3

#: How much tool stderr is kept inside an exception message.
STDERR_TAIL_CHARS = 800


@dataclass
class CompressionResult:
    """Outcome of a compression run.

    Attributes:
        output: Path of the produced file (always holds valid PDF bytes)
        profile: Profile that produced the accepted candidate, or None when the
            original bytes were returned or only the pikepdf fallback ran
        method: ``ghostscript``, ``ghostscript+qpdf``, ``pikepdf`` or ``original``
        original_size: Size of the input in bytes
        output_size: Size of the produced file in bytes
        attempts: Profiles tried, in order
        warnings: Non-fatal messages reported by the tools
    """
    output: Path
    profile: CompressionProfile | None
    method: str
    original_size: int
    output_size: int
    attempts: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _stderr_tail(stderr: str | bytes | None) -> str:
    """Return the tail of a tool's stderr, bounded for exception messages."""
    if not stderr:
        return ""
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    detail = stderr.strip()
    if len(detail) > STDERR_TAIL_CHARS:
        detail = "..." + detail[-STDERR_TAIL_CHARS:]
    return detail


def _failure_message(tool: str, returncode: int, stderr: str | bytes | None) -> str:
    """Build a failure message that keeps the tool's own diagnostics."""
    message = f"{tool} failed with exit code {returncode}"
    detail = _stderr_tail(stderr)
    if detail:
        message = f"{message}: {detail}"
    return message


def _execute(
    cmd: list[str],
    tool: str,
    timeout: int,
) -> subprocess.CompletedProcess:
    """Run a command, capturing stdout and stderr.

    A non-zero exit code is returned to the caller instead of raised, because
    some tools report success with warnings through the exit code.

    Raises:
        CompressionFailed: If the tool times out or cannot be started
    """
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        detail = _stderr_tail(e.stderr)
        message = f"{tool} timed out after {timeout}s"
        raise CompressionFailed(f"{message}: {detail}" if detail else message) from e
    except OSError as e:
        raise CompressionFailed(f"{tool} could not be executed: {e}") from e


def _check_ghostscript() -> None:
    """Check if Ghostscript binary is available.
    
    Raises:
        GhostscriptNotAvailable: If Ghostscript is not found
    """
    if shutil.which("gs") is None:
        raise GhostscriptNotAvailable("Ghostscript binary not found")


def _compress_with_ghostscript(
    input_pdf: Path,
    output_pdf: Path,
    profile: CompressionProfile,
) -> None:
    """Compress PDF using Ghostscript CLI.

    Ghostscript runs without ``-dQUIET`` so its diagnostics reach stderr and can
    be reported when the run fails.
    
    Args:
        input_pdf: Path to input PDF
        output_pdf: Path to output compressed PDF
        profile: Compression profile to use
        
    Raises:
        CompressionFailed: If Ghostscript fails; the message carries its stderr
    """
    cmd = [
        "gs",
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS={GS_PROFILES[profile]}",
        "-dNOPAUSE",
        "-dBATCH",
        f"-sOutputFile={output_pdf}",
        str(input_pdf),
    ]

    process = _execute(cmd, "Ghostscript", GS_TIMEOUT)

    if process.returncode != 0:
        raise CompressionFailed(
            _failure_message("Ghostscript", process.returncode, process.stderr)
        )

    if not output_pdf.exists() or output_pdf.stat().st_size == 0:
        detail = _stderr_tail(process.stderr)
        message = "Ghostscript produced no output"
        raise CompressionFailed(f"{message}: {detail}" if detail else message)


def _compress_with_pikepdf(
    input_pdf: Path,
    output_pdf: Path,
) -> None:
    """Compress PDF using pikepdf.
    
    Args:
        input_pdf: Path to input PDF
        output_pdf: Path to output compressed PDF
        
    Raises:
        CompressionFailed: If pikepdf fails
    """
    try:
        with pikepdf.open(input_pdf) as pdf:
            pdf.save(
                output_pdf,
                optimize_content=True,
                compress_streams=True,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
            )
    except Exception as e:
        raise CompressionFailed("pikepdf compression failed") from e


def _finish_with_qpdf(source: Path, destination: Path) -> tuple[bool, list[str]]:
    """Linearize and rebuild object streams with qpdf.

    qpdf is an optional finishing pass: a failure here never invalidates the
    already produced candidate, it is only reported as a warning.

    Args:
        source: Candidate PDF produced by a previous step
        destination: Path for the finished PDF

    Returns:
        ``(applied, warnings)`` where ``applied`` states whether ``destination``
        holds a usable file
    """
    cmd = [
        "qpdf",
        "--linearize",
        "--object-streams=generate",
        str(source),
        str(destination),
    ]

    try:
        process = _execute(cmd, "qpdf", QPDF_TIMEOUT)
    except CompressionFailed as e:
        return False, [str(e)]

    warnings: list[str] = []
    if process.returncode == QPDF_WARNING_EXIT_CODE:
        warnings.append(
            f"qpdf reported warnings (exit code {QPDF_WARNING_EXIT_CODE})"
        )

    produced = destination.exists() and destination.stat().st_size > 0

    if process.returncode not in (0, QPDF_WARNING_EXIT_CODE):
        warnings.append(
            _failure_message("qpdf", process.returncode, process.stderr)
        )
        if destination.exists():
            destination.unlink()
        return False, warnings

    if not produced:
        detail = _stderr_tail(process.stderr)
        message = "qpdf produced no output"
        warnings.append(f"{message}: {detail}" if detail else message)
        return False, warnings

    if process.returncode == QPDF_WARNING_EXIT_CODE:
        detail = _stderr_tail(process.stderr)
        if detail:
            warnings.append(detail)

    return True, warnings


def _profile_sequence(
    profile: CompressionProfile,
    target_size: int | None,
) -> tuple[CompressionProfile, ...]:
    """Profiles to try, in order.

    Without a target size only the requested profile runs. With a target size
    the run starts at the requested profile (the caller's quality floor) and
    walks towards the most aggressive one, cutting at ``SCREEN``.
    """
    if target_size is None:
        return (profile,)

    start = PROFILE_AGGRESSIVENESS.index(profile)
    return PROFILE_AGGRESSIVENESS[start:]


def _materialize(source: Path, destination: Path) -> None:
    """Make ``destination`` hold the bytes of ``source``."""
    if source.resolve() == destination.resolve():
        return
    shutil.copyfile(source, destination)


def compress_pdf(
    input_pdf: Path,
    output_pdf: Path,
    profile: CompressionProfile = CompressionProfile.EBOOK,
    *,
    target_size: int | None = None,
) -> CompressionResult:
    """Compress a PDF, never producing a file larger than the input.
    
    This function automatically chooses the best compression strategy:
    1. Ghostscript (CLI) - best real compression
    2. qpdf finishing pass, when the binary is installed
    3. pikepdf - reliable fallback
    
    Args:
        input_pdf: Path to input PDF file
        output_pdf: Path where compressed PDF will be saved
        profile: Compression profile (default: EBOOK)
        target_size: Optional target size in bytes. When given, profiles are
            tried from the least to the most aggressive one and the loop cuts at
            the most aggressive profile if the target is never reached.
        
    Returns:
        CompressionResult describing what was produced

    Raises:
        FileNotFoundError: If input PDF does not exist
        CompressionFailed: If all compression methods fail
    """
    input_pdf = Path(input_pdf)
    output_pdf = Path(output_pdf)

    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_pdf}")

    original_size = input_pdf.stat().st_size
    attempts: list[str] = []
    warnings: list[str] = []

    with tempfile.TemporaryDirectory(prefix="pdfutils-compress-") as workspace:
        workspace_path = Path(workspace)
        accepted: tuple[CompressionProfile | None, Path] | None = None
        method = "ghostscript"
        ghostscript_error: CompressionFailed | None = None

        try:
            _check_ghostscript()
        except GhostscriptNotAvailable:
            pass
        else:
            for candidate_profile in _profile_sequence(profile, target_size):
                attempts.append(candidate_profile.value)
                candidate = workspace_path / f"gs-{candidate_profile.value}.pdf"
                try:
                    _compress_with_ghostscript(input_pdf, candidate, candidate_profile)
                except CompressionFailed as e:
                    # Keep the diagnostics; the fallback may still fail too.
                    ghostscript_error = e
                    break

                accepted = (candidate_profile, candidate)

                if target_size is not None and candidate.stat().st_size <= target_size:
                    break

        if accepted is None:
            fallback = workspace_path / "pikepdf.pdf"
            try:
                _compress_with_pikepdf(input_pdf, fallback)
            except CompressionFailed as fallback_error:
                if ghostscript_error is not None:
                    raise CompressionFailed(
                        f"{ghostscript_error} (pikepdf fallback also failed: "
                        f"{fallback_error})"
                    ) from fallback_error
                raise
            accepted = (None, fallback)
            method = "pikepdf"

        chosen_profile, chosen_path = accepted

        # Optional finishing pass. Skipped without qpdf, and discarded when it
        # would produce a larger file than the candidate it started from.
        if shutil.which("qpdf") is not None:
            finished = workspace_path / "qpdf.pdf"
            applied, qpdf_warnings = _finish_with_qpdf(chosen_path, finished)
            warnings.extend(qpdf_warnings)
            if applied and finished.stat().st_size <= chosen_path.stat().st_size:
                chosen_path = finished
                method = f"{method}+qpdf"

        produced_size = chosen_path.stat().st_size

        # Invariant: compressing never grows a file.
        if produced_size > original_size:
            _materialize(input_pdf, output_pdf)
            warnings.append(
                "compressed candidate was larger than the input "
                f"({produced_size} > {original_size} bytes); original kept"
            )
            return CompressionResult(
                output=output_pdf,
                profile=None,
                method="original",
                original_size=original_size,
                output_size=original_size,
                attempts=attempts,
                warnings=warnings,
            )

        _materialize(chosen_path, output_pdf)

        return CompressionResult(
            output=output_pdf,
            profile=chosen_profile,
            method=method,
            original_size=original_size,
            output_size=produced_size,
            attempts=attempts,
            warnings=warnings,
        )
