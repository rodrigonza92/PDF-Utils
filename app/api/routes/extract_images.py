"""PDF image extraction API route.

Handles PDF image extraction requests.
"""

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask

from ...core.extract_images import extract_images_from_pdf, create_images_zip
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...api.schemas import ErrorResponse
from ...core.performance import (
    PerformanceMonitor,
    memory_cleanup,
    with_timeout,
    get_performance_metrics
)
from ...config.settings import settings

router = APIRouter(prefix="/extract-images", tags=["extract-images"])


@router.post("/")
async def extract_images_endpoint(
    file: UploadFile = File(..., description="PDF file to extract images from"),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Extract all images from a PDF file.
    
    Args:
        file: Uploaded PDF file
        file_manager: FileManager instance
        
    Returns:
        FileResponse with ZIP file containing extracted images
        
    Raises:
        HTTPException: If extraction fails
    """
    monitor = PerformanceMonitor("extract_images")
    monitor.start()
    
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Create temporary directory for images
        workspace = file_manager.get_temp_dir("extract_images")
        images_dir = workspace
        
        # Extract images with performance optimizations
        with memory_cleanup():
            with with_timeout(settings.extract_images_timeout):
                image_paths = extract_images_from_pdf(input_path, images_dir)
        
        if not image_paths:
            monitor.stop()
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "No images found in PDF"},
                background=BackgroundTask(cleanup_workspace, workspace, input_path),
            )
        
        # Create ZIP file
        zip_path = workspace / "images.zip"
        create_images_zip(image_paths, zip_path)
        
        # Get file size
        file_size = zip_path.stat().st_size
        
        # Record performance metrics
        metrics = monitor.stop()
        get_performance_metrics().record("extract_images", metrics)
        
        # Return ZIP file
        pending = False
        return FileResponse(
            path=str(zip_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename="extracted_images.zip",
            media_type="application/zip",
            headers={
                "X-File-Size": str(file_size),
                "X-Image-Count": str(len(image_paths)),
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
        monitor.stop()
        raise
    except Exception as e:
        monitor.stop()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Image extraction failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
