"""PDF to plain text extraction built on PyMuPDF.

Text is taken in reading order per page and pages are joined with a blank line.
No page markers are invented: the output is the document's own text.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from .exceptions import UnprocessableInputError


def pdf_to_text(input_path: Path, output_path: Path) -> None:
    """Write the text of every page of ``input_path`` into ``output_path``.

    Args:
        input_path: Source PDF.
        output_path: Destination ``.txt`` file.

    Raises:
        UnprocessableInputError: If the document is unreadable, encrypted or holds
            no extractable text: all of it travels with the uploaded file.
    """
    try:
        document = pymupdf.open(input_path)
    except Exception as exc:
        raise UnprocessableInputError(f"cannot open the PDF: {exc}") from exc

    with document:
        if document.needs_pass:
            raise UnprocessableInputError(
                "the PDF is password-protected; unlock it first with /unlock/"
            )

        pages = [page.get_text("text").rstrip() for page in document]

    if not any(pages):
        raise UnprocessableInputError(
            "the PDF has no extractable text; it is probably a scan, so it needs OCR"
        )

    output_path.write_text("\n\n".join(pages) + "\n", encoding="utf-8")
