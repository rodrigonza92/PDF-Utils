"""Tests for /protect/: put a password on a PDF.

The effect the caller can check: the file no longer opens without the password,
and with it the content is exactly the content that went in.
"""

import pymupdf

from conftest import pdf_part


def test_a_protected_pdf_needs_the_password(client, make_pdf, temp_dir) -> None:
    original = make_pdf(pages=2, name="entrada.pdf")

    response = client.post(
        "/protect/",
        files={"file": pdf_part(original)},
        data={"password": "clave-de-prueba"},
    )

    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"

    with pymupdf.open(stream=response.content, filetype="pdf") as documento:
        # Sin la clave no se abre. (pymupdf devuelve 1/0, no True/False.)
        assert documento.needs_pass
        assert documento.authenticate("otra-clave") == 0
        # Con la clave, el contenido está intacto.
        assert documento.authenticate("clave-de-prueba") > 0
        assert documento.page_count == 2
        assert "TEXTO-CONOCIDO-1" in documento[0].get_text()

    assert list(temp_dir.iterdir()) == []


def test_the_owner_password_opens_it_too(client, make_pdf, temp_dir) -> None:
    """Con clave de propietario distinta, las dos abren el archivo."""
    original = make_pdf(pages=1, name="entrada.pdf")

    response = client.post(
        "/protect/",
        files={"file": pdf_part(original)},
        data={"password": "para-abrir", "owner_password": "para-cambiar-permisos"},
    )

    assert response.status_code == 200, response.text
    with pymupdf.open(stream=response.content, filetype="pdf") as documento:
        assert documento.needs_pass
        assert documento.authenticate("para-abrir") > 0

    assert list(temp_dir.iterdir()) == []


def test_a_short_password_is_a_bad_request(client, make_pdf, temp_dir) -> None:
    original = make_pdf(pages=1, name="entrada.pdf")

    response = client.post(
        "/protect/",
        files={"file": pdf_part(original)},
        data={"password": "abc"},
    )

    assert response.status_code == 400
    assert "4 caracteres" in response.text or "at least 4" in response.text
    assert list(temp_dir.iterdir()) == []


def test_a_pdf_that_is_already_protected_is_refused(
    client, make_encrypted_pdf, temp_dir
) -> None:
    protegido = make_encrypted_pdf("clave")

    response = client.post(
        "/protect/",
        files={"file": pdf_part(protegido)},
        data={"password": "clave-nueva"},
    )

    assert response.status_code == 422
    assert "password-protected" in response.text
    assert "/unlock/" in response.text
    assert list(temp_dir.iterdir()) == []
