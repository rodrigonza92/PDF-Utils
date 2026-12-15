"""PDF single page splitting API route.

Handles splitting PDF into individual single-page PDF requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
import zipfile
import io

from ...core.split_single_pages import split_pdf_to_single_pages
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/split-single-pages", tags=["split-single-pages"])


@router.post("/")
async def split_single_pages_endpoint(
    file: UploadFile = File(..., description="PDF file to split"),
    file_manager: FileManager = Depends(get_file_manager),
) -> StreamingResponse:
    """Split a PDF into individual single-page PDF files.
    
    Args:
        file: Uploaded PDF file
        file_manager: FileManager instance
        
    Returns:
        StreamingResponse with a ZIP file containing all single-page PDFs
        
    Raises:
        HTTPException: If splitting fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Create output directory for split pages
        output_dir = file_manager.get_temp_dir("split_single_pages")
        workspace = output_dir
        
        # Split PDF into single pages
        output_files = split_pdf_to_single_pages(input_path, output_dir)
        
        # Create ZIP file in memory
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in output_files:
                zipf.write(file_path, arcname=file_path.name)
        
        zip_buffer.seek(0)
        
        # Return ZIP file
        pending = False
        return StreamingResponse(
            io.BytesIO(zip_buffer.getvalue()),
            media_type="application/zip",
            headers={
                "Content-Disposition": "attachment; filename=split_pages.zip",
                "X-File-Count": str(len(output_files)),
            },
            background=BackgroundTask(
                cleanup_workspace, workspace, input_path
            ),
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
            detail=f"Single page splitting failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
