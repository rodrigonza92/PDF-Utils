"""Tests for the /unlock endpoint."""

from conftest import open_pdf, pdf_part


def test_unlock_removes_password_protection(client, make_encrypted_pdf) -> None:
    source = make_encrypted_pdf(password="s3cret", pages=2, name="locked.pdf")

    response = client.post(
        "/unlock/",
        files={"file": pdf_part(source)},
        data={"password": "s3cret"},
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/pdf")

    # Openable without any password, and with the pages intact.
    unlocked = open_pdf(response.content)
    assert unlocked.is_encrypted is False
    assert len(unlocked.pages) == 2
    unlocked.close()


def test_unlock_without_password_reports_a_missing_password(
    client, make_encrypted_pdf
) -> None:
    source = make_encrypted_pdf(password="s3cret", pages=1, name="no_password.pdf")

    response = client.post("/unlock/", files={"file": pdf_part(source)})

    assert response.status_code == 400
    assert "password" in response.json()["detail"].lower()


def test_unlock_with_wrong_password_reports_an_incorrect_password(
    client, make_encrypted_pdf
) -> None:
    source = make_encrypted_pdf(password="s3cret", pages=1, name="wrong.pdf")

    response = client.post(
        "/unlock/",
        files={"file": pdf_part(source)},
        data={"password": "not-the-password"},
    )

    assert response.status_code == 400
    assert "incorrect" in response.json()["detail"].lower()
