"""PDF single page splitting functionality using pikepdf.

Splits a PDF into individual single-page PDF files.
"""

from pathlib import Path
from typing import List
import pikepdf

from .exceptions import PDFProcessingError, SinglePageSplitError


def split_pdf_to_single_pages(
    pdf_path: Path,
    output_dir: Path,
    prefix: str = "page"
) -> List[Path]:
    """Split a PDF into individual single-page PDF files.
    
    Args:
        pdf_path: Path to the input PDF file
        output_dir: Directory where the split PDFs will be saved
        prefix: Prefix for the output filenames (default: "page")
        
    Returns:
        List of paths to the created single-page PDF files
        
    Raises:
        PDFProcessingError: If the PDF is invalid or corrupted
        SinglePageSplitError: If splitting fails
    """
    try:
        # Open the source PDF
        src = pikepdf.open(pdf_path)
        
        # Create output directory if it doesn't exist
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_files = []
        
        # Split each page into a separate PDF
        for n, page in enumerate(src.pages):
            # Create a new PDF for this page
            dst = pikepdf.new()
            dst.pages.append(page)
            
            # Save with zero-padded page number
            output_path = output_dir / f"{prefix}_{n:02d}.pdf"
            dst.save(str(output_path))
            output_files.append(output_path)
        
        src.close()
        
        return output_files
        
    except pikepdf.PasswordError as e:
        raise PDFProcessingError(f"PDF is password-protected: {e}") from e
    except Exception as e:
        raise SinglePageSplitError(f"Error splitting PDF into single pages: {e}") from e
