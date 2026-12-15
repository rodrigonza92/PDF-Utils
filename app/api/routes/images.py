"""Images to PDF API route.

Handles image to PDF conversion requests.
"""

from pathlib import Path
from typing import List
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse

from ...core.images_to_pdf import images_to_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_image_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/images", tags=["images"])


@router.post("/")
async def images_to_pdf_endpoint(
    files: List[UploadFile] = File(..., description="Image files to convert"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Convert multiple images to a single PDF.
    
    Args:
        files: List of uploaded image files
        file_manager: FileManager instance
        
    Returns:
        FileResponse with converted PDF
        
    Raises:
        HTTPException: If conversion fails
    """
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least 1 image file is required",
        )
    
    workspace = None
    pending = True
    input_paths = []
    try:
        # Validate and save all uploaded files
        input_paths = []
        for file in files:
            input_path = await validate_image_upload(file, file_manager)
            input_paths.append(input_path)
        
        # Determine output path
        workspace = file_manager.get_temp_dir("images")
        output_path = workspace / "images_converted.pdf"
        
        # Convert images to PDF
        images_to_pdf(input_paths, output_path)
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, *input_paths),
            filename="images_converted.pdf",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-Image-Count": str(len(files)),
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
            detail=f"Conversion failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, *input_paths)
