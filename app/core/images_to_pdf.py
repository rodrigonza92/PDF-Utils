"""Images to PDF conversion functionality.

Converts multiple images into a single PDF using Pillow and PyPDF2.

Pillow reads PNG, JPG, TIFF, BMP, GIF, WEBP and ICO. EMF needs a Windows metafile
renderer that no dependency of this image provides, so it is refused by name instead of
failing somewhere inside Pillow.
"""

from pathlib import Path
from typing import List
from PIL import Image
from pypdf import PdfWriter
import logging

from .exceptions import ImageConversionError, PDFProcessingError

logger = logging.getLogger(__name__)


def images_to_pdf(image_paths: List[Path], output_pdf: Path) -> None:
    """Convert multiple images to a single PDF.
    
    Args:
        image_paths: List of paths to image files
        output_pdf: Path where the resulting PDF will be saved
        
    Raises:
        ValueError: If no images are provided
        ImageConversionError: If conversion fails
        PDFProcessingError: If any image is invalid
    """
    if not image_paths:
        raise ValueError("No images provided")
    
    # EMF is a Windows metafile: Pillow cannot rasterise it and no renderer ships here.
    emf = [img_path.name for img_path in image_paths if img_path.suffix.lower() == ".emf"]
    if emf:
        raise ImageConversionError(
            "EMF images are not supported: convert them to PNG or JPG and upload them again "
            f"({', '.join(emf)})"
        )
    
    # Implementación existente con Pillow + pypdf
    temp_files = []
    
    try:
        writer = PdfWriter()
        
        for img_path in image_paths:
            # Open image with Pillow
            try:
                img = Image.open(img_path)
            except Exception as e:
                raise PDFProcessingError(
                    f"Cannot open image '{img_path}': {e}"
                ) from e
            
            # Convert to RGB if necessary
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Create temporary PDF for this image
            temp_pdf = output_pdf.parent / f"temp_{img_path.stem}.pdf"
            try:
                img.save(temp_pdf, "PDF", resolution=100.0)
                temp_files.append(temp_pdf)
            except Exception as e:
                raise ImageConversionError(
                    f"Cannot convert image '{img_path}' to PDF: {e}"
                ) from e
            
            # Add temporary PDF to writer
            try:
                writer.append(str(temp_pdf))
            except Exception as e:
                raise ImageConversionError(
                    f"Cannot add image '{img_path}' to PDF: {e}"
                ) from e
        
        # Write the final PDF
        try:
            with open(output_pdf, "wb") as f:
                writer.write(f)
        except Exception as e:
            raise ImageConversionError(f"Cannot write output PDF: {e}") from e
            
    finally:
        # Cleanup temporary files
        for temp_file in temp_files:
            try:
                if temp_file.exists():
                    temp_file.unlink()
            except Exception:
                # Ignore cleanup errors
                pass
