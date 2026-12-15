"""PDF to DOCX conversion functionality.

Converts PDF documents to editable DOCX files using pdf2docx,
with the open PyMuPDF + python-docx converter as fallback when pdf2docx fails.

Includes PDF sanitization via pikepdf to handle corrupt ICC color profiles
that cause MuPDF/pdf2docx to fail with 'cmsOpenProfileFromMem failed'.
"""

from pathlib import Path
from pdf2docx import Converter
import logging

from .exceptions import PDFToDocxError, PDFProcessingError
from .pdf_to_word_open import pdf_to_word

logger = logging.getLogger(__name__)


def _sanitize_pdf(input_pdf: Path) -> Path:
    """Sanitize a PDF to remove problematic objects (e.g., corrupt ICC profiles).
    
    Uses pikepdf (based on QPDF, a completely separate engine from MuPDF)
    to re-serialize the PDF. This fixes issues where corrupt ICC color profiles
    cause MuPDF/pdf2docx to crash with 'cmsOpenProfileFromMem failed'.
    
    Args:
        input_pdf: Path to the input PDF file
        
    Returns:
        Path to the sanitized PDF, or the original path if sanitization fails
    """
    temp_pdf = input_pdf.with_name(f"{input_pdf.stem}_sanitized.pdf")
    try:
        import pikepdf
        with pikepdf.open(str(input_pdf), allow_overwriting_input=True) as pdf:
            # Remove corrupt ICC profiles from page color spaces
            for page in pdf.pages:
                resources = page.get('/Resources')
                if resources is not None:
                    colorspace = resources.get('/ColorSpace')
                    if colorspace is not None:
                        # Replace ICCBased color spaces with DeviceRGB to avoid
                        # MuPDF crashes while preserving visual appearance
                        try:
                            new_cs = pikepdf.Array()
                            for cs in colorspace:
                                cs_name = None
                                if isinstance(cs, pikepdf.Array) and len(cs) > 0:
                                    cs_name = str(cs[0])
                                elif isinstance(cs, pikepdf.Name):
                                    cs_name = str(cs)
                                    
                                if cs_name == '/ICCBased':
                                    new_cs.append(pikepdf.Name('/DeviceRGB'))
                                else:
                                    new_cs.append(cs)
                            resources['/ColorSpace'] = new_cs
                        except Exception:
                            # If manipulation fails, just remove color spaces
                            del resources['/ColorSpace']
            
            pdf.save(str(temp_pdf), compress_streams=True)
        
        logger.info("PDF sanitized successfully with pikepdf")
        return temp_pdf
        
    except ImportError:
        logger.warning("pikepdf not available, skipping PDF sanitization")
        return input_pdf
    except Exception as e:
        logger.warning(f"PDF sanitization failed (will use original): {e}")
        # Clean up temp file if it was created
        if temp_pdf.exists():
            temp_pdf.unlink(missing_ok=True)
        return input_pdf


def _cleanup_temp(working_pdf: Path, original_pdf: Path) -> None:
    """Remove sanitized temp file if it differs from the original."""
    if working_pdf != original_pdf:
        try:
            working_pdf.unlink(missing_ok=True)
        except Exception:
            pass


def pdf_to_docx(input_pdf: Path, output_docx: Path) -> None:
    """Convert a PDF document to DOCX format.
    
    Args:
        input_pdf: Path to the input PDF file
        output_docx: Path where the DOCX file will be saved
        
    Raises:
        FileNotFoundError: If input PDF doesn't exist
        PDFToDocxError: If conversion fails
        PDFProcessingError: If PDF is corrupted or invalid
    """
    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF not found: {input_pdf}")
    
    # Sanitizar PDF para evitar errores de perfiles ICC corruptos
    # que hacen que MuPDF/pdf2docx falle con 'cmsOpenProfileFromMem failed'
    working_pdf = _sanitize_pdf(input_pdf)
    
    # Intentar con pdf2docx primero
    try:
        cv = Converter(str(working_pdf))
        cv.convert(str(output_docx))
        cv.close()
        _cleanup_temp(working_pdf, input_pdf)
        return
    except Exception as primary_error:
        logger.warning(f"pdf2docx failed: {primary_error}")
    
    # Fallback: our own PyMuPDF + python-docx converter, which needs no .NET runtime
    try:
        logger.info("Using the open PDF to Word converter as fallback")
        pdf_to_word(input_pdf, output_docx)
        _cleanup_temp(working_pdf, input_pdf)
        return
    except Exception as fallback_error:
        _cleanup_temp(working_pdf, input_pdf)
        raise PDFToDocxError(
            f"All conversion methods failed. "
            f"pdf2docx: {primary_error}, "
            f"open fallback: {fallback_error}"
        ) from fallback_error
