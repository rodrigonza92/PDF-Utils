"""PDF to PowerPoint conversion API route.

Handles PDF to PowerPoint conversion requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.exceptions import UnprocessableInputError
from ...core.pdf_to_powerpoint_open import pdf_to_powerpoint
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload

router = APIRouter(prefix="/pdf-to-powerpoint", tags=["pdf-to-powerpoint"])


@router.post("/")
async def pdf_to_powerpoint_endpoint(
    file: UploadFile = File(..., description="PDF file to convert"),
    format: str = "pptx",
    slides_as_images: bool = False,
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Convert a PDF file to PowerPoint format (PPT/PPTX).

    Args:
        file: Uploaded PDF file
        format: Output format - "ppt" or "pptx"
        slides_as_images: Render slides as images instead of editable text
        file_manager: FileManager instance

    Returns:
        FileResponse with converted PowerPoint file

    Raises:
        HTTPException: If conversion fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate format parameter
        if format not in ["ppt", "pptx"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid format. Must be 'ppt' or 'pptx'"
            )
        
        # The open stack writes .pptx with editable text only: reject the other
        # parameters instead of silently ignoring them.
        if format.lower() != "pptx":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only 'pptx' output is supported; the legacy 'ppt' binary format is not implemented",
            )
        if slides_as_images:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="'slides_as_images' is not implemented: slides carry editable text",
            )

        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)

        # Determine output path
        workspace = file_manager.get_temp_dir("pdf_to_powerpoint")
        output_path = workspace / f"{input_path.stem}.pptx"

        # Perform conversion
        pdf_to_powerpoint(input_path, output_path)

        # Return converted file
        media_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            media_type=media_type,
            filename=output_path.name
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
