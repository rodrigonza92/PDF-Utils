"""Coordinator for converting Excel spreadsheets to PDF.

Converts XLS/XLSX/ODS files to PDF using LibreOffice headless.
"""

import logging
from pathlib import Path

from app.config.settings import settings
from app.core.common import validate_excel_file
from app.core.exceptions import ExcelToPDFError

logger = logging.getLogger(__name__)

try:
    from .libreoffice import LibreOfficeProcessor
    _libreoffice_available = True
except ImportError:
    LibreOfficeProcessor = None  # type: ignore
    _libreoffice_available = False


async def convert_excel_to_pdf(input_path: Path, output_path: Path) -> None:
    """Convert an Excel spreadsheet (XLS/XLSX/ODS) to PDF using LibreOffice.

    Args:
        input_path: Path to input XLS/XLSX/ODS file
        output_path: Path where PDF will be saved

    Raises:
        ExcelToPDFError: If conversion fails
        FileNotFoundError: If input file doesn't exist
        ValueError: If input file is not a valid Excel spreadsheet
    """
    validate_excel_file(input_path)

    logger.info(f"Starting Excel to PDF conversion: {input_path.name} → {output_path.name}")

    if not settings.libreoffice_enabled:
        logger.error("LibreOffice is disabled in settings")
        raise ExcelToPDFError(
            "LibreOffice is disabled. Enable it via LIBREOFFICE_ENABLED=true in your .env"
        )

    if not _libreoffice_available:
        logger.error("LibreOffice processor not available")
        raise ExcelToPDFError("LibreOffice processor not available")

    try:
        processor = LibreOfficeProcessor()
        await processor.convert_to_pdf(input_path, output_path)
        logger.info("Conversion successful with LibreOffice")
    except Exception as e:
        logger.error(f"LibreOffice conversion failed: {e}")
        raise ExcelToPDFError(f"LibreOffice conversion failed: {e}") from e
