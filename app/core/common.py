"""Common helper functions for PDF processing.

These utilities are used across multiple core modules.
"""

from pathlib import Path
from typing import List
from PIL import Image

from .exceptions import PDFCorruptedError


ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif', '.webp'}
ALLOWED_PDF_EXTENSIONS = {'.pdf'}
ALLOWED_POWERPOINT_EXTENSIONS = {'.ppt', '.pptx'}
ALLOWED_EXCEL_EXTENSIONS = {'.xls', '.xlsx'}


def validate_pdf_file(path: Path) -> None:
    """Validate that a file is a valid PDF.
    
    Args:
        path: Path to the PDF file
        
    Raises:
        PDFCorruptedError: If the file is not a valid PDF
        FileNotFoundError: If the file does not exist
    """
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    if path.suffix.lower() not in ALLOWED_PDF_EXTENSIONS:
        raise PDFCorruptedError(f"File is not a PDF: {path}")
    
    # Try to open the file to validate it's a real PDF
    try:
        import pikepdf
        with pikepdf.open(path) as pdf:
            # Just opening is enough to validate
            pass
    except pikepdf.PasswordError:
        # Password-protected PDFs are valid, just encrypted
        pass
    except Exception as e:
        raise PDFCorruptedError(f"Invalid or corrupted PDF: {e}")


def validate_image_file(path: Path) -> None:
    """Validate that a file is a valid image.
    
    Args:
        path: Path to the image file
        
    Raises:
        ImageConversionError: If the file is not a valid image
        FileNotFoundError: If the file does not exist
    """
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    if path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError(f"File is not a supported image: {path}")
    
    # Try to open the image to validate it
    try:
        with Image.open(path) as img:
            img.verify()
    except Exception as e:
        raise ValueError(f"Invalid or corrupted image: {e}")


def get_pdf_page_count(path: Path) -> int:
    """Get the number of pages in a PDF.
    
    Args:
        path: Path to the PDF file
        
    Returns:
        Number of pages in the PDF
        
    Raises:
        PDFCorruptedError: If the file is not a valid PDF
    """
    try:
        import pikepdf
        with pikepdf.open(path) as pdf:
            return len(pdf.pages)
    except Exception as e:
        raise PDFCorruptedError(f"Cannot read PDF: {e}")


def validate_word_file(path: Path) -> None:
    """Validate that a file is a valid Word document (DOC/DOCX).
    
    Args:
        path: Path to the Word file
        
    Raises:
        ValueError: If the file is not a valid Word document
        FileNotFoundError: If the file does not exist
    """
    from app.config.settings import settings
    
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    # Check extension
    extension = path.suffix.lower()
    if extension not in settings.allowed_word_extensions:
        raise ValueError(
            f"File is not a Word document: {path}. "
            f"Allowed extensions: {', '.join(settings.allowed_word_extensions)}"
        )
    
    # Try to open the document to validate it
    try:
        from docx import Document as DocxDocument
        
        # This will validate the structure of DOCX files
        if extension == '.docx':
            doc = DocxDocument(str(path))
            # Just opening is enough to validate
        elif extension == '.doc':
            # For .doc files (OLE format), try with python-docx if possible
            # or just check file can be read
            try:
                doc = DocxDocument(str(path))
            except Exception:
                # If python-docx fails on .doc, it might still be valid OLE
                # Try to open with basic file reading
                with open(path, 'rb') as f:
                    header = f.read(4)
                    if header != b'\xd0\xcf\x11\xe0':  # OLE header
                        raise ValueError(f"Invalid Word document format: {path}")
        elif extension == '.odt':
            import zipfile
            with zipfile.ZipFile(path) as z:
                mimetype = z.read('mimetype').decode('ascii').strip()
                if mimetype != 'application/vnd.oasis.opendocument.text':
                    raise ValueError(f"Invalid ODT: expected application/vnd.oasis.opendocument.text, got {mimetype}")
                if 'content.xml' not in z.namelist():
                    raise ValueError(f"Invalid ODT: missing content.xml")
    except ImportError:
        raise ValueError("python-docx is not installed. Cannot validate Word files.")
    except Exception as e:
        raise ValueError(f"Invalid or corrupted Word document: {e}")


