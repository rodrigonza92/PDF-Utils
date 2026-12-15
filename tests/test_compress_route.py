"""Tests for the PDF compression route.

The core promises one invariant: compressing never grows a file. These tests
assert the effect a user can see in the HTTP response, the compressed bytes are
no larger than the uploaded ones and still open as a valid PDF, and not the
internal strategy that happened to produce them.
"""

import pymupdf

from conftest import pdf_part


def test_compress_returns_a_pdf_no_larger_than_the_upload(client, make_pdf) -> None:
    source = make_pdf(pages=3, name="para_comprimir.pdf")

    with source.open("rb") as handle:
        response = client.post("/compress/", files={"file": pdf_part(source)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    original_size = source.stat().st_size

    # Invariant of the core: the output is never bigger than the input.
    assert len(response.content) <= original_size
    # The size reported in the headers matches the bytes actually served.
    assert int(response.headers["X-File-Size"]) == len(response.content)

    # The result is still a PDF that opens.
    with pymupdf.open(stream=response.content, filetype="pdf") as document:
        assert document.page_count == 3
