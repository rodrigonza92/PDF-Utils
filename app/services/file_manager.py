"""File manager service.

Handles temporary file operations, validation, and cleanup.
"""

from pathlib import Path
from typing import Optional
from fastapi import HTTPException, UploadFile, status
import aiofiles
import logging
import shutil

from ..config.settings import settings
from ..core.common import sanitize_filename

logger = logging.getLogger(__name__)

# Uploads are copied in bounded chunks so a large request never lands whole in
# memory. The limit is still enforced while reading: multipart metadata is not
# trusted as the sole size check.
UPLOAD_CHUNK_SIZE = 1024 * 1024


class FileManager:
    """Manages temporary files for PDF processing.
    
    This class handles:
    - Saving uploaded files to temporary directories
    - Validating file sizes
    - Creating temporary directories
    - Cleaning up temporary files
    """
    
    def __init__(self, temp_dir: Optional[Path] = None):
        """Initialize FileManager.
        
        Args:
            temp_dir: Custom temporary directory (uses settings.temp_dir if None)
        """
        self.temp_dir = temp_dir or settings.temp_dir
        self._ensure_temp_dir()
    
    def _ensure_temp_dir(self) -> None:
        """Ensure temporary directory exists."""
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    async def save_upload_file(self, upload_file: UploadFile) -> Path:
        """Save an uploaded file to temporary directory using bounded reads.

        Args:
            upload_file: FastAPI UploadFile object

        Returns:
            Path to the saved file

        Raises:
            HTTPException: If the upload exceeds settings.max_file_size
            RuntimeError: If writing the upload fails
        """
        # Validate declared size first (cheap rejection).
        if upload_file.size and upload_file.size > settings.max_file_size:
            # 413, no 500: el archivo es del cliente. Se responde aca porque este es el
            # punto que conoce el limite; las rutas dejan pasar la HTTPException.
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"File too large: {upload_file.size} bytes "
                    f"(max: {settings.max_file_size} bytes)"
                ),
            )

        # Sanitize filename
        filename = sanitize_filename(upload_file.filename or "uploaded_file")
        file_path = self.temp_dir / filename
        counter = 1
        while file_path.exists():
            file_path = self.temp_dir / f"{Path(filename).stem}_{counter}{Path(filename).suffix}"
            counter += 1

        return await self.save_upload_file_at(upload_file, file_path)

    async def save_upload_file_at(
        self, upload_file: UploadFile, file_path: Path
    ) -> Path:
        """Stream an upload into ``file_path``, aborting as soon as it is too large.

        The declared ``upload_file.size`` is only a fast-path hint; the real
        limit is enforced from the bytes actually read, in chunks of at most
        ``UPLOAD_CHUNK_SIZE``. A rejected or failed copy never leaves a partial
        file behind.
        """
        limit = settings.max_file_size
        declared_size = upload_file.size
        if declared_size and declared_size > limit:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"File too large: {declared_size} bytes "
                    f"(max: {limit} bytes)"
                ),
            )

        total = 0
        try:
            async with aiofiles.open(file_path, 'wb') as destination:
                while True:
                    chunk = await upload_file.read(UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=(
                                f"File too large: exceeds {limit} bytes "
                                f"(max: {limit} bytes)"
                            ),
                        )
                    await destination.write(chunk)
        except HTTPException:
            file_path.unlink(missing_ok=True)
            raise
        except Exception as e:
            file_path.unlink(missing_ok=True)
            raise RuntimeError(f"Failed to save file: {e}") from e

        return file_path
    
    def validate_file_size(self, file_path: Path) -> None:
        """Validate that a file is within size limits.
        
        Args:
            file_path: Path to the file to validate
            
        Raises:
            ValueError: If file is too large
        """
        file_size = file_path.stat().st_size
        if file_size > settings.max_file_size:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"File too large: {file_size} bytes "
                    f"(max: {settings.max_file_size} bytes)"
                ),
            )
    
    def create_temp_directory(self, prefix: str = "pdf_utils_") -> Path:
        """Create a new temporary directory.
        
        Args:
            prefix: Prefix for the directory name
            
        Returns:
            Path to the created directory
        """
        import tempfile
        temp_dir = Path(tempfile.mkdtemp(prefix=prefix, dir=self.temp_dir))
        return temp_dir
    
    def cleanup_temp_files(self, temp_dir: Optional[Path] = None) -> None:
        """Clean up temporary files in a directory.
        
        Args:
            temp_dir: Directory to clean (uses self.temp_dir if None)
        """
        target_dir = temp_dir or self.temp_dir
        
        if not target_dir.exists():
            return
        
        try:
            # Remove all files in the directory
            for file_path in target_dir.iterdir():
                if file_path.is_file():
                    file_path.unlink()
                elif file_path.is_dir():
                    # Recursively remove subdirectories
                    import shutil
                    shutil.rmtree(file_path)
        except Exception as e:
            # Log error but don't fail
            logger.warning(f"Failed to cleanup temp files: {e}")

    def delete_paths(self, *paths: Path) -> None:
        """Delete specific temporary paths.

        Args:
            *paths: Paths to delete.
        """
        for path in paths:
            try:
                if path.exists():
                    path.unlink()
            except OSError as e:
                logger.warning(f"Failed to delete temp file {path}: {e}")
    
    def get_temp_dir(self, prefix: str = "pdf_utils_") -> Path:
        """Create a new temporary directory (alias for create_temp_directory).
        
        Args:
            prefix: Prefix for the directory name
            
        Returns:
            Path to the created directory
        """
        return self.create_temp_directory(prefix)
    
    def get_temp_path(self, filename: str) -> Path:
        """Get a path in the temporary directory.
        
        Args:
            filename: Name of the file
            
        Returns:
            Path to the file in temp directory
        """
        return self.temp_dir / filename


def cleanup_workspace(workspace: Path, *inputs: Path) -> None:
    """Delete a per-request workspace and the uploads that fed it.

    Meant to run as a Starlette BackgroundTask, after the response is sent.

    Args:
        workspace: Directory created by ``FileManager.get_temp_dir``
        *inputs: Files saved in the shared temp directory for this request
    """
    shutil.rmtree(workspace, ignore_errors=True)
    for path in inputs:
        if not path:
            continue
        try:
            Path(path).unlink(missing_ok=True)
        except OSError as e:
            logger.warning(f"Failed to delete temp file {path}: {e}")
