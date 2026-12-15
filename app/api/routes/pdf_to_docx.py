"""PDF to DOCX conversion API route.

Handles PDF to DOCX conversion requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.pdf_to_docx import pdf_to_docx
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload

router = APIRouter(prefix="/pdf-to-docx", tags=["pdf-to-docx"])


@router.post("/")
async def pdf_to_docx_endpoint(
    file: UploadFile = File(..., description="PDF file to convert"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Convert a PDF file to DOCX format.

    Args:
        file: Uploaded PDF file
        file_manager: FileManager instance

    Returns:
        FileResponse with converted DOCX file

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
        workspace = file_manager.get_temp_dir("pdf_to_docx")
        output_path = workspace / f"{input_path.stem}.docx"

        # Perform conversion
        pdf_to_docx(input_path, output_path)

        # Return the converted file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=f"{input_path.stem}.docx"
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversion failed: {str(e)}"
        )
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
