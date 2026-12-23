"""LibreOffice headless processor for converting office documents to PDF.

This module provides a generic wrapper around LibreOffice's headless CLI
for converting Word, PowerPoint, Excel and other office documents to PDF.
"""

import asyncio
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from app.config.settings import settings
from app.core.exceptions import WordToPDFError

logger = logging.getLogger(__name__)

LIBREOFFICE_CANDIDATES = [
    "libreoffice",
    "soffice",
    "/opt/libreoffice/program/soffice",
    "/opt/libreoffice24.2/program/soffice",
    "/opt/libreoffice25.2/program/soffice",
    "/opt/libreoffice25.8/program/soffice",
    "/opt/libreoffice26.2/program/soffice",
    "/opt/libreoffice7.3/program/soffice",
    "/opt/libreoffice7.4/program/soffice",
    "/opt/libreoffice7.5/program/soffice",
    "/opt/libreoffice7.6/program/soffice",
    "/usr/lib/libreoffice/program/soffice",
    "/usr/local/libreoffice/program/soffice",
]


def _find_soffice() -> Optional[str]:
    """Locate the soffice binary.

    Checks, in order:
    1. settings.libreoffice_path (if explicitly set)
    2. PATH via shutil.which
    3. Common installation directories

    Returns:
        Path to soffice binary, or None if not found
    """
    if settings.libreoffice_path:
        path = Path(settings.libreoffice_path)
        if path.exists():
            logger.info(f"Using LibreOffice from settings: {path}")
            return str(path)
        logger.warning(f"Configured libreoffice_path not found: {path}")

    which = shutil.which("libreoffice") or shutil.which("soffice")
    if which:
        logger.info(f"Using LibreOffice from PATH: {which}")
        return which

    for candidate in LIBREOFFICE_CANDIDATES:
        if Path(candidate).exists():
            logger.info(f"Using LibreOffice from: {candidate}")
            return candidate

    return None


class LibreOfficeProcessor:
    """Processor for converting office documents to PDF using LibreOffice headless.

    Supports any format LibreOffice can open: DOC/DOCX, PPT/PPTX, XLS/XLSX, etc.
    """

    def __init__(self):
        """Initialize LibreOffice processor.

        Raises:
            WordToPDFError: If LibreOffice soffice binary cannot be found
        """
        self.soffice_path = _find_soffice()
        if not self.soffice_path:
            raise WordToPDFError(
                "LibreOffice (soffice) not found. "
                "Install LibreOffice or set LIBREOFFICE_PATH in .env"
            )
        logger.info(f"LibreOffice processor initialized ({self.soffice_path})")

    async def convert_to_pdf(self, input_path: Path, output_path: Path) -> None:
        """Convert an office document to PDF using LibreOffice headless.

        Args:
            input_path: Path to input document
            output_path: Path where PDF will be saved

        Raises:
            WordToPDFError: If conversion fails
            FileNotFoundError: If input file doesn't exist
        """
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")

        output_dir = output_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Starting LibreOffice conversion: {input_path} → {output_path}")

        cmd = [
            self.soffice_path,
            "--headless",
            "--norestore",
            "--nofirststartwizard",
            "--convert-to", "pdf",
            "--outdir", str(output_dir),
            str(input_path),
        ]

        try:
            result = await asyncio.to_thread(
                subprocess.run,
                cmd,
                capture_output=True,
                text=True,
                timeout=settings.libreoffice_timeout,
                env={"HOME": "/tmp"},
            )

            if result.returncode != 0:
                error_msg = result.stderr.strip() or f"Exit code: {result.returncode}"
                logger.error(f"LibreOffice conversion failed: {error_msg}")
                raise WordToPDFError(
                    f"LibreOffice conversion failed: {error_msg}"
                )

            # LibreOffice saves with the same stem as the input file
            # We may need to rename if output_path differs
            expected_pdf = output_dir / f"{input_path.stem}.pdf"
            if expected_pdf.exists() and expected_pdf != output_path:
                expected_pdf.rename(output_path)

            if not output_path.exists():
                raise WordToPDFError(
                    f"PDF was not created by LibreOffice. "
                    f"stdout: {result.stdout.strip()}, stderr: {result.stderr.strip()}"
                )

            file_size = output_path.stat().st_size
            logger.info(
                f"LibreOffice conversion successful. "
                f"Output size: {file_size} bytes"
            )

        except subprocess.TimeoutExpired:
            raise WordToPDFError(
                f"LibreOffice conversion timed out after "
                f"{settings.libreoffice_timeout}s"
            )
        except OSError as e:
            raise WordToPDFError(f"LibreOffice execution failed: {e}")
