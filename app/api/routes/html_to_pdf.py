"""HTML to PDF conversion API route.

Handles HTML to PDF conversion requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.html_to_pdf_open import html_to_pdf
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_html_upload
from ...core.heavy_conversion import enforce_heavy_conversion_limits

router = APIRouter(prefix="/html-to-pdf", tags=["html-to-pdf"])


@router.post("/")
async def html_to_pdf_endpoint(
    file: UploadFile = File(..., description="HTML file to convert"),
    media_type: str = "print",
    enable_media_queries: bool = True,
    font_embedding: str = "embed",
    file_manager: FileManager = Depends(get_file_manager),
    _heavy_conversion: None = Depends(enforce_heavy_conversion_limits),
) -> FileResponse:
    """Convert an HTML file to PDF format.

    Args:
        file: Uploaded HTML file
        media_type: Media type for rendering - "print" or "screen"
        enable_media_queries: Enable CSS media queries
        font_embedding: Font embedding mode - "embed" or "none"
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
        # LibreOffice renders with the print stylesheet and always embeds the fonts it
        # uses. A request for screen layout or unembedded fonts is refused instead of
        # being answered with a print PDF that ignores what was asked.
        if media_type != "print":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="media_type 'screen' is not supported: LibreOffice renders the print layout"
            )

        if not enable_media_queries:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="enable_media_queries=false is not supported: LibreOffice does not evaluate CSS media queries"
            )

        if font_embedding != "embed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="font_embedding 'none' is not supported: LibreOffice always embeds the fonts it uses"
            )
        
        # Validate and save uploaded file
        input_path = await validate_html_upload(file, file_manager)

        # Determine output path
        workspace = file_manager.get_temp_dir("html_to_pdf")
        output_path = workspace / f"{input_path.stem}.pdf"

        # Perform conversion
        await html_to_pdf(input_path, output_path)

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
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversion failed: {str(e)}"
        )
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
