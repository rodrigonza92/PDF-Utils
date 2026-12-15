"""PDF image extraction functionality.

Extracts all images from a PDF file using PyMuPDF,
EMF output is refused by name because PyMuPDF only writes raster formats.
"""

from pathlib import Path
from typing import List
import zipfile
import io
import logging

import pymupdf

from .exceptions import ImageExtractionError, PDFProcessingError


logger = logging.getLogger(__name__)


def extract_images_from_pdf(
    pdf_path: Path,
    output_dir: Path,
    format: str = "png"
) -> List[Path]:
    """Extract all images from a PDF and save them as image files.
    
    Args:
        pdf_path: Path to the input PDF file
        output_dir: Directory where extracted images will be saved
        format: Output image format (png, jpg, bmp, emf)
        
    Returns:
        List of paths to the extracted images
        
    Raises:
        ImageExtractionError: If image extraction fails
        PDFProcessingError: If the PDF is invalid or corrupted
    """
    # EMF is a Windows metafile: PyMuPDF writes raster formats only.
    if format.lower() == "emf":
        raise ImageExtractionError(
            "EMF output is not supported: extract as PNG or JPG instead"
        )
    
    # Implementación existente con PyMuPDF
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as e:
        raise PDFProcessingError(f"Cannot open PDF '{pdf_path}': {e}") from e
    
    image_paths = []
    
    try:
        for page_index in range(len(doc)):
            page = doc[page_index]
            image_list = page.get_images()
            
            for image_index, img in enumerate(image_list, start=1):
                try:
                    xref = img[0]  # Get the XREF of the image
                    pix = pymupdf.Pixmap(doc, xref)
                    
                    if pix.n - pix.alpha > 3:  # CMYK: convert to RGB first
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    
                    image_name = f"page_{page_index + 1}_image_{image_index}.{format}"
                    image_path = output_dir / image_name
                    pix.save(str(image_path))
                    image_paths.append(image_path)
                    pix = None  # Free memory
                    
                except Exception as e:
                    # Continue with next image if one fails
                    continue
                    
    except Exception as e:
        raise ImageExtractionError(f"Error extracting images from PDF: {e}") from e
    finally:
        doc.close()
    
    return image_paths


def create_images_zip(image_paths: List[Path], zip_path: Path) -> None:
    """Create a ZIP file containing all extracted images.
    
    Args:
        image_paths: List of paths to image files
        zip_path: Path where the ZIP file will be created
        
    Raises:
        ImageExtractionError: If ZIP creation fails
    """
    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for image_path in image_paths:
                if image_path.exists():
                    zipf.write(image_path, image_path.name)
    except Exception as e:
        raise ImageExtractionError(f"Error creating ZIP file: {e}") from e
