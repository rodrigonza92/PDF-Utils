"""PDF merge functionality using pikepdf.

Merges multiple PDF files into a single PDF using pikepdf.
"""

from pathlib import Path
from typing import List
import pikepdf

from .exceptions import MergeError, PDFProcessingError, PikePDFMergeError


def merge_pdfs_pikepdf(
    input_pdfs: List[Path],
    output_pdf: Path
) -> None:
    """Merge multiple PDFs into a single PDF using pikepdf.
    
    This implementation uses pikepdf and includes:
    - Version selection (uses the highest PDF version from all sources)
    - Removal of unreferenced resources
    
    Args:
        input_pdfs: List of paths to input PDF files
        output_pdf: Path where the merged PDF will be saved
        
    Raises:
        ValueError: If fewer than 2 PDFs are provided
        PikePDFMergeError: If merging fails
        PDFProcessingError: If any PDF is invalid
    """
    if len(input_pdfs) < 2:
        raise ValueError("At least 2 PDFs are required to merge")
    
    try:
        # Create a new PDF for merging
        pdf = pikepdf.new()
        version = pdf.pdf_version
        
        # Merge all PDFs
        for pdf_path in input_pdfs:
            try:
                src = pikepdf.open(pdf_path)
                version = max(version, src.pdf_version)
                pdf.pages.extend(src.pages)
                src.close()
            except pikepdf.PasswordError as e:
                raise PDFProcessingError(
                    f"PDF '{pdf_path}' is password-protected: {e}"
                ) from e
            except Exception as e:
                raise PDFProcessingError(
                    f"Cannot read PDF '{pdf_path}': {e}"
                ) from e
        
        # Remove unreferenced resources
        pdf.remove_unreferenced_resources()
        
        # Save with the highest version
        pdf.save(str(output_pdf), min_version=version)
        pdf.close()
        
    except ValueError as e:
        # Re-raise ValueError for validation errors
        raise e
    except Exception as e:
        raise PikePDFMergeError(f"Error merging PDFs with pikepdf: {e}") from e
