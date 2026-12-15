"""Tests for the /attach/ route.

The route is asserted on the effect a user can see: the attached file really
travels inside the returned PDF -- a FileAttachment annotation on the
requested page carries the uploaded file's name and a readable copy of its
content -- not just a 200 status.
"""

import pymupdf

from conftest import pdf_part


def test_attach_embeds_the_file_inside_the_returned_pdf(client, make_pdf) -> None:
    source = make_pdf(pages=2, name="principal.pdf")
    # A one-page PDF whose text identifies it once it is inside the result.
    anexo = make_pdf(pages=1, name="anexo.pdf")

    response = client.post(
        "/attach/",
        files={
            "main_file": pdf_part(source),
            "attachment_file": pdf_part(anexo),
        },
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:4] == b"%PDF"
    assert response.headers["x-attachment-name"] == "anexo.pdf"

    with pymupdf.open(stream=response.content, filetype="pdf") as document:
        # The uploaded document survives page for page.
        assert document.page_count == 2
        first_page = document[0]
        assert "TEXTO-CONOCIDO-1" in first_page.get_text()
        assert "TEXTO-CONOCIDO-2" in document[1].get_text()

        # The attachment rides on a FileAttachment annotation of the requested
        # page (page 0 by default), under the uploaded file's name.
        annotations = list(first_page.annots())
        assert len(annotations) == 1
        annotation = annotations[0]
        assert annotation.type[1] == "FileAttachment"
        assert annotation.file_info["filename"] == "anexo.pdf"

        # And the annotation really carries the attached document's content.
        payload = annotation.get_file()
        assert payload[:4] == b"%PDF"
        with pymupdf.open(stream=payload, filetype="pdf") as attached:
            assert attached.page_count == 1
            assert "TEXTO-CONOCIDO-1" in attached[0].get_text()

        # Only the requested page carries the attachment.
        assert list(document[1].annots()) == []


def test_attach_leaves_no_temporary_files(client, make_pdf, temp_dir) -> None:
    """The route must not create more workspaces than it cleans.

    One request creates one workspace: the uploaded pair and the result live
    together in it, and the cleanup removes it whole. A second workspace would
    be orphaned with the uploaded file inside, outliving the request.
    """
    source = make_pdf(pages=1, name="principal.pdf")
    anexo = make_pdf(pages=1, name="anexo.pdf")

    response = client.post(
        "/attach/",
        files={
            "main_file": pdf_part(source),
            "attachment_file": pdf_part(anexo),
        },
    )

    assert response.status_code == 200, response.text
    assert list(temp_dir.iterdir()) == []
