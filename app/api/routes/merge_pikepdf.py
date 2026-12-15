"""PDF merge API route using pikepdf.

Handles PDF merge requests using pikepdf library.
"""

from pathlib import Path
from typing import List
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.merge_pikepdf import merge_pdfs_pikepdf
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse

router = APIRouter(prefix="/merge-pikepdf", tags=["merge-pikepdf"])


@router.post("/")
async def merge_pdfs_pikepdf_endpoint(
    files: List[UploadFile] = File(..., description="PDF files to merge"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Merge multiple PDF files into one using pikepdf.
    
    Args:
        files: List of uploaded PDF files
        file_manager: FileManager instance
        
    Returns:
        FileResponse with merged PDF
        
    Raises:
        HTTPException: If merging fails
    """
    if len(files) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least 2 PDF files are required to merge",
        )
    
    workspace = None
    pending = True
    input_paths = []
    try:
        # Validate and save all uploaded files
        input_paths = []
        for file in files:
            input_path = await validate_pdf_upload(file, file_manager)
            input_paths.append(input_path)
        
        # Determine output path
        workspace = file_manager.get_temp_dir("merge_pikepdf")
        output_path = workspace / "merged_pikepdf.pdf"
        
        # Merge PDFs
        merge_pdfs_pikepdf(input_paths, output_path)
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, *input_paths),
            filename="merged.pdf",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-File-Count": str(len(files)),
                "X-Merge-Method": "pikepdf",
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
            detail=f"PikePDF merge failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, *input_paths)
