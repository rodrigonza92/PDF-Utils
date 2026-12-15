"""Plain text to PDF, built on PyMuPDF.

Text is laid out line by line with a fixed width so pagination is deterministic: no
layout engine, no fonts fetched from the network, and wrapping that matches what a
reader expects when pasting notes into a converter.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pymupdf

from .exceptions import UnprocessableInputError


class TextToPDFError(Exception):
    """Raised when the text cannot be rendered."""


A4 = (595.0, 842.0)
MARGIN = 56.0
FONT_SIZE = 11.0
LINE_HEIGHT = 16.0
CHARS_PER_LINE = 88


def _wrap(text: str) -> list[str]:
    """Wrap every source line to the page width, keeping blank lines."""
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not raw.strip():
            lines.append("")
            continue
        lines.extend(textwrap.wrap(raw, CHARS_PER_LINE, break_long_words=True) or [""])
    return lines


def text_to_pdf(text: str, output_path: Path) -> None:
    """Render ``text`` into ``output_path`` as an A4 PDF.

    Args:
        text: The content to render.
        output_path: Destination ``.pdf`` file.

    Raises:
        UnprocessableInputError: If the text carries nothing to render.
        TextToPDFError: If the PDF cannot be written.
    """
    if not text or not text.strip():
        raise UnprocessableInputError("the text is empty")

    lines = _wrap(text)
    usable = A4[1] - 2 * MARGIN
    per_page = max(1, int(usable // LINE_HEIGHT))

    try:
        document = pymupdf.open()
        for start in range(0, len(lines), per_page):
            page = document.new_page(width=A4[0], height=A4[1])
            for offset, line in enumerate(lines[start : start + per_page]):
                if not line:
                    continue
                page.insert_text(
                    (MARGIN, MARGIN + FONT_SIZE + offset * LINE_HEIGHT),
                    line,
                    fontsize=FONT_SIZE,
                    fontname="helv",
                )

        document.save(output_path)
        document.close()
    except Exception as exc:  # the environment, never the text
        raise TextToPDFError(f"cannot write the PDF: {exc}") from exc
