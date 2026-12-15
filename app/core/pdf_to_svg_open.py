"""PDF to SVG export built on PyMuPDF.

SVG holds one drawing surface, so a multi-page PDF becomes a single SVG where every
page is a nested ``<svg>`` viewport stacked vertically, in page order. A one-page PDF
is written unchanged.
"""

from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from .exceptions import UnprocessableInputError


class PDFToSVGError(Exception):
    """Raised when the PDF cannot be exported as SVG."""


_DIMS = re.compile(r'\b(width|height)="([\d.]+)(?:pt)?"')


def _page_size(svg: str) -> tuple[float, float]:
    """Return the (width, height) in points declared by a PyMuPDF SVG document."""
    found = {name: float(value) for name, value in _DIMS.findall(svg[:400])}
    return found.get("width", 0.0), found.get("height", 0.0)


def _stack(svgs: list[str]) -> str:
    """Embed each page SVG as a nested viewport, top to bottom."""
    sizes = [_page_size(svg) for svg in svgs]
    width = max((w for w, _ in sizes), default=0.0)
    height = sum(h for _, h in sizes)

    offset = 0.0
    nested = []
    for svg, (page_width, page_height) in zip(svgs, sizes):
        # Give each page its place in the parent coordinate system.
        placed = svg.replace(
            "<svg ",
            f'<svg x="0" y="{offset:g}" width="{page_width:g}" height="{page_height:g}" ',
            1,
        )
        nested.append(placed)
        offset += page_height

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}pt" '
        f'height="{height:g}pt" viewBox="0 0 {width:g} {height:g}">\n'
        + "\n".join(nested)
        + "\n</svg>\n"
    )


def pdf_to_svg(input_path: Path, output_path: Path) -> None:
    """Write ``input_path`` as SVG into ``output_path``, pages stacked vertically."""
    try:
        document = pymupdf.open(input_path)
    except Exception as exc:
        raise UnprocessableInputError(f"cannot open the PDF: {exc}") from exc

    with document:
        if document.needs_pass:
            raise UnprocessableInputError(
                "the PDF is password-protected; unlock it first with /unlock/"
            )
        svgs = [page.get_svg_image() for page in document]

    if not svgs:
        raise UnprocessableInputError("the PDF has no pages")

    output_path.write_text(svgs[0] if len(svgs) == 1 else _stack(svgs), encoding="utf-8")
