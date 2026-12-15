"""PDF page deletion API route.

Handles PDF page deletion requests.
"""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from fastapi.responses import FileResponse

from ...core.delete_pages import delete_pdf_pages
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/delete-pages", tags=["delete-pages"])


@router.post("/")
async def delete_pages_endpoint(
    file: UploadFile = File(..., description="PDF file to delete pages from"),
    mode: str = Form("single", description="Deletion mode: single, range, multiple"),
    page_number: Optional[int] = Form(None, description="Page number (single mode)"),
    from_page: Optional[int] = Form(None, description="Start page (range mode)"),
    to_page: Optional[int] = Form(None, description="End page (range mode)"),
    pages: Optional[str] = Form(None, description="Comma-separated page numbers (multiple mode)"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Delete pages from a PDF file.
    
    Args:
        file: Uploaded PDF file
        mode: Deletion mode
        page_number: Page number for single mode
        from_page: Start page for range mode
        to_page: End page for range mode
        pages: Comma-separated pages for multiple mode
        file_manager: FileManager instance
        
    Returns:
        FileResponse with modified PDF
        
    Raises:
        HTTPException: If deletion fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Validate mode-specific required fields
        if mode == "single" and page_number is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="page_number is required for single mode"
            )
        if mode == "range" and (from_page is None or to_page is None):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="from_page and to_page are required for range mode"
            )
        if mode == "multiple" and not pages:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="pages is required for multiple mode"
            )
        
        # Parse pages for multiple mode
        pages_list = None
        if mode == "multiple" and pages:
            try:
                pages_list = [int(p.strip()) for p in pages.split(",")]
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid page numbers format. Use comma-separated numbers."
                )
        
        # Determine output path
        workspace = file_manager.get_temp_dir("delete_pages")
        output_path = workspace / "deleted_pages.pdf"
        
        # Delete pages
        delete_pdf_pages(
            input_path,
            output_path,
            mode,
            page_number,
            from_page,
            to_page,
            pages_list
        )
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename="deleted_pages.pdf",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-Deletion-Mode": mode,
            }
        )
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Page deletion failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
