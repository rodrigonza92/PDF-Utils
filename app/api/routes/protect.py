"""Protect API route: put a password on a PDF."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ...api.dependencies import get_file_manager, validate_pdf_upload
from ...core.exceptions import UnprocessableInputError
from ...core.protect_open import (
    MIN_PASSWORD_LENGTH,
    ProtectError,
    WeakPasswordError,
    protect_pdf,
)
from ...services.file_manager import FileManager, cleanup_workspace

router = APIRouter(prefix="/protect", tags=["protect"])


@router.post("/")
async def protect_endpoint(
    file: UploadFile = File(..., description="PDF to protect"),
    password: str = Form(..., description="Password needed to open the file"),
    owner_password: str | None = Form(
        None, description="Password for changing permissions; defaults to the same"
    ),
    file_manager: FileManager = Depends(get_file_manager),
) -> FileResponse:
    """Return the same PDF, reopenable only with the password."""
    workspace = None
    pendiente = True
    input_path = None
    try:
        input_path = await validate_pdf_upload(file, file_manager)
        workspace = file_manager.get_temp_dir("protect")
        output_path = workspace / f"{input_path.stem}_protegido.pdf"

        protect_pdf(input_path, output_path, password, owner_password)

        pendiente = False
        return FileResponse(
            path=str(output_path),
            background=BackgroundTask(cleanup_workspace, workspace, input_path),
            filename=f"{input_path.stem}_protegido.pdf",
            media_type="application/pdf",
            headers={"X-Encryption": "AES-256"},
        )

    except HTTPException:
        raise
    except WeakPasswordError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{error} (minimum {MIN_PASSWORD_LENGTH})",
        )
    except UnprocessableInputError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        )
    except ProtectError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"could not protect the PDF: {error}",
        )
    finally:
        if pendiente and workspace is not None and input_path is not None:
            cleanup_workspace(workspace, input_path)
