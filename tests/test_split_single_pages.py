"""Tests for the /split-single-pages endpoint."""

import io
import zipfile

from conftest import open_pdf, pdf_part


def test_split_single_pages_returns_one_pdf_per_page(client, make_pdf) -> None:
    source = make_pdf(pages=4, name="single.pdf")

    response = client.post("/split-single-pages/", files={"file": pdf_part(source)})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert len(names) == 4

        for name in names:
            page_pdf = open_pdf(archive.read(name))
            assert len(page_pdf.pages) == 1
            page_pdf.close()
