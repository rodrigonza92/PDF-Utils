"""Shared fixtures for the PDF Utils API test suite.

Every input is generated at runtime (PDFs with pikepdf, PNGs with Pillow), so no
binary fixtures are committed. The FileManager used by the endpoints is
overridden per test so uploads land in an isolated directory.
"""

import io
import os
from pathlib import Path

# Set before ``app.main`` is imported: settings and the middleware stack are
# built at import time.
os.environ["ENABLE_RATE_LIMITING"] = "false"

import pikepdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.dependencies import get_file_manager
from app.main import app
from app.services.file_manager import FileManager


def pdf_part(path: Path) -> tuple:
    """Multipart part for a PDF upload."""
    return (path.name, path.read_bytes(), "application/pdf")


def image_part(path: Path) -> tuple:
    """Multipart part for a PNG upload."""
    return (path.name, path.read_bytes(), "image/png")


def open_pdf(content: bytes):
    """Open PDF bytes returned by the API."""
    return pikepdf.open(io.BytesIO(content))


def display_size(page) -> tuple:
    """Visible page size, accounting for the /Rotate entry."""
    box = [float(value) for value in page.MediaBox]
    width, height = box[2] - box[0], box[3] - box[1]
    if int(page.get("/Rotate", 0)) % 360 in (90, 270):
        return (height, width)
    return (width, height)


@pytest.fixture
def temp_dir(tmp_path: Path) -> Path:
    """Isolated upload directory for the FileManager."""
    directory = tmp_path / "pdf_utils_tmp"
    directory.mkdir()
    return directory


@pytest.fixture
def client(temp_dir: Path):
    """TestClient whose FileManager writes into ``temp_dir``."""
    manager = FileManager(temp_dir=temp_dir)
    app.dependency_overrides[get_file_manager] = lambda: manager
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def file_manager(temp_dir: Path) -> FileManager:
    """FileManager bound to the isolated ``temp_dir``.

    Unit tests exercise the uploader directly instead of going through the API,
    so they need the manager without a TestClient around it.
    """
    return FileManager(temp_dir=temp_dir)


