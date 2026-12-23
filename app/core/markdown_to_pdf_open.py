"""Markdown to PDF: render the Markdown to HTML, then let LibreOffice paginate it.

Two steps, both already in the image: the ``markdown`` package turns the source into
HTML with the extensions a work document needs (tables, fenced code, lists), and the
LibreOffice processor writes the PDF. Rendering Markdown straight to PDF would mean
reimplementing pagination, which is the part that is hard to get right.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

import markdown

from .exceptions import UnprocessableInputError
from .html_sanitize import sanitize_html_for_offline_render
from .office_to_pdf.libreoffice import LibreOfficeProcessor


class MarkdownToPDFError(Exception):
    """Raised when the Markdown cannot be rendered."""


_EXTENSIONS = ["tables", "fenced_code", "sane_lists", "nl2br"]

_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ font-family: sans-serif; font-size: 11pt; line-height: 1.45; }}
  h1, h2, h3 {{ line-height: 1.2; }}
  table {{ border-collapse: collapse; }}
  th, td {{ border: 1px solid #999; padding: 4px 8px; }}
  pre {{ background: #f4f4f4; padding: 8px; white-space: pre-wrap; }}
  code {{ font-family: monospace; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


async def markdown_to_pdf(input_path: Path, output_path: Path, workspace: Path) -> None:
    """Convert the Markdown in ``input_path`` into ``output_path`` as PDF.

    Args:
        input_path: Uploaded ``.md`` file.
        output_path: Destination PDF.
        workspace: Per-request directory where the intermediate HTML is written.

    Raises:
        UnprocessableInputError: If the file is not UTF-8 or holds no Markdown.
        MarkdownToPDFError: If LibreOffice is missing or writes no PDF.
    """
    try:
        source = input_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise UnprocessableInputError(
            "the Markdown file is not UTF-8; save it as UTF-8 and upload it again"
        ) from exc

    if not source.strip():
        raise UnprocessableInputError("the Markdown file is empty")

    body = markdown.markdown(source, extensions=_EXTENSIONS)
    html_path = workspace / f"{input_path.stem}.html"
    rendered_html = _TEMPLATE.format(title=escape(input_path.stem), body=body)
    html_path.write_text(
        sanitize_html_for_offline_render(rendered_html), encoding="utf-8"
    )

    try:
        await LibreOfficeProcessor().convert_to_pdf(html_path, output_path)
    except Exception as exc:
        raise MarkdownToPDFError(f"LibreOffice could not render the document: {exc}") from exc

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise MarkdownToPDFError("LibreOffice wrote no PDF for this Markdown")
