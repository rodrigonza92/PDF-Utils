"""PDF to Word conversion API route.

Handles PDF to Word conversion requests.
"""

import asyncio
from pathlib import Path
import logging
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...core.exceptions import UnprocessableInputError
from ...core.pdf_to_docx import pdf_to_docx
from ...core.pdf_to_word_open import docx_to_doc, pdf_to_word as pdf_to_word_open
from ...services.file_manager import FileManager, cleanup_workspace
from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...core.heavy_conversion import enforce_heavy_conversion_limits


def _cleanup_paths(*paths: Path) -> None:
    for path in paths:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pdf-to-word", tags=["pdf-to-word"])


@router.post("/")
async def pdf_to_word_endpoint(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="PDF file to convert"),
    format: str = "docx",
    mode: str = "flow",
    file_manager: FileManager = Depends(get_file_manager),
    _heavy_conversion: None = Depends(enforce_heavy_conversion_limits),
) -> FileResponse:
    """Convert a PDF file to Word format (DOC/DOCX).

    Args:
        file: Uploaded PDF file
        format: Output format - "doc" or "docx"
        mode: Recognition mode - "flow" or "textboxes"
        file_manager: FileManager instance

    Returns:
        FileResponse with converted Word file

    Raises:
        HTTPException: If conversion fails
    """
    workspace = None
    pending = True
    input_path = None
    try:
        # Validate format parameter
        if format not in ["doc", "docx"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid format. Must be 'doc' or 'docx'"
            )
        
        # Validate mode parameter
        if mode not in ["flow", "textboxes"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid mode. Must be 'flow' or 'textboxes'"
            )

        # Only flow mode is implemented: rejecting instead of silently ignoring
        # it, so the client is not told it got what it asked for.
        if mode != "flow":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only 'flow' mode is supported; 'textboxes' is not implemented"
            )
        
        # Validate and save uploaded file
        input_path = await validate_pdf_upload(file, file_manager)

        # Determine output path
        workspace = file_manager.get_temp_dir("pdf_to_word")
        output_path = workspace / f"{input_path.stem}.{format}"

        # pdf2docx is the primary engine; the open PyMuPDF/python-docx stack is
        # only a fallback, and the reason is logged.
        def convert(source: Path, destination: Path) -> None:
            try:
                pdf_to_docx(source, destination)
            except Exception as error:
                logger.warning(
                    "pdf2docx failed for %s (%s); falling back to the open stack",
                    source.name,
                    error,
                )
                pdf_to_word_open(source, destination)

        # .doc is produced from the .docx with LibreOffice headless.
        if format.lower() == "doc":
            docx_path = workspace / f"{input_path.stem}.docx"
            await asyncio.to_thread(convert, input_path, docx_path)
            output_path = await asyncio.to_thread(docx_to_doc, docx_path, workspace)
            media_type = "application/msword"
        else:
            await asyncio.to_thread(convert, input_path, output_path)
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

        filename = output_path.name
        headers = {"X-Filename": filename}

        background_tasks.add_task(cleanup_workspace, workspace, input_path)

        pending = False
        return FileResponse(
            path=str(output_path),
            media_type=media_type,
            filename=filename,
            headers=headers,
            background=background_tasks,
        )

    except HTTPException:
        raise
    except UnprocessableInputError as e:
        # The uploaded file is the problem, never the server: the message is the
        # one the core already raises, unchanged.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversion failed: {str(e)}"
        ) from e
    finally:
        if pending and workspace is not None:
            cleanup_workspace(workspace, input_path)
