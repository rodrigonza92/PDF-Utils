"""Coordinator for converting PowerPoint presentations to PDF.

Converts PPT/PPTX/ODP files to PDF using LibreOffice headless.
"""

import logging
from pathlib import Path

from app.config.settings import settings
from app.core.common import validate_powerpoint_file
from app.core.exceptions import PowerPointToPDFError

logger = logging.getLogger(__name__)

try:
    from .libreoffice import LibreOfficeProcessor
    _libreoffice_available = True
except ImportError:
    LibreOfficeProcessor = None  # type: ignore
    _libreoffice_available = False


async def convert_powerpoint_to_pdf(input_path: Path, output_path: Path) -> None:
    """Convert a PowerPoint presentation (PPT/PPTX/ODP) to PDF using LibreOffice.

    Args:
        input_path: Path to input PPT/PPTX/ODP file
        output_path: Path where PDF will be saved

    Raises:
        PowerPointToPDFError: If conversion fails
        FileNotFoundError: If input file doesn't exist
        ValueError: If input file is not a valid PowerPoint presentation
    """
    validate_powerpoint_file(input_path)

    logger.info(f"Starting PowerPoint to PDF conversion: {input_path.name} → {output_path.name}")

    if not settings.libreoffice_enabled:
        logger.error("LibreOffice is disabled in settings")
        raise PowerPointToPDFError(
            "LibreOffice is disabled. Enable it via LIBREOFFICE_ENABLED=true in your .env"
        )

    if not _libreoffice_available:
        logger.error("LibreOffice processor not available")
        raise PowerPointToPDFError("LibreOffice processor not available")

    try:
        processor = LibreOfficeProcessor()
        await processor.convert_to_pdf(input_path, output_path)
        logger.info("Conversion successful with LibreOffice")
    except Exception as e:
        logger.error(f"LibreOffice conversion failed: {e}")
        raise PowerPointToPDFError(f"LibreOffice conversion failed: {e}") from e
