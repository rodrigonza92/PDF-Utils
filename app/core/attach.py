"""PDF file attachment functionality.

Attaches files to PDF pages using PyMuPDF.
"""

from pathlib import Path

import pymupdf

from .exceptions import AttachmentError, PDFProcessingError


def attach_file_to_pdf(
    main_pdf_path: Path,
    attachment_path: Path,
    output_path: Path,
    page_number: int = 0,
    x_position: int = 100,
    y_position: int = 100
) -> None:
    """Attach a file to a specific page of a PDF.
    
    Args:
        main_pdf_path: Path to the main PDF file
        attachment_path: Path to the file to attach
        output_path: Path where the PDF with attachment will be saved
        page_number: Page number where to attach the file (0-based)
        x_position: X coordinate in points for the attachment icon
        y_position: Y coordinate in points for the attachment icon
        
    Raises:
        ValueError: If page number is out of range
        AttachmentError: If attachment fails
        PDFProcessingError: If PDF is invalid or corrupted
    """
    try:
        doc = pymupdf.open(main_pdf_path)
    except Exception as e:
        raise PDFProcessingError(f"Cannot open PDF '{main_pdf_path}': {e}") from e
    
    try:
        attachment = pymupdf.open(attachment_path)
    except Exception as e:
        raise PDFProcessingError(f"Cannot open attachment file '{attachment_path}': {e}") from e
    
    try:
        # Validate page number
        if page_number < 0 or page_number >= len(doc):
            raise ValueError(
                f"Invalid page number: {page_number}. "
                f"PDF has {len(doc)} pages (0-{len(doc) - 1})."
            )
        
        # Get the page and create attachment
        page = doc[page_number]
        point = pymupdf.Point(x_position, y_position)
        attachment_data = attachment.tobytes()
        
        # Add file annotation with the point, data and file name
        page.add_file_annot(point, attachment_data, attachment_path.name)
        
        doc.save(str(output_path))
        
    except ValueError as e:
        # Re-raise ValueError for validation errors
        raise e
    except Exception as e:
        raise AttachmentError(f"Error attaching file to PDF: {e}") from e
    finally:
        doc.close()
        attachment.close()
