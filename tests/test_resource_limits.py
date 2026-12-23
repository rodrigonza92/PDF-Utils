"""Regression tests for PU-02: resource exhaustion on uploads and heavy conversions."""

import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException

from conftest import pdf_part
from app.config.settings import settings
from app.core.heavy_conversion import (
    get_heavy_conversion_limiter,
    get_heavy_rate_limiter,
    reset_heavy_conversion_limiter,
    reset_heavy_rate_limiter,
)
from app.services.file_manager import UPLOAD_CHUNK_SIZE, FileManager


class _ChunkedUpload:
    """Minimal UploadFile double that yields bounded chunks."""

    def __init__(self, chunks, *, filename="big.pdf", size=None):
        self._chunks = list(chunks)
        self._index = 0
        self.filename = filename
        self.size = size
        self.requested_sizes = []
        self.returned_bytes = 0

    async def read(self, size=-1):
        self.requested_sizes.append(size)
        if self._index >= len(self._chunks):
            return b""
        chunk = self._chunks[self._index]
        self._index += 1
        self.returned_bytes += len(chunk)
        return chunk


class TestStreamingUploads:
    """Uploads are copied chunk by chunk and capped while streaming."""

    @pytest.mark.asyncio
    async def test_oversized_upload_aborts_mid_stream_without_partial_file(
        self, file_manager: FileManager, monkeypatch
    ):
        monkeypatch.setattr(settings, "max_file_size", 100)
        upload = _ChunkedUpload([b"x" * 60] * 20, filename="big.pdf", size=None)

        with pytest.raises(HTTPException) as error:
            await file_manager.save_upload_file(upload)

        assert error.value.status_code == 413
        assert "File too large" in error.value.detail
        # Stopped as soon as the second chunk crossed the limit, long before EOF.
        assert len(upload.requested_sizes) == 2
        assert upload.returned_bytes == 120
        assert all(size <= UPLOAD_CHUNK_SIZE for size in upload.requested_sizes)
        assert list(file_manager.temp_dir.iterdir()) == []

    @pytest.mark.asyncio
    async def test_upload_within_limit_is_copied_in_bounded_chunks(
        self, file_manager: FileManager, monkeypatch
    ):
        monkeypatch.setattr(settings, "max_file_size", 200)
        payload = [b"a" * 40, b"b" * 40, b"c" * 40]
        upload = _ChunkedUpload(payload, filename="ok.pdf", size=None)

        path = await file_manager.save_upload_file(upload)

        assert path.read_bytes() == b"".join(payload)
        assert len(upload.requested_sizes) == len(payload) + 1
        assert all(0 < size <= UPLOAD_CHUNK_SIZE for size in upload.requested_sizes)


def test_route_rejects_oversized_upload_and_leaves_no_temp_files(
    client, temp_dir: Path, monkeypatch
):
    monkeypatch.setattr(settings, "max_file_size", 64)
    payload = b"%PDF-1.4\n" + b"x" * 200

    response = client.post(
        "/compress/",
        files={"file": ("big.pdf", payload, "application/pdf")},
    )

    assert response.status_code == 413, response.text
    assert "too large" in response.json()["detail"].lower()
    assert list(temp_dir.iterdir()) == []


def test_busy_heavy_conversion_returns_503_and_releases_slot(
    client, make_pdf, temp_dir: Path, monkeypatch
):
    monkeypatch.setattr(settings, "heavy_conversion_max_concurrency", 1)
    reset_heavy_conversion_limiter()
    limiter = get_heavy_conversion_limiter()
    assert asyncio.run(limiter.try_acquire()) is True

    try:
        source = make_pdf(pages=2, name="busy.pdf")
        response = client.post("/compress/", files={"file": pdf_part(source)})
        assert response.status_code == 503, response.text
        detail = response.json()["detail"].lower()
        assert "busy" in detail
        assert "error" not in detail and "traceback" not in detail
        assert list(temp_dir.iterdir()) == []
    finally:
        limiter.release()

    # A normal conversion still works and releases its slot afterwards.
    source = make_pdf(pages=2, name="normal.pdf")
    response = client.post("/compress/", files={"file": pdf_part(source)})
    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"
    assert limiter.active == 0
    assert list(temp_dir.iterdir()) == []

    # The slot is free again, so another sequential request succeeds too.
    response = client.post("/compress/", files={"file": pdf_part(source)})
    assert response.status_code == 200, response.text
    assert limiter.active == 0


def test_failed_heavy_conversion_releases_slot(
    client, temp_dir: Path, make_pdf, monkeypatch
):
    monkeypatch.setattr(settings, "heavy_conversion_max_concurrency", 1)
    reset_heavy_conversion_limiter()
    limiter = get_heavy_conversion_limiter()
    broken = temp_dir.parent / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4\nnot a valid pdf\n")

    failed = client.post("/compress/", files={"file": pdf_part(broken)})
    assert failed.status_code >= 400, failed.text
    assert limiter.active == 0
    assert list(temp_dir.iterdir()) == []

    source = make_pdf(pages=1, name="after_failure.pdf")
    ok = client.post("/compress/", files={"file": pdf_part(source)})
    assert ok.status_code == 200, ok.text
    assert limiter.active == 0


def test_heavy_conversion_endpoints_have_stricter_rate_limit(
    client, make_pdf, temp_dir: Path, monkeypatch
):
    monkeypatch.setattr(settings, "enable_rate_limiting", True)
    monkeypatch.setattr(settings, "heavy_rate_limit_requests", 2)
    monkeypatch.setattr(settings, "heavy_rate_limit_period", 60)
    reset_heavy_rate_limiter()
    get_heavy_rate_limiter()
    source = make_pdf(pages=1, name="rate.pdf")
    try:
        first = client.post("/compress/", files={"file": pdf_part(source)})
        second = client.post("/compress/", files={"file": pdf_part(source)})
        third = client.post("/compress/", files={"file": pdf_part(source)})

        assert first.status_code == 200, first.text
        assert second.status_code == 200, second.text
        assert third.status_code == 429, third.text
        assert "retry-after" in third.headers
        assert "rate limit" in third.json()["detail"].lower()
        assert list(temp_dir.iterdir()) == []
    finally:
        reset_heavy_rate_limiter()