def build_pdf_bytes(pages: int, size=(300, 400)) -> bytes:
    """PDF bytes carrying the same known text as ``make_pdf``."""
    import pymupdf

    document = pymupdf.open()
    for index in range(1, pages + 1):
        page = document.new_page(width=size[0], height=size[1])
        page.insert_text((20, 40), f"TEXTO-CONOCIDO-{index}", fontsize=10)
        page.insert_text((20, 60), "linea de relleno del documento", fontsize=8)
    content = document.tobytes()
    document.close()
    return content


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Two-page PDF as raw bytes, for tests that feed the uploader directly."""
    return build_pdf_bytes(2)


@pytest.fixture
def sample_pdf_multipage(tmp_path: Path) -> Path:
    """Five-page PDF on disk, for tests that operate across many pages."""
    path = tmp_path / "multipage.pdf"
    path.write_bytes(build_pdf_bytes(5))
    return path


@pytest.fixture
def sample_docx(make_docx) -> Path:
    """A ready-to-upload .docx on disk."""
    return make_docx()


@pytest.fixture
def sample_pptx(make_pptx) -> Path:
    """A ready-to-upload .pptx on disk."""
    return make_pptx()


@pytest.fixture
def sample_xlsx(make_xlsx) -> Path:
    """A ready-to-upload .xlsx on disk."""
    return make_xlsx()


@pytest.fixture
def make_pdf(tmp_path: Path):
    """Build a PDF with N blank pages."""

    def _make(pages: int = 3, name: str = "input.pdf", size=(300, 400)) -> Path:
        import pymupdf

        path = tmp_path / name
        document = pymupdf.open()
        for index in range(1, pages + 1):
            page = document.new_page(width=size[0], height=size[1])
            # Known text per page, so tests can assert on the content.
            page.insert_text((20, 40), f"TEXTO-CONOCIDO-{index}", fontsize=10)
            page.insert_text((20, 60), "linea de relleno del documento", fontsize=8)
        document.save(str(path))
        document.close()
        return path

    return _make


@pytest.fixture
def make_encrypted_pdf(tmp_path: Path):
    """Build a password-protected PDF."""

    def _make(
        password: str = "s3cret",
        pages: int = 2,
        name: str = "locked.pdf",
    ) -> Path:
        path = tmp_path / name
        pdf = pikepdf.new()
        for _ in range(pages):
            pdf.add_blank_page(page_size=(300, 400))
        pdf.save(
            path,
            encryption=pikepdf.Encryption(owner="owner", user=password, R=6),
        )
        pdf.close()
        return path

    return _make


@pytest.fixture
def make_png(tmp_path: Path):
    """Build a PNG image."""
    counter = {"value": 0}

    def _make(name: str | None = None, size=(120, 80), color=(200, 30, 30)) -> Path:
        counter["value"] += 1
        path = tmp_path / (name or f"image_{counter['value']}.png")
        Image.new("RGB", size, color).save(path, format="PNG")
        return path

    return _make


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def office_part(path: Path, mime: str) -> tuple:
    """Multipart part for an Office document upload."""
    return (path.name, path.read_bytes(), mime)


@pytest.fixture
def make_docx(tmp_path: Path):
    """Build a .docx with a bold run and a 2x2 table."""

    def _make(name: str = "document.docx") -> Path:
        import docx

        document = docx.Document()
        paragraph = document.add_paragraph()
        paragraph.add_run("Texto en negrita").bold = True
        document.add_paragraph("Texto normal")
        table = document.add_table(rows=2, cols=2)
        for row in range(2):
            for column in range(2):
                table.cell(row, column).text = f"celda {row}{column}"
        path = tmp_path / name
        document.save(path)
        return path

    return _make


@pytest.fixture
def make_xlsx(tmp_path: Path):
    """Build an .xlsx with one sheet holding numbers and text."""

    def _make(name: str = "workbook.xlsx") -> Path:
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Hoja1"
        sheet["A1"] = 42
        sheet["B1"] = "texto"
        sheet["A2"] = "otra celda"
        path = tmp_path / name
        workbook.save(path)
        return path

    return _make


@pytest.fixture
def make_pptx(tmp_path: Path):
    """Build a .pptx with one slide: a title and one bullet."""

    def _make(name: str = "slides.pptx") -> Path:
        from pptx import Presentation

        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[1])
        slide.shapes.title.text = "Titulo de prueba"
        slide.placeholders[1].text = "Primer bullet"
        path = tmp_path / name
        presentation.save(path)
        return path

    return _make


@pytest.fixture
def make_table_pdf(tmp_path: Path):
    """Build a one-page PDF with a ruled 2x3 table.

    The numeric cells hold plain integers: PyMuPDF's cell extraction reorders
    "." and "," glyphs inside a cell, so local-format numbers are covered by the
    parse_number unit test instead of by this fixture.
    """

    def _make(name: str = "table.pdf") -> Path:
        import pymupdf

        rows = [
            ["Producto", "Cantidad", "Monto"],
            ["Tornillos", "10", "7"],
        ]
        left, top = 50, 80
        column_width, row_height = 110, 28
        table_width = column_width * 3
        table_height = row_height * len(rows)

        document = pymupdf.open()
        page = document.new_page(width=460, height=340)

        # Ruled grid: uniform strokes so find_tables sees three columns.
        for column in range(4):
            x = left + column * column_width
            page.draw_line((x, top), (x, top + table_height), color=(0, 0, 0), width=0.7)
        for row in range(len(rows) + 1):
            y = top + row * row_height
            page.draw_line((left, y), (left + table_width, y), color=(0, 0, 0), width=0.7)

        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                page.insert_text(
                    (left + 5 + column_index * column_width, top + 18 + row_index * row_height),
                    value,
                    fontsize=9,
                )

        path = tmp_path / name
        document.save(str(path))
        document.close()
        return path

    return _make


@pytest.fixture
def make_aligned_columns_pdf(tmp_path: Path):
    """Build a PDF with aligned columns and no ruled lines at all.

    This is what LibreOffice produces when exporting a spreadsheet: the columns
    exist only through text alignment. Enough rows are used for the detector to
    see a table without borders.
    """

    def _make(name: str = "aligned.pdf") -> Path:
        import pymupdf

        columns = (50, 200, 350)
        rows = [
            ("Producto", "Cantidad", "Precio"),
            ("Tornillos", "10", "1234"),
            ("Tuercas", "890", "15"),
            ("Arandelas", "7", "3"),
            ("Bulones", "12", "99"),
        ]

        document = pymupdf.open()
        page = document.new_page(width=480, height=340)
        for row_index, row in enumerate(rows):
            y = 90 + row_index * 20
            for column_index, value in enumerate(row):
                page.insert_text((columns[column_index], y), value, fontsize=9)

        path = tmp_path / name
        document.save(str(path))
        document.close()
        return path

    return _make
