"""PDF unlock functionality.

Removes password protection from a PDF using pikepdf.
"""

from pathlib import Path
from typing import Optional

import pikepdf

from .exceptions import PDFEncryptedError, PDFProcessingError


def unlock_pdf(
    input_pdf: Path,
    output_pdf: Path,
    password: Optional[str] = None,
) -> None:
    """Remove password protection from a PDF.

    Args:
        input_pdf: Path to the input PDF file
        output_pdf: Path where the unlocked PDF will be saved
        password: Password used to open the document, when it has one

    Raises:
        PDFEncryptedError: If the PDF needs a password that was not given, or the
            given one does not open it
        PDFProcessingError: If any other error occurs
    """
    try:
        with pikepdf.open(input_pdf, password=password or "") as pdf:
            pdf.save(output_pdf)
    except pikepdf.PasswordError as e:
        if not password:
            raise PDFEncryptedError(
                "This PDF is password-protected: a password is required to unlock it"
            ) from e
        raise PDFEncryptedError(
            "Incorrect password: this PDF could not be opened with the provided password"
        ) from e
    except Exception as e:
        raise PDFProcessingError(f"Error unlocking PDF: {e}") from e
