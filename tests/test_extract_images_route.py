"""Tests for the /extract-images/ route.

The route is asserted on the effect a user can see: posting a PDF that holds one
image returns a ZIP that really contains that image (member list and PNG magic
bytes), not just a success status code.
"""

import io
import zipfile

import pymupdf

from conftest import pdf_part


def test_extract_images_returns_at_least_one_image(client, make_pdf, make_png) -> None:
    source = make_pdf(pages=1, name="con_imagen.pdf")
    png = make_png(name="foto.png")

    # Insert the PNG into the single page of a copy of the source PDF.
    final = source.with_name("con_imagen_final.pdf")
    document = pymupdf.open(str(source))
    page = document[0]
    page.insert_image(pymupdf.Rect(20, 20, 140, 100), filename=str(png))
    document.save(str(final))
    document.close()

    response = client.post("/extract-images/", files={"file": pdf_part(final)})

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["X-Image-Count"] == "1"

    # The ZIP really carries the image: at least one member, PNG magic bytes.
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        members = archive.namelist()
        assert len(members) >= 1, members
        image_bytes = archive.read(members[0])
    assert image_bytes[:8] == b"\x89PNG\r\n\x1a\n"
