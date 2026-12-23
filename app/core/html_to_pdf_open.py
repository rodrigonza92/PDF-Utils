"""HTML to PDF through the LibreOffice processor already used by the Office routes.

LibreOffice lays an HTML document out with its print stylesheet: it honours the CSS a
document declares, embeds the fonts it uses, and writes a real PDF. It is not a browser
engine, so CSS media queries and screen layout are not evaluated — the route rejects the
values it cannot honour instead of returning a document that silently ignores them.

The conversion runs in a thread-free subprocess with ``HOME`` pointing at a writable
directory, which is what keeps it working inside the read-only container.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from .html_sanitize import sanitize_html_for_offline_render
from .office_to_pdf.libreoffice import LibreOfficeProcessor


class HTMLToPDFError(Exception):
    """Raised when LibreOffice cannot render the HTML."""


async def html_to_pdf(input_path: Path, output_path: Path) -> None:
    """Render ``input_path`` (HTML) into ``output_path`` (PDF).

    Remote-resource URLs are neutralized before handing the file to
    LibreOffice. The sanitized copy stays in the input's directory so local
    relative resources keep resolving from the same base.

    Args:
        input_path: Uploaded HTML file.
        output_path: Destination PDF, same stem as the source.

    Raises:
        HTMLToPDFError: If LibreOffice is missing or the conversion fails.
    """
    render_path = input_path
    temp_path: Path | None = None
    try:
        raw = input_path.read_bytes()
        original_html = raw.decode("utf-8", errors="surrogateescape")
        sanitized_html = sanitize_html_for_offline_render(original_html)
        if sanitized_html != original_html:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=input_path.parent,
                prefix=f".{input_path.stem}.offline.",
                suffix=".html",
                delete=False,
            ) as handle:
                handle.write(sanitized_html.encode("utf-8", errors="surrogateescape"))
                temp_path = Path(handle.name)
            render_path = temp_path

        processor = LibreOfficeProcessor()
        await processor.convert_to_pdf(render_path, output_path)
    except Exception as exc:
        raise HTMLToPDFError(f"LibreOffice could not render the HTML: {exc}") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise HTMLToPDFError("LibreOffice wrote no PDF for this HTML")
