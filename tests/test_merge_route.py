"""Tests for the /merge-pikepdf/ route.

The route is asserted on what the caller receives and can check: a PDF whose
pages come from the uploaded files, in the order they were sent, plus the
headers that report how it was built. The uploads must not outlive the request.
"""

import pymupdf

from conftest import pdf_part


def test_merge_keeps_the_documents_in_the_order_they_were_sent(
    client, make_pdf, temp_dir
) -> None:
    # Two distinguishable documents: different page sizes and page counts, so
    # the merged result proves both the content and the order.
    primero = make_pdf(pages=2, name="uno.pdf", size=(300, 400))
    segundo = make_pdf(pages=3, name="dos.pdf", size=(500, 600))

    response = client.post(
        "/merge-pikepdf/",
        files=[("files", pdf_part(primero)), ("files", pdf_part(segundo))],
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:4] == b"%PDF"
    assert response.headers["x-merge-method"] == "pikepdf"
    assert response.headers["x-file-count"] == "2"

    with pymupdf.open(stream=response.content, filetype="pdf") as document:
        assert document.page_count == 5

        # The two pages of the first document, then the three of the second.
        # A merge that swapped the inputs would show 500 first.
        assert [round(page.rect.width) for page in document] == [
            300,
            300,
            500,
            500,
            500,
        ]

        # And the text follows the same order: the page counter restarts where
        # the second document begins.
        assert [page.get_text().splitlines()[0] for page in document] == [
            "TEXTO-CONOCIDO-1",
            "TEXTO-CONOCIDO-2",
            "TEXTO-CONOCIDO-1",
            "TEXTO-CONOCIDO-2",
            "TEXTO-CONOCIDO-3",
        ]

    assert list(temp_dir.iterdir()) == []


def test_merge_refuses_a_single_file(client, make_pdf, temp_dir) -> None:
    """Merging one document is a mistake in the request, not a server fault."""
    unico = make_pdf(pages=1, name="unico.pdf")

    response = client.post("/merge-pikepdf/", files=[("files", pdf_part(unico))])

    assert response.status_code == 400
    assert "At least 2 PDF files" in response.text
    assert list(temp_dir.iterdir()) == []
