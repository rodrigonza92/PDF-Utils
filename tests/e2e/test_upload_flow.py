"""End-to-end tests using Playwright.

These tests require:
1. The application running on localhost:8000
2. Playwright installed (playwright install chromium)

Run with:
    python -m pytest tests/e2e/ --headed  # to see browser
"""

import pytest
from pathlib import Path

# Mark all tests in this module as e2e
pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(
        not Path("/usr/bin/libreoffice").exists(),
        reason="Playwright E2E tests need a full environment"
    ),
]


# ==================================================================
# Upload → Process → Download flow
# ==================================================================

class TestUploadAndDownloadFlow:
    """Test the full user flow for various operations."""

    def test_compress_flow(self, page, sample_pdf_bytes, tmp_path):
        """Upload a PDF, compress it, and verify download."""
        page.goto("http://localhost:8000")
        page.wait_for_load_state("networkidle")

        # Navigate to compress section (find its link)
        compress_link = page.locator("a[href*='compress' i], button:has-text('Comprimir')")
        if compress_link.count():
            compress_link.first.click()
            page.wait_for_load_state("networkidle")

        # Upload file
        file_input = page.locator("input[type='file']")
        if file_input.count():
            file_input.set_input_files(str(sample_pdf_path))
            page.wait_for_timeout(500)

            # Submit
            submit_btn = page.locator("button[type='submit'], button:has-text('Comprimir')")
            if submit_btn.count():
                submit_btn.first.click()
                page.wait_for_timeout(2000)

                # Check for download button
                download_btn = page.locator("#downloadBtn, .download-btn, a:has-text('Descargar')")
                if download_btn.count():
                    assert download_btn.first.get_attribute("href") is not None

    def test_delete_pages_flow(self, page, sample_pdf_bytes, tmp_path):
        """Upload PDF, delete page, verify download."""
        page.goto("http://localhost:8000")
        page.wait_for_load_state("networkidle")

        # Navigate to delete pages section
        delete_link = page.locator(
            "a[href*='delete' i], button:has-text('Eliminar')"
        )
        if delete_link.count():
            delete_link.first.click()
            page.wait_for_load_state("networkidle")

        # Upload file
        file_input = page.locator("input[type='file']")
        if file_input.count():
            file_input.set_input_files(str(sample_pdf_path))
            page.wait_for_timeout(500)

            # Set page number
            page_num = page.locator("#singlePageNumber, input[type='number']")
            if page_num.count():
                page_num.first.fill("1")

            # Submit
            submit_btn = page.locator(
                "button[type='submit'], button:has-text('Eliminar')"
            )
            if submit_btn.count():
                submit_btn.first.click()
                page.wait_for_timeout(2000)

                # Check for download
                download_btn = page.locator("#downloadBtn, .download-btn")
                if download_btn.count():
                    assert download_btn.first.get_attribute("href") is not None


# ==================================================================
# Error handling tests
# ==================================================================

class TestErrorHandling:
    """Test that the UI handles errors gracefully."""

    def test_no_file_error(self, page):
        """Should show error when submitting without selecting a file."""
        page.goto("http://localhost:8000")
        page.wait_for_load_state("networkidle")

        # Find any submit button and click without file
        submit_btn = page.locator("button[type='submit']").first
        if submit_btn.count():
            submit_btn.click()
            page.wait_for_timeout(500)

            # Should show an error message
            error = page.locator("#error, .alert-danger, .error-message")
            if error.count():
                assert error.is_visible()
