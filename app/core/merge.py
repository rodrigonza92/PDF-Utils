"""PDF merge functionality using pypdf.

Legacy implementation that merges multiple PDF files into a single PDF using pypdf.
This is kept as fallback/alternative implementation. The main implementation uses pikepdf.
"""

from pathlib import Path
from typing import List
from pypdf import PdfWriter

from .exceptions import MergeError, PDFProcessingError


def merge_pdfs(input_pdfs: List[Path], output_pdf: Path) -> None:
    """Merge multiple PDFs into a single PDF.
    
    Args:
        input_pdfs: List of paths to input PDF files
        output_pdf: Path where the merged PDF will be saved
        
    Raises:
        ValueError: If fewer than 2 PDFs are provided
        MergeError: If merging fails
        PDFProcessingError: If any PDF is invalid
    """
    if len(input_pdfs) < 2:
        raise ValueError("At least 2 PDFs are required to merge")
    
    try:
        writer = PdfWriter()
        
        # Add all PDFs to the writer
        for pdf_path in input_pdfs:
            try:
                writer.append(str(pdf_path))
            except Exception as e:
                raise PDFProcessingError(
                    f"Cannot read PDF '{pdf_path}': {e}"
                ) from e
        
        # Write the merged PDF
        with open(output_pdf, "wb") as f:
            writer.write(f)
            
    except ValueError as e:
        # Re-raise ValueError for validation errors
        raise e
    except Exception as e:
        raise MergeError(f"Error merging PDFs: {e}") from e
