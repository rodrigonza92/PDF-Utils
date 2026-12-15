"""Protect a PDF with a password.

What this does: the file stops opening without the password. What it does not do:
stop someone who has the password from copying the text, or from removing the
protection with another tool. It is a lock on the door, not a safe -- and saying
so is part of delivering it.
"""

from pathlib import Path

import pymupdf

from .exceptions import PDFProcessingError, UnprocessableInputError

# Short enough to be typed from memory, long enough to not be guessed in a minute.
MIN_PASSWORD_LENGTH = 4


class ProtectError(PDFProcessingError):
    """The server could not write the protected file."""


class WeakPasswordError(PDFProcessingError):
    """The password the caller chose does not meet the minimum."""


def protect_pdf(
    input_path: Path,
    output_path: Path,
    password: str,
    owner_password: str | None = None,
) -> None:
    """Write `output_path`: the same PDF, reopened only with `password`."""
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(
            f"the password needs at least {MIN_PASSWORD_LENGTH} characters"
        )

    try:
        with pymupdf.open(str(input_path)) as documento:
            if documento.needs_pass:
                raise UnprocessableInputError(
                    "the PDF is already password-protected; unlock it first with /unlock/"
                )
            if documento.page_count == 0:
                raise UnprocessableInputError("the PDF has no pages")

            # AES-256, the same profile modern readers expect. The owner password
            # defaults to the user's: whoever can open it can also change it, and
            # telling them otherwise would be a promise the format cannot keep.
            documento.save(
                str(output_path),
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw=owner_password or password,
                user_pw=password,
            )
    except (UnprocessableInputError, WeakPasswordError):
        raise
    except Exception as error:  # disco lleno, archivo de salida imposible
        raise ProtectError(f"could not write the protected PDF: {error}") from error
