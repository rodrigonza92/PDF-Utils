"""Guard tests for the FileManager wiring of the endpoints."""

from conftest import pdf_part

from app.config.settings import settings


def test_oversized_upload_is_rejected(client, make_pdf, temp_dir, monkeypatch) -> None:
    source = make_pdf(pages=2, name="too_big.pdf")
    monkeypatch.setattr(settings, "max_file_size", 512)

    response = client.post(
        "/rotate/",
        files={"file": pdf_part(source)},
        data={"rotation": 90},
    )

    # Any non-success exit must clean up, whatever status the route picks.
    assert response.status_code >= 400, response.text
    assert list(temp_dir.iterdir()) == []


def test_temp_directory_is_empty_after_successful_request(
    client, make_pdf, temp_dir
) -> None:
    source = make_pdf(pages=3, name="cleanup.pdf")

    response = client.post(
        "/rotate/",
        files={"file": pdf_part(source)},
        data={"rotation": 90},
    )

    assert response.status_code == 200
    assert list(temp_dir.iterdir()) == []


def test_failed_unlock_leaves_no_temporary_files(
    client, make_encrypted_pdf, temp_dir
) -> None:
    """A 400 must clean up too: the workspace only existed for this request."""
    source = make_encrypted_pdf(password="s3cret", pages=1, name="locked.pdf")

    response = client.post("/unlock/", files={"file": pdf_part(source)})

    assert response.status_code == 400, response.text
    assert list(temp_dir.iterdir()) == []


def test_invalid_pdf_on_rotate_leaves_no_temporary_files(client, temp_dir) -> None:
    broken = temp_dir.parent / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4\nthis is not a valid pdf\n")

    response = client.post(
        "/rotate/",
        files={"file": pdf_part(broken)},
        data={"rotation": 90},
    )

    # Any non-success exit must clean up, whatever status the route picks.
    assert response.status_code >= 400, response.text
    assert list(temp_dir.iterdir()) == []
