"""Tests for the /images endpoint (images to PDF)."""

from conftest import image_part, open_pdf


def test_single_image_becomes_one_page_pdf(client, make_png) -> None:
    image = make_png(name="photo.png")

    response = client.post("/images/", files=[("files", image_part(image))])

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")

    converted = open_pdf(response.content)
    assert len(converted.pages) == 1
    converted.close()


def test_two_images_become_two_pages(client, make_png) -> None:
    first = make_png(color=(10, 200, 10))
    second = make_png(color=(10, 10, 200))

    response = client.post(
        "/images/",
        files=[("files", image_part(first)), ("files", image_part(second))],
    )

    assert response.status_code == 200

    converted = open_pdf(response.content)
    assert len(converted.pages) == 2
    converted.close()
