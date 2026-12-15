"""PDF to PowerPoint conversion with an open stack.

Reads the document with PyMuPDF and writes a .pptx with python-pptx: one 16:9
slide per PDF page, the page text in a large text frame in reading order, and the
page images placed where they were and scaled to fit.
"""

from pathlib import Path
import io

import pymupdf
from pptx import Presentation
from pptx.util import Emu, Inches, Pt

from .exceptions import PDFToPowerPointError, UnprocessableInputError

#: 16:9 canvas: 13.333 x 7.5 inches.
SLIDE_WIDTH = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)

#: Point size used for the page text.
TEXT_FONT_SIZE = 10

#: Blank layout of the default python-pptx template.
BLANK_LAYOUT = 6


def _page_images(page) -> list[tuple[int, pymupdf.Rect]]:
    """Images drawn on the page as ``(xref, bbox)``."""
    placements = []
    for info in page.get_image_info(xrefs=True):
        xref = info.get("xref") or 0
        if xref:
            placements.append((xref, pymupdf.Rect(info["bbox"])))
    return placements


def _transform(page_rect: pymupdf.Rect) -> tuple[float, float, float]:
    """Uniform scale and offsets mapping page points into slide inches."""
    scale = min(SLIDE_WIDTH / page_rect.width, SLIDE_HEIGHT / page_rect.height)
    offset_x = (SLIDE_WIDTH - page_rect.width * scale) / 2
    offset_y = (SLIDE_HEIGHT - page_rect.height * scale) / 2
    return scale, offset_x, offset_y


def _add_page_images(slide, document, page, page_rect, scale, offset_x, offset_y) -> None:
    for xref, bbox in _page_images(page):
        try:
            data = document.extract_image(xref)["image"]
        except Exception:
            continue
        left = int(offset_x + bbox.x0 * scale)
        top = int(offset_y + bbox.y0 * scale)
        width = max(int(bbox.width * scale), 1)
        height = max(int(bbox.height * scale), 1)
        try:
            slide.shapes.add_picture(io.BytesIO(data), Emu(left), Emu(top), Emu(width), Emu(height))
        except Exception:
            continue  # an unsupported image must not lose the page


def _add_page_text(slide, page, page_rect, scale, offset_x, offset_y) -> None:
    text = page.get_text("text")
    if not text.strip():
        return

    textbox = slide.shapes.add_textbox(
        Emu(int(offset_x)),
        Emu(int(offset_y)),
        Emu(int(page_rect.width * scale)),
        Emu(int(page_rect.height * scale)),
    )
    frame = textbox.text_frame
    frame.word_wrap = True

    lines = text.splitlines() or [text]
    frame.text = lines[0]
    frame.paragraphs[0].font.size = Pt(TEXT_FONT_SIZE)
    for line in lines[1:]:
        paragraph = frame.add_paragraph()
        paragraph.text = line
        paragraph.font.size = Pt(TEXT_FONT_SIZE)


def pdf_to_powerpoint(input_path: Path, output_path: Path) -> None:
    """Convert a PDF to a .pptx with one 16:9 slide per page.

    Args:
        input_path: Path to the source PDF
        output_path: Path where the .pptx will be written

    Raises:
        PDFToPowerPointError: If the PDF cannot be read or the deck cannot be saved
    """
    try:
        presentation = Presentation()
        presentation.slide_width = SLIDE_WIDTH
        presentation.slide_height = SLIDE_HEIGHT
        blank = presentation.slide_layouts[BLANK_LAYOUT]

        with pymupdf.open(str(input_path)) as document:
            if document.needs_pass:
                raise UnprocessableInputError(
                    "the PDF is password-protected; unlock it first with /unlock/"
                )
            if document.page_count == 0:
                raise UnprocessableInputError("the PDF has no pages")

            for page in document:
                slide = presentation.slides.add_slide(blank)
                page_rect = page.rect
                scale, offset_x, offset_y = _transform(page_rect)
                _add_page_images(
                    slide, document, page, page_rect, scale, offset_x, offset_y
                )
                _add_page_text(slide, page, page_rect, scale, offset_x, offset_y)

        presentation.save(str(output_path))
    except UnprocessableInputError:
        raise
    except PDFToPowerPointError:
        raise
    except Exception as e:
        raise PDFToPowerPointError(f"Error converting PDF to PowerPoint: {e}") from e
