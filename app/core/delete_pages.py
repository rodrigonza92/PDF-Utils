"""PDF page deletion functionality.

Deletes pages from PDF using PyMuPDF.
"""

from pathlib import Path
from typing import List, Optional

import pymupdf

from .exceptions import PageDeletionError, PDFProcessingError


def delete_pdf_pages(
    pdf_path: Path,
    output_path: Path,
    mode: str = "single",
    page_number: Optional[int] = None,
    from_page: Optional[int] = None,
    to_page: Optional[int] = None,
    pages: Optional[List[int]] = None
) -> None:
    """Delete pages from a PDF according to the specified mode.
    
    Args:
        pdf_path: Path to the input PDF file
        output_path: Path where the modified PDF will be saved
        mode: Deletion mode - "single", "range", or "multiple"
        page_number: Page number to delete (single mode)
        from_page: Start page for range deletion (range mode)
        to_page: End page for range deletion (range mode)
        pages: List of page numbers to delete (multiple mode)
        
    Raises:
        ValueError: If parameters are invalid
        PageDeletionError: If page deletion fails
        PDFProcessingError: If the PDF is invalid or corrupted
    """
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as e:
        raise PDFProcessingError(f"Cannot open PDF '{pdf_path}': {e}") from e
    
    try:
        if mode == "single" and page_number is not None:
            # Delete single page
            if page_number < 0 or page_number >= len(doc):
                raise ValueError(
                    f"Invalid page number: {page_number}. "
                    f"PDF has {len(doc)} pages (0-{len(doc) - 1})."
                )
            doc.delete_page(page_number)
            
        elif mode == "range" and from_page is not None and to_page is not None:
            # Delete page range
            if from_page < 0 or to_page >= len(doc) or from_page > to_page:
                raise ValueError(
                    f"Invalid page range: {from_page}-{to_page}. "
                    f"PDF has {len(doc)} pages (0-{len(doc) - 1})."
                )
            doc.delete_pages(from_page=from_page, to_page=to_page)
            
        elif mode == "multiple" and pages is not None:
            # Delete multiple pages (in descending order to not affect indices)
            for page in sorted(pages, reverse=True):
                if 0 <= page < len(doc):
                    doc.delete_page(page)
                    
        else:
            raise ValueError(
                "Invalid parameters for page deletion. "
                "Provide valid parameters for the specified mode."
            )
        
        doc.save(str(output_path))
        
    except ValueError as e:
        # Re-raise ValueError for validation errors
        raise e
    except Exception as e:
        raise PageDeletionError(f"Error deleting pages from PDF: {e}") from e
    finally:
        doc.close()
