"""PDF merge API route.

Handles PDF merge requests.
"""

from pathlib import Path
from typing import List
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse

from ...core.merge_pikepdf import merge_pdfs_pikepdf as merge_pdfs
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse
from ...core.performance import (
    PerformanceMonitor,
    memory_cleanup,
    with_timeout,
    get_performance_metrics
)
from ...config.settings import settings

router = APIRouter(prefix="/merge", tags=["merge"])


@router.post("/")
async def merge_pdfs_endpoint(
    files: List[UploadFile] = File(..., description="PDF files to merge"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Merge multiple PDF files into one.
    
    Args:
        files: List of uploaded PDF files
        file_manager: FileManager instance
        
    Returns:
        FileResponse with merged PDF
        
    Raises:
        HTTPException: If merging fails
    """
    monitor = PerformanceMonitor("merge_pdfs")
    monitor.start()
    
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
        workspace = file_manager.get_temp_dir("merge")
        output_path = workspace / "merged.pdf"
        
        # Merge PDFs with performance optimizations
        with memory_cleanup():
            with with_timeout(settings.merge_timeout):
                merge_pdfs(input_paths, output_path)
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Record performance metrics
        metrics = monitor.stop()
        get_performance_metrics().record("merge_pdfs", metrics)
        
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
                "X-Processing-Time": f"{metrics['elapsed_time']:.2f}s",
            }
        )
        
    except ValueError as e:
        monitor.stop()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        ) from e
    except HTTPException:
        raise
    except Exception as e:
        monitor.stop()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Merge failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, *input_paths)
