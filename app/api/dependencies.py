"""FastAPI dependencies.

Dependency injection functions for API endpoints.
"""

from pathlib import Path
from typing import AsyncGenerator
from fastapi import Depends, UploadFile, HTTPException, status

from ..config.settings import settings
from ..services.file_manager import FileManager
from ..core.common import (
    validate_pdf_file,
    validate_image_file,
    validate_word_file,
    validate_powerpoint_file,
    validate_excel_file,
)


# Global file manager instance
_file_manager: FileManager = FileManager()


def get_file_manager() -> FileManager:
    """Get the global FileManager instance.
    
    Returns:
        FileManager instance
    """
    return _file_manager


async def validate_pdf_upload(
    file: UploadFile,
    file_manager: FileManager = Depends(get_file_manager),
) -> Path:
    """Validate and save an uploaded PDF file.
    
    Args:
        file: Uploaded file
        file_manager: FileManager instance
        
    Returns:
        Path to the saved file
        
    Raises:
        HTTPException: If file is invalid or too large
    """
    # Validate MIME type
    if file.content_type not in settings.allowed_pdf_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type: {file.content_type}",
        )
    
    # Save file
    temp_path = await file_manager.save_upload_file(file)
    file_manager.validate_file_size(temp_path)
    
    # Validate it's a valid PDF
    try:
        validate_pdf_file(temp_path)
    except Exception as e:
        # Clean up invalid file
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid PDF: {e}",
        )
    
    return temp_path


async def validate_image_upload(
    file: UploadFile,
    file_manager: FileManager = Depends(get_file_manager),
) -> Path:
    """Validate and save an uploaded image file.
    
    Args:
        file: Uploaded file
        file_manager: FileManager instance
        
    Returns:
        Path to the saved file
        
    Raises:
        HTTPException: If file is invalid or too large
    """
    # Validate MIME type
    if file.content_type not in settings.allowed_image_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid image type: {file.content_type}",
        )
    
    # Save file
    temp_path = await file_manager.save_upload_file(file)
    
    # Validate it's a valid image
    try:
        validate_image_file(temp_path)
    except Exception as e:
        # Clean up invalid file
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid image: {e}",
        )
    
    return temp_path


async def validate_html_upload(
    file: UploadFile,
    file_manager: FileManager = Depends(get_file_manager),
) -> Path:
    """Validate and save an uploaded HTML file.
    
    Args:
        file: Uploaded file
        file_manager: FileManager instance
        
    Returns:
        Path to saved file
        
    Raises:
        HTTPException: If file is invalid or too large
    """
    # Validate MIME type
    if file.content_type not in settings.allowed_text_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type: {file.content_type}",
        )
    
    # Save file
    temp_path = await file_manager.save_upload_file(file)
    
    # Validate it's a valid HTML file (basic check)
    try:
        with open(temp_path, 'r', encoding='utf-8') as f:
            content = f.read()
            # Basic HTML validation
            if not ('<html' in content.lower() or '<!doctype' in content.lower()):
                raise Exception("File does not appear to be valid HTML")
    except Exception as e:
        # Clean up invalid file
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid HTML: {e}",
        )
    
    return temp_path


async def validate_word_upload(
    file: UploadFile,
    file_manager: FileManager = Depends(get_file_manager),
) -> Path:
    """Validate and save an uploaded Word document (DOC/DOCX).
    
    Args:
        file: Uploaded file
        file_manager: FileManager instance
        
    Returns:
        Path to saved file
        
    Raises:
        HTTPException: If file is invalid or too large
    """
    # Validate MIME type
    if file.content_type not in settings.allowed_word_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type: {file.content_type}",
        )
    
    # Save file
    temp_path = await file_manager.save_upload_file(file)
    
    # Validate file size
    file_manager.validate_file_size(temp_path)
    
    # Validate it's a valid Word document
    try:
        validate_word_file(temp_path)
    except Exception as e:
        # Clean up invalid file
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid Word document: {e}",
        )
    
    return temp_path


async def validate_powerpoint_upload(
    file: UploadFile,
    file_manager: FileManager = Depends(get_file_manager),
) -> Path:
    """Validate and save an uploaded PowerPoint file (PPT/PPTX).

    Args:
        file: Uploaded file
        file_manager: FileManager instance

    Returns:
        Path to saved file

    Raises:
        HTTPException: If file is invalid or too large
    """
    if file.content_type not in settings.allowed_powerpoint_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type: {file.content_type}",
        )

    temp_path = await file_manager.save_upload_file(file)
    file_manager.validate_file_size(temp_path)

    try:
        validate_powerpoint_file(temp_path)
    except Exception as e:
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid PowerPoint file: {e}",
        )

    return temp_path


async def validate_excel_upload(
    file: UploadFile,
    file_manager: FileManager = Depends(get_file_manager),
) -> Path:
    """Validate and save an uploaded Excel file (XLS/XLSX).

    Args:
        file: Uploaded file
        file_manager: FileManager instance

    Returns:
        Path to saved file

    Raises:
        HTTPException: If file is invalid or too large
    """
    if file.content_type not in settings.allowed_excel_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type: {file.content_type}",
        )

    temp_path = await file_manager.save_upload_file(file)
    file_manager.validate_file_size(temp_path)

    try:
        validate_excel_file(temp_path)
    except Exception as e:
        if temp_path.exists():
            temp_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid Excel file: {e}",
        )

    return temp_path


async def cleanup_temp_files(
    file_manager: FileManager = Depends(get_file_manager),
) -> None:
    """Cleanup temporary files after request.
    
    This is used as a cleanup dependency.
    """
    file_manager.cleanup_temp_files()
