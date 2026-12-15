"""OCR: give a scanned PDF a text layer.

The page keeps its image -- what the user sees does not change -- and gains an
invisible text layer underneath, so the document can be searched, copied, and
then converted to Word, Excel or plain text like any other PDF.

The work is done by OCRmyPDF, which drives Tesseract for the recognition and
Ghostscript for the final PDF. Both are in the image; this module only decides
what deserves to be attempted and what the caller should be told.
"""

import subprocess
from pathlib import Path

import pymupdf

from .exceptions import PDFProcessingError, UnprocessableInputError

# A page takes one to three seconds. The cap keeps a single request from
# occupying the service for half an hour.
MAX_PAGES = 100

# Longer than any legitimate job at the cap; protects against a hang inside
# Tesseract, which does happen with damaged scans.
TIMEOUT_SECONDS = 900


class OCRError(PDFProcessingError):
    """The environment could not run OCR: the server's problem, not the file's."""


def _page_count_y_texto(input_path: Path) -> tuple[int, list[str]]:
    """Page count and the text each page already carries."""
    with pymupdf.open(str(input_path)) as documento:
        if documento.needs_pass:
            raise UnprocessableInputError(
                "the PDF is password-protected; unlock it first with /unlock/"
            )
        if documento.page_count == 0:
            raise UnprocessableInputError("the PDF has no pages")
        return documento.page_count, [pagina.get_text().strip() for pagina in documento]


def ocr_pdf(
    input_path: Path,
    output_path: Path,
    language: str = "spa+eng",
    max_pages: int = MAX_PAGES,
) -> None:
    """Write `output_path`: `input_path` with an OCR text layer.

    Raises UnprocessableInputError when the file itself is the reason nothing
    can be recognised, and OCRError when the server could not do its part.
    """
    paginas, textos = _page_count_y_texto(input_path)

    if paginas > max_pages:
        raise UnprocessableInputError(
            f"the PDF has {paginas} pages; OCR is limited to {max_pages} per request"
        )

    # Nothing to gain: every page already has text. Saying so beats spending a
    # minute and returning a copy the user cannot tell apart from the original.
    if all(textos):
        raise UnprocessableInputError(
            "every page already has text; this PDF does not need OCR"
        )

    comando = [
        "ocrmypdf",
        # Pages that already carry text are left as they are; only the image
        # pages get recognised. A mixed document keeps its digital pages intact.
        "--skip-text",
        "--language",
        language,
        # PDF/A when the input allows it, plain PDF when it does not: `auto`
        # attempts the archive profile and falls back without failing. A company
        # that keeps signed contracts wants the archive profile, and gets it at
        # no extra cost or risk.
        "--output-type",
        "auto",
        str(input_path),
        str(output_path),
    ]

    try:
        proceso = subprocess.run(
            comando,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except FileNotFoundError as error:
        raise OCRError("ocrmypdf is not installed in the container") from error
    except subprocess.TimeoutExpired as error:
        raise OCRError(
            f"OCR took longer than {TIMEOUT_SECONDS} seconds and was stopped"
        ) from error

    if proceso.returncode != 0:
        ultima = (proceso.stderr or "").strip().splitlines()
        detalle = ultima[-1] if ultima else f"ocrmypdf exited with {proceso.returncode}"
        # 3: the input is not a usable PDF; 6: it is encrypted. Both are the
        # file's fault. Anything else is ours.
        if proceso.returncode in (3, 6):
            raise UnprocessableInputError(f"the PDF could not be read: {detalle}")
        raise OCRError(f"OCR failed: {detalle}")

    # A blank page is a valid PDF, and Tesseract finds nothing on it. Returning
    # a file identical to the input would look like success and be a lie.
    _, despues = _page_count_y_texto(output_path)
    if not any(despues):
        raise UnprocessableInputError(
            "no text was recognised: the scan has no legible text"
        )
