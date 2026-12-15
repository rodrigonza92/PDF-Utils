"""Tests for the /rotate endpoint."""

from conftest import display_size, open_pdf, pdf_part


def test_rotate_single_page_changes_its_dimensions(client, make_pdf) -> None:
    source = make_pdf(pages=2, name="rotate.pdf", size=(300, 400))

    response = client.post(
        "/rotate/",
        files={"file": pdf_part(source)},
        data={"rotation": 90, "page_number": 0},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")

    rotated = open_pdf(response.content)
    assert len(rotated.pages) == 2
    # Page numbers are 0-based: page 0 is rotated, page 1 is untouched.
    assert display_size(rotated.pages[0]) == (400.0, 300.0)
    assert display_size(rotated.pages[1]) == (300.0, 400.0)
    rotated.close()


def test_rotate_all_pages_keeps_page_count(client, make_pdf) -> None:
    source = make_pdf(pages=3, name="rotate_all.pdf", size=(300, 400))

    response = client.post(
        "/rotate/",
        files={"file": pdf_part(source)},
        data={"rotation": 180, "page_number": -1},
    )

    assert response.status_code == 200

    rotated = open_pdf(response.content)
    assert len(rotated.pages) == 3
    for page in rotated.pages:
        assert display_size(page) == (300.0, 400.0)
    rotated.close()
