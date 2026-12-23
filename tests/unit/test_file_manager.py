"""Unit tests for FileManager service."""

from pathlib import Path
import tempfile

import pytest

from app.services.file_manager import FileManager


class TestFileManagerInit:
    """FileManager initialization."""

    def test_default_temp_dir(self):
        """Should use settings.temp_dir by default."""
        fm = FileManager()
        assert fm.temp_dir is not None

    def test_custom_temp_dir(self, tmp_path: Path):
        """Should accept and create a custom temp directory."""
        custom = tmp_path / "custom_temp"
        fm = FileManager(temp_dir=custom)
        assert fm.temp_dir == custom
        assert custom.exists()


class TestFileManagerSaveUpload:
    """FileManager.save_upload_file."""

    @pytest.mark.asyncio
    async def test_save_file(self, file_manager: FileManager, sample_pdf_bytes: bytes):
        """Should save a file and return its path."""
        from unittest.mock import AsyncMock, MagicMock

        mock_file = MagicMock()
        mock_file.filename = "test.pdf"
        mock_file.size = len(sample_pdf_bytes)
        mock_file.read = AsyncMock(side_effect=[sample_pdf_bytes, b""])

        path = await file_manager.save_upload_file(mock_file)
        assert path.exists()
        assert path.name == "test.pdf"
        assert path.read_bytes() == sample_pdf_bytes

    @pytest.mark.asyncio
    async def test_save_file_renames_on_conflict(
        self, file_manager: FileManager, sample_pdf_bytes: bytes
    ):
        """Should add a counter suffix if file already exists."""
        from unittest.mock import AsyncMock, MagicMock

        # Create existing file
        existing = file_manager.temp_dir / "test.pdf"
        existing.write_bytes(b"existing")

        mock_file = MagicMock()
        mock_file.filename = "test.pdf"
        mock_file.size = len(sample_pdf_bytes)
        mock_file.read = AsyncMock(side_effect=[sample_pdf_bytes, b""])

        path = await file_manager.save_upload_file(mock_file)
        assert path.exists()
        assert path.name != "test.pdf"
        assert "_1" in path.stem

    @pytest.mark.asyncio
    async def test_rejects_oversized_file(
        self, file_manager: FileManager, monkeypatch
    ):
        """Should reject uploads over max_file_size with HTTP 413."""
        from unittest.mock import AsyncMock, MagicMock
        from fastapi import HTTPException
        from app.config.settings import settings

        # Temporarily reduce limit
        monkeypatch.setattr(settings, "max_file_size", 100)

        mock_file = MagicMock()
        mock_file.filename = "big.pdf"
        mock_file.size = 9999

        with pytest.raises(HTTPException) as error:
            await file_manager.save_upload_file(mock_file)
        assert error.value.status_code == 413
        assert "File too large" in error.value.detail


class TestFileManagerGetTempDir:
    """FileManager.get_temp_dir."""

    def test_get_temp_dir_creates_directory(self, file_manager: FileManager):
        """Should create and return a new temp subdirectory."""
        temp_dir = file_manager.get_temp_dir()
        assert temp_dir.exists()
        assert temp_dir.is_dir()
        assert temp_dir.parent == file_manager.temp_dir

    def test_get_temp_dir_with_custom_prefix(self, file_manager: FileManager):
        """Should accept a custom prefix."""
        temp_dir = file_manager.get_temp_dir("my_prefix_")
        assert temp_dir.name.startswith("my_prefix_")

    def test_get_temp_dir_is_alias_for_create_temp_directory(
        self, file_manager: FileManager
    ):
        """get_temp_dir and create_temp_directory should behave identically."""
        from_alias = file_manager.get_temp_dir("alias_")
        from_direct = file_manager.create_temp_directory("direct_")
        assert from_alias.exists()
        assert from_direct.exists()


class TestFileManagerCleanup:
    """FileManager cleanup methods."""

    def test_cleanup_temp_files(self, file_manager: FileManager):
        """Should delete all files in temp directory."""
        (file_manager.temp_dir / "keep.pdf").write_bytes(b"keep")
        sub = file_manager.get_temp_dir()
        (sub / "nested.txt").write_bytes(b"nested")

        file_manager.cleanup_temp_files()
        assert not (file_manager.temp_dir / "keep.pdf").exists()
        # Subdirectory should also be cleaned
        assert list(file_manager.temp_dir.iterdir()) == []

    def test_delete_paths(self, file_manager: FileManager):
        """Should delete specific paths."""
        p1 = file_manager.temp_dir / "a.pdf"
        p2 = file_manager.temp_dir / "b.pdf"
        p1.write_bytes(b"a")
        p2.write_bytes(b"b")

        file_manager.delete_paths(p1, p2)
        assert not p1.exists()
        assert not p2.exists()

    def test_delete_paths_nonexistent(self, file_manager: FileManager):
        """Deleting a nonexistent path should not error."""
        p = file_manager.temp_dir / "nope.pdf"
        file_manager.delete_paths(p)  # should not raise


class TestFileManagerGetTempPath:
    """FileManager.get_temp_path."""

    def test_get_temp_path(self, file_manager: FileManager):
        """Should return a path in the temp directory."""
        path = file_manager.get_temp_path("output.pdf")
        assert path == file_manager.temp_dir / "output.pdf"
        assert not path.exists()  # does not create the file
