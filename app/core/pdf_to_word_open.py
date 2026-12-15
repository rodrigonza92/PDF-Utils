"""PDF to Word conversion with an open stack.

Reads the document with PyMuPDF and writes a .docx with python-docx. The goal is
text and structure fidelity: every PDF page is a separate block (page break),
each text block becomes a paragraph in reading order, and tables are emitted as
real Word tables when the installed PyMuPDF can detect them.

No layout is invented: fonts, colors and positions are not reproduced.
"""

from pathlib import Path
import shutil
import subprocess

import pymupdf
from docx import Document

from .exceptions import PDFToWordError, UnprocessableInputError


def _page_items(page) -> list[tuple[str, object]]:
    """Return the page content as ordered ``(kind, payload)`` items.

    ``find_tables`` exists from PyMuPDF 1.23 on; when it is missing the page is
    read as text blocks only.
    """
    tables = []
    finder = getattr(page, "find_tables", None)
    if callable(finder):
        try:
            tables = list(page.find_tables().tables)
        except Exception:
            tables = []

    def belongs_to_table(rect) -> bool:
        for table in tables:
            if pymupdf.Rect(table.bbox).contains(pymupdf.Rect(rect)):
                return True
        return False

    items: list[tuple[float, float, str, object]] = []

    for block in page.get_text("blocks"):
        x0, y0, x1, y1, text, _number, block_type = block[:7]
        if block_type != 0 or not str(text).strip():
            continue
        if belongs_to_table((x0, y0, x1, y1)):
            continue  # already emitted as a table row
        items.append((y0, x0, "text", text))

    for table in tables:
        rows = table.extract()
        if rows:
            items.append((table.bbox[1], table.bbox[0], "table", rows))

    if not tables:
        return [("text", item[3]) for item in items]

    items.sort(key=lambda item: (item[0], item[1]))
    return [(kind, payload) for _, _, kind, payload in items]


def _add_text_block(document: Document, text: str) -> None:
    """One PDF text block becomes one paragraph, keeping its line breaks."""
    paragraph = document.add_paragraph()
    lines = text.splitlines() or [text]
    for index, line in enumerate(lines):
        run = paragraph.add_run(line.strip())
        if index < len(lines) - 1:
            run.add_break()


def _add_table(document: Document, rows: list[list[str | None]]) -> None:
    columns = max(len(row) for row in rows)
    table = document.add_table(rows=len(rows), cols=columns)
    try:
        table.style = "Table Grid"
    except Exception:
        pass
    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            table.cell(row_index, column_index).text = "" if value is None else str(value)


def pdf_to_word(input_path: Path, output_path: Path) -> None:
    """Convert a PDF to a .docx keeping text and page/block structure.

    Args:
        input_path: Path to the source PDF
        output_path: Path where the .docx will be written

    Raises:
        PDFToWordError: If the PDF cannot be read or the document cannot be written
    """
    try:
        document = Document()
        with pymupdf.open(str(input_path)) as pdf:
            if pdf.needs_pass:
                raise UnprocessableInputError(
                    "the PDF is password-protected; unlock it first with /unlock/"
                )
            if pdf.page_count == 0:
                raise UnprocessableInputError("the PDF has no pages")

            for page_number, page in enumerate(pdf):
                if page_number:
                    document.add_page_break()
                for kind, payload in _page_items(page):
                    if kind == "table":
                        _add_table(document, payload)
                    else:
                        _add_text_block(document, payload)
        document.save(str(output_path))
    except UnprocessableInputError:
        raise
    except PDFToWordError:
        raise
    except Exception as e:
        raise PDFToWordError(f"Error converting PDF to Word: {e}") from e


def docx_to_doc(docx_path: Path, output_dir: Path, timeout: int = 120) -> Path:
    """Convert a .docx to legacy .doc with LibreOffice headless.

    Args:
        docx_path: Source .docx
        output_dir: Directory that receives the .doc
        timeout: Seconds before the conversion is abandoned

    Returns:
        Path of the produced .doc

    Raises:
        PDFToWordError: If soffice is missing, fails or writes nothing
    """
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        raise PDFToWordError(
            "soffice is required to write .doc output and was not found in PATH"
        )

    command = [
        soffice,
        "--headless",
        "--norestore",
        "--convert-to",
        "doc",
        "--outdir",
        str(output_dir),
        str(docx_path),
    ]

    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise PDFToWordError(f"soffice timed out after {timeout}s converting to .doc") from e
    except OSError as e:
        raise PDFToWordError(f"soffice could not be executed: {e}") from e

    produced = output_dir / f"{docx_path.stem}.doc"
    if process.returncode != 0 or not produced.exists():
        detail = (process.stderr or process.stdout or "").strip()
        raise PDFToWordError(
            f"soffice could not produce .doc (exit {process.returncode})"
            + (f": {detail[:500]}" if detail else "")
        )
    return produced
