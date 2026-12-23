"""PowerPoint to PDF conversion API route.

Handles PowerPoint (PPT/PPTX) to PDF conversion requests.
"""

import logging
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.office_to_pdf.powerpoint_to_pdf import convert_powerpoint_to_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_powerpoint_upload
from ...core.exceptions import PowerPointToPDFError
from ...core.heavy_conversion import enforce_heavy_conversion_limits

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/powerpoint-to-pdf", tags=["Conversions"])


@router.post("/", response_class=FileResponse)
async def powerpoint_to_pdf_endpoint(
    file: UploadFile = File(..., description="PowerPoint file to convert (PPT or PPTX)"),
    file_manager: FileManager = Depends(get_file_manager),
    _heavy_conversion: None = Depends(enforce_heavy_conversion_limits),
) -> FileResponse:
    """Convert a PowerPoint presentation (PPT/PPTX) to PDF format.

    Uses a fallback strategy:
    1. Attempts LibreOffice headless conversion (if available)
    2. Converts with LibreOffice headless
    4. Returns error if all methods fail

    Args:
        file: Uploaded PowerPoint file (.ppt or .pptx)
        file_manager: FileManager instance for handling temp files

    Returns:
        FileResponse with converted PDF file

    Raises:
        HTTPException: 
            - 415 if file type is invalid
            - 413 if file size exceeds limit
            - 422 if file is not a valid PowerPoint
            - 500 if conversion fails
    """
    temp_files = []

    def cleanup(paths):
        for p in paths:
            try:
                if p and p.exists():
                    p.unlink()
                    logger.debug(f"Cleaned up temporary file: {p}")
            except Exception as e:
                logger.warning(f"Failed to clean up temporary file {p}: {e}")

    workspace = None
    pending = True
    temp_files = []
    try:
        logger.info(f"Received PowerPoint file: {file.filename}")
        input_path = await validate_powerpoint_upload(file, file_manager)
        temp_files.append(input_path)

        output_filename = f"{input_path.stem}.pdf"
        workspace = file_manager.get_temp_dir("powerpoint_to_pdf")
        output_path = workspace / output_filename

        logger.info(f"Converting {input_path.name} to {output_filename}")

        await convert_powerpoint_to_pdf(input_path, output_path)

        if not output_path.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="PDF file was not created during conversion",
            )

        logger.info(f"Conversion successful: {output_filename}")

        pending = False
        return FileResponse(
            path=str(output_path),
            media_type="application/pdf",
            filename=output_filename,
            headers={"Content-Disposition": f'attachment; filename="{output_filename}"'},
            background=BackgroundTask(cleanup_workspace, workspace, *temp_files),
        )

    except HTTPException:
        raise

    except PowerPointToPDFError as e:
        logger.error(f"PowerPoint to PDF conversion failed: {e}")
        cleanup(temp_files)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversion failed: {str(e)}",
        )

    except Exception as e:
        logger.error(f"Unexpected error during conversion: {e}", exc_info=True)
        cleanup(temp_files)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversion failed: {str(e)}",
        )
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, *temp_files)
