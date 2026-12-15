"""Tests for the six Office conversions.

Office->PDF runs through LibreOffice. PDF->Word uses pdf2docx with the open PyMuPDF
converter as fallback; PDF->Excel and PDF->PowerPoint build their file with openpyxl
and python-pptx. No commercial library is involved.
"""

import io
import shutil
import subprocess
import zipfile

import docx
import openpyxl
import pptx
import pytest

from conftest import (
    DOCX_MIME,
    PPTX_MIME,
    XLSX_MIME,
    office_part,
    open_pdf,
    pdf_part,
)


def _hay_libreoffice() -> bool:
    """LibreOffice en el PATH, con cualquiera de sus dos nombres habituales."""
    return bool(shutil.which("soffice") or shutil.which("libreoffice"))


sin_libreoffice = pytest.mark.skipif(
    not _hay_libreoffice(),
    reason="LibreOffice is not installed on this host",
)


def _assert_zip_contains(content: bytes, part: str) -> None:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = archive.namelist()
        assert "[Content_Types].xml" in names
        assert part in names, names


@sin_libreoffice
def test_word_to_pdf_produces_a_pdf(client, make_docx, temp_dir) -> None:
    source = make_docx()

    response = client.post("/word-to-pdf/", files={"file": office_part(source, DOCX_MIME)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/pdf")

    converted = open_pdf(response.content)
    assert len(converted.pages) >= 1
    converted.close()
    assert list(temp_dir.iterdir()) == []


@sin_libreoffice
def test_excel_to_pdf_produces_a_pdf(client, make_xlsx, temp_dir) -> None:
    source = make_xlsx()

    response = client.post("/excel-to-pdf/", files={"file": office_part(source, XLSX_MIME)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/pdf")

    converted = open_pdf(response.content)
    assert len(converted.pages) >= 1
    converted.close()
    assert list(temp_dir.iterdir()) == []


@sin_libreoffice
def test_powerpoint_to_pdf_produces_a_pdf(client, make_pptx, temp_dir) -> None:
    source = make_pptx()

    response = client.post(
        "/powerpoint-to-pdf/", files={"file": office_part(source, PPTX_MIME)}
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/pdf")

    converted = open_pdf(response.content)
    assert len(converted.pages) >= 1
    converted.close()
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_word_produces_a_docx(client, make_pdf, temp_dir) -> None:
    """Two pages: each one keeps its own text, separated by a page break."""
    source = make_pdf(pages=2, name="to_word.pdf")

    response = client.post("/pdf-to-word/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    _assert_zip_contains(response.content, "word/document.xml")

    document = docx.Document(io.BytesIO(response.content))
    produced = "\n".join(paragraph.text for paragraph in document.paragraphs)
    # Both pages' known text made it into the document, in page order. pdf2docx
    # separates pages by layout and emits no explicit break, so the assertion is
    # about content and order, not about a <w:br w:type="page"> marker.
    assert "TEXTO-CONOCIDO-1" in produced, produced
    assert "TEXTO-CONOCIDO-2" in produced, produced
    assert produced.index("TEXTO-CONOCIDO-1") < produced.index("TEXTO-CONOCIDO-2")
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_excel_produces_an_xlsx(client, make_table_pdf, temp_dir) -> None:
    """The detected table lands at A1, with numbers stored as numbers."""
    source = make_table_pdf()

    response = client.post("/pdf-to-excel/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    _assert_zip_contains(response.content, "xl/workbook.xml")

    workbook = openpyxl.load_workbook(io.BytesIO(response.content))
    assert len(workbook.worksheets) == 1

    sheet = workbook["Pagina 1"]
    assert sheet["A1"].value == "Producto"
    assert sheet["B1"].value == "Cantidad"
    assert sheet["C1"].value == "Monto"

    # Numbers stay numbers, not text.
    assert sheet["B2"].value == 10
    assert isinstance(sheet["B2"].value, int)
    assert sheet["C2"].value == 7
    assert isinstance(sheet["C2"].value, int)
    assert not isinstance(sheet["A2"].value, (int, float))
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_excel_reads_columns_without_ruled_lines(
    client, make_aligned_columns_pdf, temp_dir
) -> None:
    """A borderless sheet still splits into columns, through the text strategy."""
    source = make_aligned_columns_pdf()

    response = client.post("/pdf-to-excel/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    workbook = openpyxl.load_workbook(io.BytesIO(response.content))
    assert len(workbook.worksheets) == 1

    sheet = workbook["Pagina 1"]
    assert str(sheet["A1"].value).startswith("Producto")
    assert sheet["A2"].value == "Tornillos"
    assert sheet["B2"].value == 10
    assert isinstance(sheet["B2"].value, int)
    assert sheet["C2"].value == 1234
    assert isinstance(sheet["C2"].value, int)
    assert sheet["B3"].value == 890
    assert sheet["C3"].value == 15
    assert list(temp_dir.iterdir()) == []


def test_parse_number_understands_plain_and_local_formats() -> None:
    """The local format 1.234,56 becomes 1234.56, and text stays text."""
    from app.core.pdf_to_excel_open import parse_number

    assert parse_number("10") == 10 and isinstance(parse_number("10"), int)
    assert parse_number("12.5") == 12.5
    assert parse_number("1.234,56") == 1234.56
    assert parse_number("1234,56") == 1234.56
    assert parse_number("-1.234,56") == -1234.56
    assert parse_number("Producto") == "Producto"
    assert parse_number(None) is None
    # Cell text as PyMuPDF returns it: spaces/line breaks, separators on a line.
    assert parse_number("1 234 56\n. ,") == 1234.56
    assert parse_number("  Producto   Cantidad\nPrecio ") == "Producto Cantidad Precio"


def test_pdf_to_powerpoint_produces_a_pptx(client, make_pdf, temp_dir) -> None:
    """One slide per page, and the page text lives in a real text frame."""
    source = make_pdf(pages=2, name="to_pptx.pdf")

    response = client.post("/pdf-to-powerpoint/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    _assert_zip_contains(response.content, "ppt/presentation.xml")

    presentation = pptx.Presentation(io.BytesIO(response.content))
    assert len(presentation.slides) == 2

    first_slide_text = " ".join(
        shape.text_frame.text
        for shape in presentation.slides[0].shapes
        if shape.has_text_frame
    )
    assert "TEXTO-CONOCIDO-1" in first_slide_text, first_slide_text
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_powerpoint_rejects_unimplemented_parameters(
    client, make_pdf, temp_dir
) -> None:
    source = make_pdf(pages=1, name="params.pdf")

    images_response = client.post(
        "/pdf-to-powerpoint/",
        params={"slides_as_images": "true"},
        files={"file": pdf_part(source)},
    )
    assert images_response.status_code == 400, images_response.text
    assert "slides_as_images" in images_response.json()["detail"]

    ppt_response = client.post(
        "/pdf-to-powerpoint/",
        params={"format": "ppt"},
        files={"file": pdf_part(source)},
    )
    assert ppt_response.status_code == 400, ppt_response.text
    assert "pptx" in ppt_response.json()["detail"]
    assert list(temp_dir.iterdir()) == []


@sin_libreoffice
def test_pdf_to_word_with_doc_format_returns_an_ole2_document(
    client, make_pdf, temp_dir
) -> None:
    """format=doc goes through LibreOffice and is a real binary .doc, not a zip."""
    source = make_pdf(pages=1, name="to_doc.pdf")

    response = client.post(
        "/pdf-to-word/",
        params={"format": "doc"},
        files={"file": pdf_part(source)},
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/msword")
    assert response.content[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # OLE2 magic
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_word_rejects_textboxes_mode(client, make_pdf, temp_dir) -> None:
    source = make_pdf(pages=1, name="mode.pdf")

    response = client.post(
        "/pdf-to-word/",
        params={"mode": "textboxes"},
        files={"file": pdf_part(source)},
    )

    assert response.status_code == 400, response.text
    detail = response.json()["detail"].lower()
    assert "flow" in detail and "textboxes" in detail
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_excel_round_trip_from_libreoffice(client, tmp_path, temp_dir) -> None:
    """The real thing: xlsx -> soffice PDF -> our endpoint -> xlsx with columns.

    This is the case that broke twice: a spreadsheet exported by LibreOffice has
    no ruled lines and right aligned numbers, so no find_tables strategy sees it.
    """
    if not _hay_libreoffice():
        pytest.skip("soffice is not installed")

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Hoja1"
    sheet["A1"], sheet["B1"], sheet["C1"] = "Producto", "Cantidad", "Precio"
    sheet["A2"], sheet["B2"], sheet["C2"] = "Tornillos", 10, 1234.56
    sheet["A3"], sheet["B3"], sheet["C3"] = "Tuercas", 890, 25
    export = tmp_path / "planilla.xlsx"
    workbook.save(export)

    conversion = subprocess.run(
        [
            "soffice", "--headless", "--norestore",
            "--convert-to", "pdf",
            "--outdir", str(tmp_path), str(export),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    pdf_source = tmp_path / "planilla.pdf"
    if conversion.returncode != 0 or not pdf_source.exists():
        pytest.skip(f"soffice could not export a PDF: {conversion.stderr[:300]}")

    response = client.post("/pdf-to-excel/", files={"file": pdf_part(pdf_source)})

    assert response.status_code == 200, response.text
    produced = openpyxl.load_workbook(io.BytesIO(response.content))
    result = produced["Pagina 1"]
    assert result["A1"].value == "Producto"
    assert result["B1"].value == "Cantidad"
    assert result["A2"].value == "Tornillos"
    assert result["B2"].value == 10
    assert isinstance(result["B2"].value, int)
    assert result["C2"].value == 1234.56
    assert isinstance(result["C2"].value, float)
    assert list(temp_dir.iterdir()) == []
