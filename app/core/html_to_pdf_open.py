"""HTML to PDF through the LibreOffice processor already used by the Office routes.

LibreOffice lays an HTML document out with its print stylesheet: it honours the CSS a
document declares, embeds the fonts it uses, and writes a real PDF. It is not a browser
engine, so CSS media queries and screen layout are not evaluated — the route rejects the
values it cannot honour instead of returning a document that silently ignores them.

The conversion runs in a thread-free subprocess with ``HOME`` pointing at a writable
directory, which is what keeps it working inside the read-only container.
"""

from __future__ import annotations

from pathlib import Path

from .office_to_pdf.libreoffice import LibreOfficeProcessor


class HTMLToPDFError(Exception):
    """Raised when LibreOffice cannot render the HTML."""


async def html_to_pdf(input_path: Path, output_path: Path) -> None:
    """Render ``input_path`` (HTML) into ``output_path`` (PDF).

    Args:
        input_path: Uploaded HTML file.
        output_path: Destination PDF, same stem as the source.

    Raises:
        HTMLToPDFError: If LibreOffice is missing or the conversion fails.
    """
    try:
        processor = LibreOfficeProcessor()
        await processor.convert_to_pdf(input_path, output_path)
    except Exception as exc:
        raise HTMLToPDFError(f"LibreOffice could not render the HTML: {exc}") from exc

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise HTMLToPDFError("LibreOffice wrote no PDF for this HTML")
