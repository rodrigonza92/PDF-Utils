"""Tests for the /merge endpoint."""

from conftest import open_pdf, pdf_part


def test_merge_output_has_sum_of_pages(client, make_pdf) -> None:
    first = make_pdf(pages=3, name="first.pdf")
    second = make_pdf(pages=2, name="second.pdf")

    response = client.post(
        "/merge/",
        files=[("files", pdf_part(first)), ("files", pdf_part(second))],
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")

    merged = open_pdf(response.content)
    assert len(merged.pages) == 5
    merged.close()


def test_merge_requires_at_least_two_files(client, make_pdf) -> None:
    single = make_pdf(pages=1, name="only.pdf")

    response = client.post("/merge/", files=[("files", pdf_part(single))])

    assert response.status_code == 400
    assert "At least 2" in response.json()["detail"]
