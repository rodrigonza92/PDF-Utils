"""OCR API route: add a text layer to a scanned PDF."""

import asyncio
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...core.exceptions import UnprocessableInputError
from ...core.ocr_open import MAX_PAGES, OCRError, ocr_pdf
from ...core.heavy_conversion import enforce_heavy_conversion_limits
from ...services.file_manager import FileManager, cleanup_workspace

router = APIRouter(prefix="/ocr", tags=["ocr"])

# Tesseract names languages with three letters, and combinations are joined
# with "+": "spa", "eng", "spa+eng". Anything else never reaches the binary.
IDIOMAS = re.compile(r"^[a-z]{3}(\+[a-z]{3}){0,3}$")


@router.post("/")
async def ocr_endpoint(
    file: UploadFile = File(..., description="Scanned PDF to recognise"),
    language: str = Form("spa+eng", description="Tesseract languages, joined with +"),
    file_manager: FileManager = Depends(get_file_manager),
    _heavy_conversion: None = Depends(enforce_heavy_conversion_limits),
) -> FileResponse:
    """Return the same PDF with an invisible text layer under the images."""
    if not IDIOMAS.match(language or ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "invalid language: expected three-letter codes joined with '+', "
                "for example 'spa', 'eng' or 'spa+eng'"
            ),
        )

    workspace = None
    pendiente = True
    input_path = None
    try:
        input_path = await validate_pdf_upload(file, file_manager)
        workspace = file_manager.get_temp_dir("ocr")
        output_path = workspace / "ocr.pdf"

        await asyncio.to_thread(ocr_pdf, input_path, output_path, language=language)

        pendiente = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename=f"{input_path.stem}_ocr.pdf",
            media_type="application/pdf",
            headers={
                "X-Language": language,
                "X-Max-Pages": str(MAX_PAGES),
            },
        )

    except HTTPException:
        raise
    except UnprocessableInputError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        )
    except OCRError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OCR failed: {error}",
        )
    finally:
        if pendiente and workspace is not None and input_path is not None:
            cleanup_workspace(workspace, input_path)
