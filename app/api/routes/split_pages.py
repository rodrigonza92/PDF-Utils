"""PDF page splitting API route.

Handles PDF page splitting requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from fastapi.responses import FileResponse

from ...core.split_pages import split_pdf_pages
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/split-pages", tags=["split-pages"])


@router.post("/")
async def split_pages_endpoint(
    file: UploadFile = File(..., description="PDF file to split pages"),
    rows: int = Form(2, description="Number of rows (1-10)"),
    columns: int = Form(2, description="Number of columns (1-10)"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Split each page of a PDF into a rows x columns grid.
    
    This is useful for poster printing or creating enlarged versions.
    
    Args:
        file: Uploaded PDF file
        rows: Number of rows to split each page into
        columns: Number of columns to split each page into
        file_manager: FileManager instance
        
    Returns:
        FileResponse with split PDF
        
    Raises:
        HTTPException: If splitting fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Determine output path
        workspace = file_manager.get_temp_dir("split_pages")
        output_path = workspace / "split.pdf"
        
        # Split pages
        split_pdf_pages(input_path, output_path, rows, columns)
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename="split.pdf",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-Rows": str(rows),
                "X-Columns": str(columns),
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
            detail=f"Page splitting failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
