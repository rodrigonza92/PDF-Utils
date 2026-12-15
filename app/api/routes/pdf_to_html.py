"""PDF to HTML conversion API route.

Handles PDF to HTML conversion requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.exceptions import UnprocessableInputError
from ...core.pdf_to_html_open import pdf_to_html
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload

router = APIRouter(prefix="/pdf-to-html", tags=["pdf-to-html"])


@router.post("/")
async def pdf_to_html_endpoint(
    file: UploadFile = File(..., description="PDF file to convert"),
    embed_images: bool = True,
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Convert a PDF file to HTML format.
    
    Args:
        file: Uploaded PDF file
        embed_images: Whether to embed images in HTML
        file_manager: FileManager instance
        
    Returns:
        FileResponse with converted HTML file
        
    Raises:
        HTTPException: If conversion fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Determine output path
        workspace = file_manager.get_temp_dir("pdf_to_html")
        output_path = workspace / f"{input_path.stem}.html"
        
        # Perform conversion
        pdf_to_html(input_path, output_path, embed_images)
        
        # Return converted file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            media_type="text/html",
            filename=f"{input_path.stem}.html"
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
            cleanup_workspace(workspace, input_path)
