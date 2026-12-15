"""Tests for /pdf-to-docx: the old duplicate kept alive as an alias.

The page was removed because it offered the same conversion as /pdf-to-word,
but the URL and the endpoint stay so a bookmark or a script does not break.
"""

from conftest import pdf_part


def test_the_old_page_redirects_to_the_one_that_stayed(client) -> None:
    response = client.get("/pdf-to-docx", follow_redirects=False)

    assert response.status_code == 301
    assert response.headers["location"] == "/pdf-to-word"


def test_the_old_endpoint_still_converts(client, make_pdf, temp_dir) -> None:
    """A client posting to the old URL keeps working, with a real DOCX."""
    source = make_pdf(pages=2, name="entrada.pdf")

    response = client.post("/pdf-to-docx/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    # A DOCX is a ZIP container: it starts with "PK".
    assert response.content[:2] == b"PK"
    assert "wordprocessingml" in response.headers["content-type"]
    assert response.headers["content-disposition"].endswith('.docx"')
    assert list(temp_dir.iterdir()) == []
