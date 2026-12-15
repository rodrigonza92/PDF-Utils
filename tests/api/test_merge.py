import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_merge_pdfs_insufficient_files():
    """Test merge with less than 2 files"""
    response = client.post(
        "/merge/",
        files={"files": ("test.pdf", b"%PDF-1.4\n%", "application/pdf")},
    )
    assert response.status_code == 400
    assert "At least 2 PDF files" in response.json()["detail"]


def test_merge_pdfs_happy_path(monkeypatch):
    """Test successful PDF merge"""
    # Create temporary input files
    input_file1 = Path(tempfile.NamedTemporaryFile(suffix=".pdf", delete=False).name)
    input_file2 = Path(tempfile.NamedTemporaryFile(suffix=".pdf", delete=False).name)
    output_file = Path(tempfile.NamedTemporaryFile(suffix=".pdf", delete=False).name)

    input_file1.write_bytes(b"%PDF-1.4\n%")
    input_file2.write_bytes(b"%PDF-1.4\n%")

    async def mock_validate(file, fm):
        return input_file1

    monkeypatch.setattr(
        "app.api.routes.merge.validate_pdf_upload",
        mock_validate,
    )

    def fake_merge_pdfs(input_pdfs, output_pdf):
        output_pdf.write_bytes(b"%PDF-1.4\n%merged content")

    monkeypatch.setattr(
        "app.api.routes.merge.merge_pdfs",
        fake_merge_pdfs,
    )

    response = client.post(
        "/merge/",
        files=[
            ("files", ("test1.pdf", b"%PDF-1.4\n%", "application/pdf")),
            ("files", ("test2.pdf", b"%PDF-1.4\n%", "application/pdf")),
        ],
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "merged.pdf" in response.headers.get("content-disposition", "")

    # Cleanup
    input_file1.unlink(missing_ok=True)
    input_file2.unlink(missing_ok=True)
    output_file.unlink(missing_ok=True)