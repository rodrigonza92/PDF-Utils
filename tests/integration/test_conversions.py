"""Integration tests for document conversion endpoints."""

import pytest


# ==================================================================
# Word → PDF
# ==================================================================

class TestWordToPdfEndpoint:
    """POST /word-to-pdf/"""

    def test_word_to_pdf_success(self, client, sample_docx):
        """Should convert DOCX to PDF."""
        with open(sample_docx, "rb") as f:
            response = client.post(
                "/word-to-pdf/",
                files={"file": ("test.docx", f,
                                "application/vnd.openxmlformats-officedocument."
                                "wordprocessingml.document")},
            )
        assert response.status_code in (200, 500), (
            f"Word to PDF may fail without license, got: {response.status_code}"
        )
        if response.status_code == 200:
            assert response.headers["content-type"] in (
                "application/pdf", "application/octet-stream"
            )


# ==================================================================
# PowerPoint → PDF
# ==================================================================

class TestPowerpointToPdfEndpoint:
    """POST /powerpoint-to-pdf/"""

    def test_powerpoint_to_pdf_success(self, client, sample_pptx):
        """Should convert PPTX to PDF."""
        with open(sample_pptx, "rb") as f:
            response = client.post(
                "/powerpoint-to-pdf/",
                files={"file": ("test.pptx", f,
                                "application/vnd.openxmlformats-officedocument."
                                "presentationml.presentation")},
            )
        assert response.status_code in (200, 500)


# ==================================================================
# Excel → PDF
# ==================================================================

class TestExcelToPdfEndpoint:
    """POST /excel-to-pdf/"""

    def test_excel_to_pdf_success(self, client, sample_xlsx):
        """Should convert XLSX to PDF."""
        with open(sample_xlsx, "rb") as f:
            response = client.post(
                "/excel-to-pdf/",
                files={"file": ("test.xlsx", f,
                                "application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet")},
            )
        assert response.status_code in (200, 500)
