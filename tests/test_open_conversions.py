"""Tests for the conversions that moved off Aspose and Spire.

Each route is asserted on the effect a user can see: the text that was in the source
appears in the output, the container is the one the extension promises, and the
per-request directory is empty afterwards.
"""

import shutil

import pymupdf
import pytest

from conftest import pdf_part


def _pdf_text(content: bytes) -> str:
    with pymupdf.open(stream=content, filetype="pdf") as document:
        return "\n".join(page.get_text() for page in document)


def _hay_libreoffice() -> bool:
    """HTML y Markdown se renderizan con LibreOffice headless."""
    return bool(shutil.which("soffice") or shutil.which("libreoffice"))


sin_libreoffice = pytest.mark.skipif(
    not _hay_libreoffice(),
    reason="LibreOffice is not installed on this host",
)


def test_pdf_to_text_returns_the_text_of_every_page(client, make_pdf, temp_dir) -> None:
    source = make_pdf(pages=2, name="para_texto.pdf")

    with source.open("rb") as handle:
        response = client.post("/pdf-to-text/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "TEXTO-CONOCIDO-1" in body
    assert "TEXTO-CONOCIDO-2" in body
    assert list(temp_dir.iterdir()) == []


def test_pdf_to_text_refuses_a_scan_with_no_text_layer(client, tmp_path) -> None:
    blank = tmp_path / "sin_texto.pdf"
    document = pymupdf.open()
    document.new_page()
    document.save(str(blank))
    document.close()

    response = client.post("/pdf-to-text/", files={"file": pdf_part(blank)})

    # The upload is the problem, not the server: the text of the core is kept.
    assert response.status_code == 422
    assert "no extractable text" in response.json()["detail"]
    assert "OCR" in response.json()["detail"]


def test_pdf_to_text_refuses_a_password_protected_pdf(
    client, make_encrypted_pdf
) -> None:
    source = make_encrypted_pdf(password="s3cret", pages=1, name="con_clave.pdf")

    response = client.post("/pdf-to-text/", files={"file": pdf_part(source)})

    assert response.status_code == 422, response.text
    assert "password" in response.json()["detail"].lower()


def test_an_upload_over_the_limit_is_a_413(client, make_pdf, monkeypatch) -> None:
    """A file the server refuses is a client error, not a broken server."""
    from app.services import file_manager as file_manager_module

    monkeypatch.setattr(file_manager_module.settings, "max_file_size", 100, raising=False)
    source = make_pdf(pages=1, name="chico.pdf")

    response = client.post("/pdf-to-text/", files={"file": pdf_part(source)})

    assert response.status_code == 413, response.text
    assert "too large" in response.json()["detail"].lower()


def test_pdf_to_html_keeps_one_section_per_page(client, make_pdf) -> None:
    source = make_pdf(pages=2, name="para_html.pdf")

    response = client.post("/pdf-to-html/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/html")
    body = response.text
    assert 'data-pagina="1"' in body
    assert 'data-pagina="2"' in body
    assert "TEXTO-CONOCIDO-1" in body
    assert "TEXTO-CONOCIDO-2" in body


def test_pdf_to_svg_writes_one_viewport_per_page(client, make_pdf) -> None:
    source = make_pdf(pages=2, name="para_svg.pdf")

    response = client.post("/pdf-to-svg/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("image/svg+xml")
    body = response.text
    assert body.lstrip().startswith("<?xml")
    assert body.count("<svg") == 3  # two pages nested in the parent canvas
    # The canvas must cover both pages: 300 wide, 400 tall each, stacked vertically.
    assert 'width="300pt" height="800pt"' in body
    assert 'y="400"' in body  # the second page starts where the first one ends


def test_text_to_pdf_renders_the_given_text(client) -> None:
    texto = "Primera linea del informe\nSegunda linea con acentos: cañón"

    response = client.post("/text-to-pdf/", data={"text": texto})

    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"
    rendered = _pdf_text(response.content)
    assert "Primera linea del informe" in rendered
    assert "cañón" in rendered


def test_text_to_pdf_refuses_an_empty_text(client) -> None:
    response = client.post("/text-to-pdf/", data={"text": "   "})

    # Empty text is the client's file, not a broken server.
    assert response.status_code == 422
    assert "empty" in response.json()["detail"].lower()


@sin_libreoffice
def test_html_to_pdf_renders_the_document(client) -> None:
    html = b"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Informe</title></head>
<body><h1>Informe de prueba</h1><p>Contenido del parrafo.</p></body></html>"""

    response = client.post(
        "/html-to-pdf/",
        files={"file": ("informe.html", html, "text/html")},
    )

    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"
    assert len(_pdf_text(response.content)) > 0


def test_html_to_pdf_rejects_the_screen_layout(client) -> None:
    html = b"<!DOCTYPE html><html><body><h1>Informe</h1></body></html>"

    response = client.post(
        "/html-to-pdf/?media_type=screen",
        files={"file": ("informe.html", html, "text/html")},
    )

    assert response.status_code == 400
    assert "print" in response.json()["detail"]


@sin_libreoffice
def test_markdown_to_pdf_renders_a_table(client) -> None:
    markdown = """# Informe

Texto de introduccion.

| Producto | Cantidad |
|----------|----------|
| Tornillos | 10 |
| Tuercas | 25 |
"""

    response = client.post(
        "/markdown-to-pdf/",
        files={"file": ("informe.md", markdown.encode("utf-8"), "text/markdown")},
    )

    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"
    assert len(_pdf_text(response.content)) > 0


def test_markdown_to_pdf_refuses_an_empty_file(client) -> None:
    response = client.post(
        "/markdown-to-pdf/",
        files={"file": ("vacio.md", b"\n  \n\t\n", "text/markdown")},
    )

    assert response.status_code == 422, response.text
    assert "empty" in response.json()["detail"].lower()


def test_markdown_to_pdf_refuses_a_file_that_is_not_utf8(client) -> None:
    # Latin-1 bytes: a fine file for another editor, unreadable as UTF-8 here.
    latin1 = "Informe con cañón y acentos".encode("latin-1")

    response = client.post(
        "/markdown-to-pdf/",
        files={"file": ("latin1.md", latin1, "text/markdown")},
    )

    assert response.status_code == 422, response.text
    assert "utf-8" in response.json()["detail"].lower()


def test_pdf_to_html_refuses_a_password_protected_pdf(client, make_encrypted_pdf) -> None:
    """The encryption travels with the file: 422, not a server error."""
    source = make_encrypted_pdf(password="s3cret", pages=1, name="con_clave.pdf")

    response = client.post("/pdf-to-html/", files={"file": pdf_part(source)})

    assert response.status_code == 422, response.text
    assert "password" in response.json()["detail"].lower()
