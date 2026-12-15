"""PDF unlock API route.

Handles PDF unlock requests.
"""

from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.unlock import unlock_pdf
from ...core.exceptions import PDFEncryptedError, PDFProcessingError
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager
from ...api.schemas import ErrorResponse
from ...config.settings import settings

router = APIRouter(prefix="/unlock", tags=["unlock"])


@router.post("/")
async def unlock_pdf_endpoint(
    file: UploadFile = File(..., description="PDF file to unlock"),
    password: str | None = Form(None, description="Password of the PDF, when protected"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Unlock a password-protected PDF.
    
    Args:
        file: Uploaded PDF file
        password: Password of the PDF, when it is protected
        file_manager: FileManager instance
        
    Returns:
        FileResponse with unlocked PDF
        
    Raises:
        HTTPException: If unlocking fails (400 for password problems)
    """
    # The file cannot be validated by opening it without a password: a
    # protected PDF must reach unlock_pdf with the supplied password instead.
    if file.content_type not in settings.allowed_pdf_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type: {file.content_type}",
        )

    input_path: Path | None = None
    workspace: Path | None = None

    workspace = None
    pending = True
    input_path = None
    try:
        input_path = await file_manager.save_upload_file(file)
        file_manager.validate_file_size(input_path)

        workspace = file_manager.get_temp_dir("unlock")
        output_path = workspace / f"unlocked_{input_path.stem}.pdf"

        unlock_pdf(input_path, output_path, password)
        file_size = output_path.stat().st_size

        pending = False
        return FileResponse(
            path=str(output_path),
            filename=f"unlocked_{input_path.name}",
            media_type="application/pdf",
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            headers={
                "X-File-Size": str(file_size),
                "X-Original-Size": str(input_path.stat().st_size),
            }
        )
    except HTTPException:
        raise
    except PDFEncryptedError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        ) from e
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        ) from e
    except PDFProcessingError as e:
        # A document that cannot be parsed is a client problem, not a server one.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unlock failed: {str(e)}"
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unlock failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
