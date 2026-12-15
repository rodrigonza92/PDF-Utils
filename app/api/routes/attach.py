"""PDF file attachment API route.

Handles PDF file attachment requests.
"""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.attach import attach_file_to_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/attach", tags=["attach"])


@router.post("/")
async def attach_file_endpoint(
    main_file: UploadFile = File(..., description="Main PDF file"),
    attachment_file: UploadFile = File(..., description="File to attach"),
    page_number: int = Form(0, description="Page number to attach file"),
    x_position: int = Form(100, description="X position in points"),
    y_position: int = Form(100, description="Y position in points"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Attach a file to a specific page of a PDF.
    
    Args:
        main_file: Main PDF file
        attachment_file: File to attach
        page_number: Page number where to attach
        x_position: X coordinate for attachment icon
        y_position: Y coordinate for attachment icon
        file_manager: FileManager instance
        
    Returns:
        FileResponse with PDF containing attachment
        
    Raises:
        HTTPException: If attachment fails
    """
    workspace = None
    pending = True
    main_path = None
    attachment_path = None
    try:
        # Validate and save uploaded files
        main_path = await validate_pdf_upload(main_file, file_manager)
        workspace = file_manager.get_temp_dir("attach")
        attachment_path = workspace / Path(attachment_file.filename or "attachment").name
        
        # Save attachment file
        with open(attachment_path, "wb") as f:
            content = await attachment_file.read()
            f.write(content)
        
        # Determine output path
        output_path = workspace / "with_attachment.pdf"
        
        # Attach file
        attach_file_to_pdf(
            main_path,
            attachment_path,
            output_path,
            page_number,
            x_position,
            y_position
        )
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, main_path, attachment_path),
            filename="with_attachment.pdf",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-Attachment-Name": attachment_file.filename,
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
            detail=f"Attachment failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, main_path, attachment_path)