def validate_powerpoint_file(path: Path) -> None:
    """Validate that a file is a valid PowerPoint presentation (PPT/PPTX).

    Args:
        path: Path to the PowerPoint file

    Raises:
        ValueError: If the file is not a valid PowerPoint presentation
        FileNotFoundError: If the file does not exist
    """
    from app.config.settings import settings

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    extension = path.suffix.lower()
    if extension not in settings.allowed_powerpoint_extensions:
        raise ValueError(
            f"File is not a PowerPoint presentation: {path}. "
            f"Allowed extensions: {', '.join(settings.allowed_powerpoint_extensions)}"
        )

    try:
        if extension == '.pptx':
            import zipfile
            with zipfile.ZipFile(path) as z:
                if 'ppt/presentation.xml' not in z.namelist():
                    raise ValueError("Invalid PPTX structure")
        elif extension == '.ppt':
            with open(path, 'rb') as f:
                header = f.read(8)
                if not header.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'[:8]):
                    raise ValueError(f"Invalid PowerPoint format: {path}")
        elif extension == '.odp':
            import zipfile
            with zipfile.ZipFile(path) as z:
                mimetype = z.read('mimetype').decode('ascii').strip()
                if mimetype != 'application/vnd.oasis.opendocument.presentation':
                    raise ValueError(f"Invalid ODP: expected application/vnd.oasis.opendocument.presentation, got {mimetype}")
                if 'content.xml' not in z.namelist():
                    raise ValueError(f"Invalid ODP: missing content.xml")
    except zipfile.BadZipfile:
        raise ValueError(f"Invalid or corrupted PowerPoint file: {path}")
    except Exception as e:
        raise ValueError(f"Invalid or corrupted PowerPoint file: {e}")


def validate_excel_file(path: Path) -> None:
    """Validate that a file is a valid Excel spreadsheet (XLS/XLSX).

    Args:
        path: Path to the Excel file

    Raises:
        ValueError: If the file is not a valid Excel spreadsheet
        FileNotFoundError: If the file does not exist
    """
    from app.config.settings import settings

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    extension = path.suffix.lower()
    if extension not in settings.allowed_excel_extensions:
        raise ValueError(
            f"File is not an Excel spreadsheet: {path}. "
            f"Allowed extensions: {', '.join(settings.allowed_excel_extensions)}"
        )

    try:
        if extension == '.xlsx':
            import zipfile
            with zipfile.ZipFile(path) as z:
                if 'xl/workbook.xml' not in z.namelist():
                    raise ValueError(f"Invalid XLSX structure")
        elif extension == '.xls':
            with open(path, 'rb') as f:
                header = f.read(8)
                if not header.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'[:8]):
                    raise ValueError(f"Invalid Excel format: {path}")
        elif extension == '.ods':
            import zipfile
            with zipfile.ZipFile(path) as z:
                mimetype = z.read('mimetype').decode('ascii').strip()
                if mimetype != 'application/vnd.oasis.opendocument.spreadsheet':
                    raise ValueError(f"Invalid ODS: expected application/vnd.oasis.opendocument.spreadsheet, got {mimetype}")
                if 'content.xml' not in z.namelist():
                    raise ValueError(f"Invalid ODS: missing content.xml")
    except zipfile.BadZipfile:
        raise ValueError(f"Invalid or corrupted Excel file: {path}")
    except Exception as e:
        raise ValueError(f"Invalid or corrupted Excel file: {e}")


def sanitize_filename(filename: str) -> str:
    """Sanitize a filename by removing dangerous characters.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename
    """
    # Remove path separators and dangerous characters
    dangerous_chars = ['/', '\\', '..', '\0']
    sanitized = filename
    
    for char in dangerous_chars:
        sanitized = sanitized.replace(char, '')
    
    return sanitized
