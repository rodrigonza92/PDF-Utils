"""PDF page rotation functionality.

Rotates PDF pages using PyMuPDF.
"""

from pathlib import Path

import pymupdf

from .exceptions import RotationError, PDFProcessingError


def rotate_pdf(
    pdf_path: Path,
    output_path: Path,
    rotation: int,
    page_number: int = -1
) -> None:
    """Rotate a specific page or all pages of a PDF.
    
    Args:
        pdf_path: Path to the input PDF file
        output_path: Path where the rotated PDF will be saved
        rotation: Rotation angle in degrees (0, 90, 180, 270)
        page_number: Page number to rotate (-1 for all pages)
        
    Raises:
        ValueError: If rotation angle is invalid or page number is out of range
        RotationError: If rotation fails
        PDFProcessingError: If the PDF is invalid or corrupted
    """
    # Validate rotation angle
    if rotation not in [0, 90, 180, 270]:
        raise ValueError(f"Invalid rotation angle: {rotation}. Must be 0, 90, 180, or 270.")
    
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as e:
        raise PDFProcessingError(f"Cannot open PDF '{pdf_path}': {e}") from e
    
    try:
        if page_number == -1:
            # Rotate all pages
            for page in doc:
                page.set_rotation(rotation)
        else:
            # Rotate specific page
            if page_number < 0 or page_number >= len(doc):
                raise ValueError(
                    f"Invalid page number: {page_number}. "
                    f"PDF has {len(doc)} pages (0-{len(doc) - 1})."
                )
            doc[page_number].set_rotation(rotation)
        
        doc.save(str(output_path))
        
    except ValueError as e:
        # Re-raise ValueError for validation errors
        raise e
    except Exception as e:
        raise RotationError(f"Error rotating PDF: {e}") from e
    finally:
        doc.close()
