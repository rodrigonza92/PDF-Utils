"""PDF page splitting functionality.

Splits PDF pages into multiple parts using PyMuPDF.
"""

from pathlib import Path

import pymupdf

from .exceptions import PageSplitError, PDFProcessingError


def split_pdf_pages(
    pdf_path: Path,
    output_path: Path,
    rows: int = 2,
    columns: int = 2
) -> None:
    """Split each page of the PDF into a rows x columns grid.
    
    This is useful for poster printing or creating enlarged versions
    where each page is split into multiple parts.
    
    Args:
        pdf_path: Path to the input PDF file
        output_path: Path where the split PDF will be saved
        rows: Number of rows to split each page into (1-10)
        columns: Number of columns to split each page into (1-10)
        
    Raises:
        ValueError: If rows or columns are out of range
        PageSplitError: If page splitting fails
        PDFProcessingError: If the PDF is invalid or corrupted
    """
    # Validate parameters
    if not 1 <= rows <= 10:
        raise ValueError(f"Invalid rows value: {rows}. Must be between 1 and 10.")
    if not 1 <= columns <= 10:
        raise ValueError(f"Invalid columns value: {columns}. Must be between 1 and 10.")
    
    try:
        src = pymupdf.open(pdf_path)
    except Exception as e:
        raise PDFProcessingError(f"Cannot open PDF '{pdf_path}': {e}") from e
    
    doc = pymupdf.open()  # Empty output PDF
    
    try:
        for spage in src:  # For each page in input
            r = spage.rect  # Input page rectangle
            d = pymupdf.Rect(spage.cropbox_position, spage.cropbox_position)
            
            # Calculate cell width and height
            cell_width = r.width / columns
            cell_height = r.height / rows
            
            # Create list of rectangles for each cell
            rect_list = []
            for row in range(rows):
                for col in range(columns):
                    x0 = r.x0 + col * cell_width
                    y0 = r.y0 + row * cell_height
                    x1 = x0 + cell_width
                    y1 = y0 + cell_height
                    rect_list.append(pymupdf.Rect(x0, y0, x1, y1))
            
            # Create a new page for each cell
            for rx in rect_list:
                rx += d  # Add CropBox displacement
                page = doc.new_page(
                    -1,
                    width=rx.width,
                    height=rx.height
                )
                page.show_pdf_page(
                    page.rect,  # Fill all new page with the image
                    src,  # Input document
                    spage.number,  # Input page number
                    clip=rx,  # Which part to use of input page
                )
        
        # Save output file
        doc.save(
            str(output_path),
            garbage=3,  # Eliminate duplicate objects
            deflate=True,  # Compress where possible
        )
        
    except ValueError as e:
        # Re-raise ValueError for validation errors
        raise e
    except Exception as e:
        raise PageSplitError(f"Error splitting PDF pages: {e}") from e
    finally:
        doc.close()
        src.close()
