"""Tests for /ocr/: recognise the text of a scanned PDF.

A scan is a PDF that is only an image: the pages look right but nothing can be
selected, searched or converted. OCR adds an invisible text layer under the
image, so the file keeps looking the same and starts behaving like text.
"""

import shutil

import pymupdf
import pytest

from conftest import pdf_part

# ocrmypdf and tesseract are installed in the image (see docker/Dockerfile), not
# on every host: without the binary these tests measure the machine, not the code.
pytestmark = pytest.mark.skipif(
    shutil.which("ocrmypdf") is None,
    reason="ocrmypdf is not installed on this host",
)


def escaneo(path, texto="CONTRATO DE PRUEBA", detalle="Tesoreria informa el pago de la factura 1234."):
    """A PDF that is only an image: the page is rendered and re-inserted."""
    original = pymupdf.open()
    pagina = original.new_page(width=595, height=842)
    pagina.insert_text((60, 100), texto, fontsize=24)
    pagina.insert_text((60, 140), detalle, fontsize=12)
    pix = pagina.get_pixmap(dpi=200)
    original.close()

    documento = pymupdf.open()
    hoja = documento.new_page(width=595, height=842)
    hoja.insert_image(hoja.rect, stream=pix.tobytes("png"))
    documento.save(str(path))
    documento.close()
    return path


def test_a_scan_gets_a_text_layer(client, tmp_path, temp_dir) -> None:
    archivo = escaneo(tmp_path / "escaneado.pdf")

    # Without OCR there is nothing to extract: that is the whole problem.
    with pymupdf.open(str(archivo)) as documento:
        assert documento[0].get_text().strip() == ""

    response = client.post("/ocr/", files={"file": pdf_part(archivo)})

    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"
    # The output carries the archive profile marker: the file that goes to
    # storage is PDF/A, not just a PDF with text on top.
    assert b"pdfaid" in response.content

    with pymupdf.open(stream=response.content, filetype="pdf") as documento:
        texto = documento[0].get_text()
        assert "CONTRATO" in texto.upper()
        assert "1234" in texto
        # The page still shows the same image: OCR adds, it does not replace.
        assert len(documento[0].get_images()) == 1

    assert list(temp_dir.iterdir()) == []


def test_a_pdf_that_already_has_text_is_refused(client, make_pdf, temp_dir) -> None:
    """Running OCR on a digital PDF is wasted work, and the caller should know."""
    digital = make_pdf(pages=2, name="digital.pdf")

    response = client.post("/ocr/", files={"file": pdf_part(digital)})

    assert response.status_code == 422
    assert "already has text" in response.text
    assert list(temp_dir.iterdir()) == []


def test_a_protected_pdf_is_refused_with_the_way_out(client, make_encrypted_pdf, temp_dir) -> None:
    protegido = make_encrypted_pdf("clave")

    response = client.post("/ocr/", files={"file": pdf_part(protegido)})

    assert response.status_code == 422
    assert "password-protected" in response.text
    assert "/unlock/" in response.text
    assert list(temp_dir.iterdir()) == []


@pytest.mark.parametrize("idioma", ["es", "spa+", "SPA", "spa+eng+x", "spa++eng"])
def test_an_unsupported_language_is_a_bad_request(client, make_pdf, temp_dir, idioma) -> None:
    archivo = make_pdf(pages=1, name="entrada.pdf")

    response = client.post(
        "/ocr/",
        files={"file": pdf_part(archivo)},
        data={"language": idioma},
    )

    assert response.status_code == 400
    assert list(temp_dir.iterdir()) == []


def test_a_scan_without_legible_text_says_so(client, tmp_path, temp_dir) -> None:
    """A blank page is a valid PDF, but there is nothing to recognise."""
    documento = pymupdf.open()
    documento.new_page(width=300, height=400)
    en_blanco = tmp_path / "blanco.pdf"
    documento.save(str(en_blanco))
    documento.close()

    response = client.post("/ocr/", files={"file": pdf_part(en_blanco)})

    assert response.status_code == 422
    assert "text" in response.text.lower()
    assert list(temp_dir.iterdir()) == []
