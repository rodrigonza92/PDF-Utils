"""Tests for the /split-pages endpoint (grid split)."""

from conftest import open_pdf, pdf_part


def test_split_pages_grid_multiplies_page_count(client, make_pdf) -> None:
    source = make_pdf(pages=3, name="grid.pdf")

    response = client.post(
        "/split-pages/",
        files={"file": pdf_part(source)},
        data={"rows": 2, "columns": 2},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")

    split = open_pdf(response.content)
    assert len(split.pages) == 12  # 3 pages x (2 rows x 2 columns)
    split.close()
