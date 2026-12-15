"""PDF to HTML export built on PyMuPDF.

Each page becomes a ``<section>`` holding PyMuPDF's own XHTML extraction, so the output
keeps paragraph structure and characters instead of a single text blob.

The response is one self-contained file, so ``embed_images`` decides between embedding
each raster image as a data URI and leaving it out. It never emits a reference to a file
the client does not receive.
"""

from __future__ import annotations

import base64
from html import escape
from pathlib import Path

import pymupdf

from .exceptions import UnprocessableInputError


class PDFToHTMLError(Exception):
    """Raised when the PDF cannot be exported as HTML."""


_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ font-family: sans-serif; margin: 2rem auto; max-width: 50rem; }}
  section.pagina {{ border-bottom: 1px solid #ddd; padding-bottom: 1.5rem; margin-bottom: 1.5rem; }}
  section.pagina:last-child {{ border-bottom: none; }}
  figure {{ margin: 1rem 0; }}
  figure img {{ max-width: 100%; height: auto; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""

_RASTER = {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg"}


def _images_of(document: pymupdf.Document, page: pymupdf.Page) -> str:
    """Return ``<figure>`` markup with each raster image of the page embedded."""
    figures = []
    for entry in page.get_images(full=True):
        xref = entry[0]
        try:
            extracted = document.extract_image(xref)
        except Exception:  # pragma: no cover - damaged image stream
            continue

        image, extension = extracted.get("image"), extracted.get("ext", "")
        mime = _RASTER.get(extension)
        if image is None or mime is None:
            try:
                pixmap = pymupdf.Pixmap(document, xref)
                if pixmap.n > 3:  # drop the alpha channel browsers render badly
                    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
                image, mime = pixmap.tobytes("png"), "image/png"
            except Exception:  # pragma: no cover - unsupported colour space
                continue

        encoded = base64.b64encode(image).decode("ascii")
        figures.append(f'<figure><img src="data:{mime};base64,{encoded}" alt=""></figure>')

    return "\n".join(figures)


def pdf_to_html(input_path: Path, output_path: Path, embed_images: bool = True) -> None:
    """Write ``input_path`` as HTML into ``output_path``, one section per page."""
    try:
        document = pymupdf.open(input_path)
    except Exception as exc:
        raise UnprocessableInputError(f"cannot open the PDF: {exc}") from exc

    with document:
        if document.needs_pass:
            raise UnprocessableInputError(
                "the PDF is password-protected; unlock it first with /unlock/"
            )

        sections = []
        for number, page in enumerate(document, start=1):
            body = page.get_text("xhtml")
            if embed_images:
                figures = _images_of(document, page)
                if figures:
                    body = f"{body}\n{figures}"
            sections.append(
                f'<section class="pagina" data-pagina="{number}">\n{body}\n</section>'
            )

    if not sections:
        raise UnprocessableInputError("the PDF has no pages")

    output_path.write_text(
        _TEMPLATE.format(title=escape(input_path.stem), body="\n".join(sections)),
        encoding="utf-8",
    )
