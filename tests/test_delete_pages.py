"""Tests for the /delete-pages endpoint."""

from conftest import open_pdf, pdf_part


def test_delete_single_page_lowers_page_count(client, make_pdf) -> None:
    source = make_pdf(pages=4, name="delete.pdf")

    response = client.post(
        "/delete-pages/",
        files={"file": pdf_part(source)},
        data={"mode": "single", "page_number": 2},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")

    result = open_pdf(response.content)
    assert len(result.pages) == 3
    result.close()


def test_delete_range_lowers_page_count(client, make_pdf) -> None:
    source = make_pdf(pages=5, name="delete_range.pdf")

    response = client.post(
        "/delete-pages/",
        files={"file": pdf_part(source)},
        data={"mode": "range", "from_page": 2, "to_page": 3},
    )

    assert response.status_code == 200

    result = open_pdf(response.content)
    assert len(result.pages) == 3
    result.close()
