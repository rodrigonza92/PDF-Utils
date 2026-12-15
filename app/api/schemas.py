"""Pydantic schemas for API validation.

Defines request and response models for API endpoints.
"""

from typing import Optional, List
from pydantic import BaseModel, Field
from ..core.compress import CompressionProfile


# Request schemas
class CompressionRequest(BaseModel):
    """Request schema for PDF compression."""
    quality: CompressionProfile = Field(
        default=CompressionProfile.EBOOK,
        description="Compression quality profile"
    )


class MergeRequest(BaseModel):
    """Request schema for PDF merge."""
    # No additional fields needed, files are uploaded separately
    pass


class ImagesToPdfRequest(BaseModel):
    """Request schema for images to PDF conversion."""
    # No additional fields needed, files are uploaded separately
    pass


class PdfToDocxRequest(BaseModel):
    """Request schema for PDF to DOCX conversion."""
    # No additional fields needed, files are uploaded separately
    pass


# Response schemas
class SuccessResponse(BaseModel):
    """Generic success response."""
    success: bool = True
    message: str


class ErrorResponse(BaseModel):
    """Error response."""
    success: bool = False
    error: str
    detail: Optional[str] = None


class DownloadResponse(BaseModel):
    """Response with download URL."""
    success: bool = True
    message: str
    filename: str
    size: int  # Size in bytes


class FileListResponse(BaseModel):
    """Response with list of processed files."""
    success: bool = True
    files: List[str]
    count: int


# PyMuPDF operation request schemas
class ExtractImagesRequest(BaseModel):
    """Request schema for extracting images from PDF."""
    pass


class RotateRequest(BaseModel):
    """Request schema for rotating PDF pages."""
    rotation: int = Field(ge=0, le=270, multiple_of=90, description="Rotation in degrees (0, 90, 180, 270)")
    page_number: int = Field(default=-1, ge=-1, description="Page number (-1 for all pages)")


class AttachRequest(BaseModel):
    """Request schema for attaching files to PDF."""
    page_number: int = Field(default=0, ge=0, description="Page number to attach file")
    x_position: int = Field(default=100, ge=0, description="X position in points")
    y_position: int = Field(default=100, ge=0, description="Y position in points")


class DeletePagesRequest(BaseModel):
    """Request schema for deleting PDF pages."""
    mode: str = Field(default="single", description="Mode: single, range, multiple")
    page_number: Optional[int] = Field(default=None, ge=0, description="Page number (single mode)")
    from_page: Optional[int] = Field(default=None, ge=0, description="Start page (range mode)")
    to_page: Optional[int] = Field(default=None, ge=0, description="End page (range mode)")
    pages: Optional[List[int]] = Field(default=None, description="List of pages (multiple mode)")


class SplitPagesRequest(BaseModel):
    """Request schema for splitting PDF pages."""
    rows: int = Field(default=2, ge=1, le=10, description="Number of rows")
    columns: int = Field(default=2, ge=1, le=10, description="Number of columns")


class SplitSinglePagesRequest(BaseModel):
    """Request schema for splitting PDF into single pages."""
    pass


class PikePDFMergeRequest(BaseModel):
    """Request schema for merging PDFs with pikepdf."""
    pass
