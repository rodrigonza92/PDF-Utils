"""PDF compression API route.

Handles PDF compression requests.
"""

import asyncio
from pathlib import Path
from typing import List
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse

from ...core.compress import compress_pdf, CompressionProfile
from ...services.file_manager import FileManager, cleanup_workspace
from starlette.background import BackgroundTask
from ...api.dependencies import get_file_manager, validate_pdf_upload, cleanup_temp_files
from ...api.schemas import CompressionRequest, ErrorResponse
from ...core.performance import (
    PerformanceMonitor,
    memory_cleanup,
    with_timeout,
    cached_operation,
    get_performance_metrics
)
from ...config.settings import settings
from ...core.heavy_conversion import enforce_heavy_conversion_limits

router = APIRouter(prefix="/compress", tags=["compress"])


@router.post("/")
async def compress_pdf_endpoint(
    file: UploadFile = File(..., description="PDF file to compress"),
    quality: str = Form("ebook", description="Compression quality: screen, ebook, printer, prepress"),
    file_manager: FileManager = Depends(get_file_manager),
    _heavy_conversion: None = Depends(enforce_heavy_conversion_limits),
) -> FileResponse:
    """Compress a PDF file.
    
    Args:
        file: Uploaded PDF file
        quality: Compression quality profile
        file_manager: FileManager instance
        
    Returns:
        FileResponse with compressed PDF
        
    Raises:
        HTTPException: If compression fails
    """
    monitor = PerformanceMonitor("compress_pdf")
    monitor.start()
    
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)
        
        # Determine output path
        workspace = file_manager.get_temp_dir("compress")
        output_path = workspace / f"compressed_{input_path.stem}.pdf"
        
        # Map quality string to CompressionProfile enum
        try:
            profile = CompressionProfile(quality.lower())
        except ValueError:
            monitor.stop()
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": f"Invalid quality: {quality}. "
                         f"Must be one of: screen, ebook, printer, prepress"},
            )
        
        # Compress PDF with performance optimizations
        with memory_cleanup():
            with with_timeout(settings.compression_timeout):
                await asyncio.to_thread(compress_pdf, input_path, output_path, profile)
        
        # Get file size
        file_size = output_path.stat().st_size
        
        # Record performance metrics
        metrics = monitor.stop()
        get_performance_metrics().record("compress_pdf", metrics)
        
        # Return file
        pending = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename=f"compressed_{input_path.name}",
            media_type="application/pdf",
            headers={
                "X-File-Size": str(file_size),
                "X-Original-Size": str(input_path.stat().st_size),
                "X-Processing-Time": f"{metrics['elapsed_time']:.2f}s",
            }
        )
        
    except HTTPException:
        monitor.stop()
        raise
    except Exception as e:
        monitor.stop()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Compression failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
