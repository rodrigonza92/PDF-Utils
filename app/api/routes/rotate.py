"""PDF rotation API route.

Handles PDF rotation requests.
"""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from fastapi.responses import FileResponse

from ...core.rotate import rotate_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/rotate", tags=["rotate"])


@router.post("/")
async def rotate_pdf_endpoint(
    file: UploadFile = File(..., description="PDF file to rotate"),
    rotation: int = Form(..., description="Rotation angle (0, 90, 180, 270)"),
    page_number: Optional[int] = Form(-1, description="Page number (-1 for all pages)"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Rotate a specific page or all pages of a PDF.
    
    Args:
        file: Uploaded PDF file
        rotation: Rotation angle in degrees
        page_number: Page number to rotate (-1 for all)
        file_manager: FileManager instance
        
    Returns:
        FileResponse with rotated PDF
        
    Raises:
        HTTPException: If rotation fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Determine output path
        workspace = file_manager.get_temp_dir("rotate")
        output_path = workspace / "rotated.pdf"
        
        # Rotate PDF
        rotate_pdf(input_path, output_path, rotation, page_number)
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename="rotated.pdf",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-Rotation": str(rotation),
            }
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        ) from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Rotation failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
