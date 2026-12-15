"""Text to PDF conversion API route.

Handles text to PDF conversion requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.exceptions import UnprocessableInputError
from ...core.text_to_pdf_open import text_to_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager

router = APIRouter(prefix="/text-to-pdf", tags=["text-to-pdf"])


@router.post("/")
async def text_to_pdf_endpoint(
    text: str = File(..., description="Text content to convert"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Convert text content to PDF format.
    
    Args:
        text: Text content to convert
        file_manager: FileManager instance
        
    Returns:
        FileResponse with converted PDF file
        
    Raises:
        HTTPException: If conversion fails
    """
    workspace = None
    pending = True
    try:
        # Determine output path
        workspace = file_manager.get_temp_dir("text_to_pdf")
        output_path = workspace / "converted_text.pdf"
        
        # Perform conversion
        text_to_pdf(text, output_path)
        
        # Return converted file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace),
            media_type="application/pdf",
            filename="converted_text.pdf"
        )
        
    except HTTPException:
        raise
    except UnprocessableInputError as e:
        # The uploaded file is the problem, never the server: the message is the
        # one the core already raises, unchanged.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversion failed: {str(e)}"
        )
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace)
