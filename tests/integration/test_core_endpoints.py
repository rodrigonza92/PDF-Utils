"""Integration tests for API endpoints.

All tests assume the application can import successfully.
For full end-to-end tests, run against a running container.
"""

import pytest


# ==================================================================
# Health endpoint
# ==================================================================

class TestHealthEndpoint:
    """GET /health"""

    def test_health_returns_200(self, client):
        """Health endpoint should return 200 with status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "app" in data
        assert data["app"] == "PDF Utils - Web"


# ==================================================================
# Compress
# ==================================================================

class TestCompressEndpoint:
    """POST /compress/"""

    def test_compress_pdf_success(self, client, sample_pdf_bytes):
        """Should compress a PDF and return the compressed file."""
        response = client.post(
            "/compress/",
            files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert_pdf_success(response)

    def test_compress_rejects_invalid_file(self, client):
        """Should reject non-PDF uploads."""
        response = client.post(
            "/compress/",
            files={"file": ("test.txt", b"not a pdf", "text/plain")},
        )
        assert response.status_code == 415

    def test_compress_rejects_oversized_file(self, client, monkeypatch):
        """Should reject files exceeding size limit."""
        from app.config.settings import settings
        monkeypatch.setattr(settings, "max_file_size", 100)

        big_pdf = b"%PDF-1.4 " + b"x" * 200
        response = client.post(
            "/compress/",
            files={"file": ("big.pdf", big_pdf, "application/pdf")},
        )
        assert response.status_code in (400, 413)


# ==================================================================
# Merge
# ==================================================================

class TestMergeEndpoint:
    """POST /merge/"""

    def test_merge_two_pdfs(self, client, sample_pdf_bytes):
        """Should merge two PDFs."""
        response = client.post(
            "/merge/",
            files=[
                ("files", ("a.pdf", sample_pdf_bytes, "application/pdf")),
                ("files", ("b.pdf", sample_pdf_bytes, "application/pdf")),
            ],
        )
        assert_pdf_success(response)

    def test_merge_single_file_is_rejected(self, client, sample_pdf_bytes):
        """One file is not a merge: the endpoint requires at least two."""
        response = client.post(
            "/merge/",
            files=[("files", ("only.pdf", sample_pdf_bytes, "application/pdf"))],
        )
        assert response.status_code == 400
        assert "2 PDF files are required" in response.text


# ==================================================================
# PDF to Text
# ==================================================================

class TestPdfToTextEndpoint:
    """POST /pdf-to-text/"""

    def test_pdf_to_text(self, client, sample_pdf_bytes):
        """Should extract text from PDF."""
        response = client.post(
            "/pdf-to-text/",
            files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert response.status_code == 200
        assert "TEXTO-CONOCIDO-1" in response.text


# ==================================================================
# Rotate
# ==================================================================

class TestRotateEndpoint:
    """POST /rotate/"""

    def test_rotate_pdf(self, client, sample_pdf_bytes):
        """Should rotate PDF pages."""
        response = client.post(
            "/rotate/",
            files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")},
            data={"rotation": 90, "page_number": 1},
        )
        assert_pdf_success(response)


# ==================================================================
# Unlock
# ==================================================================

class TestUnlockEndpoint:
    """POST /unlock/"""

    def test_unlock_pdf_no_password(self, client, sample_pdf_bytes):
        """Should unlock a PDF (no password needed)."""
        response = client.post(
            "/unlock/",
            files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert_pdf_success(response)


# ==================================================================
# Delete pages
# ==================================================================

class TestDeletePagesEndpoint:
    """POST /delete-pages/"""

    @pytest.mark.parametrize("mode,params", [
        ("single", {"page_number": 1}),
        ("range", {"from_page": 1, "to_page": 2}),
        ("multiple", {"pages": "1,3"}),
    ])
    def test_delete_pages_success(self, client, sample_pdf_multipage, mode, params):
        """Should delete pages in all modes."""
        with open(sample_pdf_multipage, "rb") as f:
            payload = {"file": ("multipage.pdf", f, "application/pdf"), "mode": mode}
            payload.update(params)
            response = client.post("/delete-pages/", data=params, files=[
                ("file", ("multipage.pdf", f, "application/pdf")),
            ])
            # Re-open due to read-once
            f.seek(0)
            response = client.post(
                "/delete-pages/",
                data={"mode": mode, **params},
                files={"file": ("multipage.pdf", f, "application/pdf")},
            )
        assert_pdf_success(response)

    def test_delete_pages_missing_page_number(self, client, sample_pdf_bytes):
        """Should fail with descriptive error when page_number is missing for single mode."""
        response = client.post(
            "/delete-pages/",
            data={"mode": "single"},
            files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert response.status_code == 400
        assert "page_number is required" in response.json()["detail"].lower()


# ==================================================================
# Helpers
# ==================================================================

def assert_pdf_success(response) -> None:
    """Assert response is a successful PDF."""
    assert response.status_code == 200, (
        f"Expected 200, got {response.status_code}: {response.text[:200]}"
    )
    assert response.headers["content-type"] in (
        "application/pdf", "application/octet-stream"
    ), f"Unexpected content-type: {response.headers['content-type']}"
    assert len(response.content) > 0
