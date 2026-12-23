"""Markdown to PDF conversion API route.

Handles Markdown to PDF conversion requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.exceptions import UnprocessableInputError
from ...core.markdown_to_pdf_open import markdown_to_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager
from ...core.heavy_conversion import enforce_heavy_conversion_limits

router = APIRouter(prefix="/markdown-to-pdf", tags=["markdown-to-pdf"])


@router.post("/")
async def markdown_to_pdf_endpoint(
    file: UploadFile = File(..., description="Markdown file to convert"),
    file_manager: FileManager = Depends(get_file_manager),
    _heavy_conversion: None = Depends(enforce_heavy_conversion_limits),
) -> FileResponse:
    """Convert a Markdown file to PDF format.

    Args:
        file: Uploaded Markdown file
        file_manager: FileManager instance

    Returns:
        FileResponse with converted PDF file

    Raises:
        HTTPException: If conversion fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await file_manager.save_upload_file(file)

        # Determine output path
        workspace = file_manager.get_temp_dir("markdown_to_pdf")
        output_path = workspace / f"{input_path.stem}.pdf"

        # Perform conversion
        await markdown_to_pdf(input_path, output_path, workspace)

        # Return converted file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            media_type="application/pdf",
            filename=f"{input_path.stem}.pdf"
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
