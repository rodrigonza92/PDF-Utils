"""PDF to Excel conversion with an open stack.

Reads the document with PyMuPDF and writes an .xlsx with openpyxl: one sheet per
PDF page ("Pagina 1", "Pagina 2", ...), detected tables written at A1, and a
text fallback in column A for pages without tables.

Numbers are written as numbers, including the Argentine format (1.234,56).
"""

from pathlib import Path
import re

import pymupdf
from openpyxl import Workbook

from .exceptions import PDFToExcelError, UnprocessableInputError

#: 1.234.567 or 1.234.567,89: dots are thousands separators.
_THOUSANDS_WITH_DECIMAL = re.compile(r"^-?\d{1,3}(\.\d{3})+(,\d+)?$")
#: 1234,56: a comma as the decimal separator.
_DECIMAL_COMMA = re.compile(r"^-?\d+,\d+$")


#: A line holding only separators, as PyMuPDF extracts them.
_SEPARATORS_ONLY = re.compile(r"^[.,\s]+$")

#: One group of digits, optionally signed.
_DIGIT_GROUP = re.compile(r"^-?\d+$")


def _repair_split_separators(text: str) -> str:
    """Rebuild a number whose ``.`` and ``,`` were extracted on their own line.

    PyMuPDF sometimes leaves the punctuation of a cell at the end (``"1 234
    56\n. ,"``). When the last line holds only separators and the digit groups
    above it have the matching count, the separators are put back in order.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        return text

    *number_lines, separator_line = lines
    if not _SEPARATORS_ONLY.match(separator_line):
        return text

    separators = separator_line.replace(" ", "")
    groups = " ".join(number_lines).split()
    if len(groups) != len(separators) + 1:
        return text
    if not all(_DIGIT_GROUP.match(group) for group in groups):
        return text

    rebuilt = groups[0]
    for separator, group in zip(separators, groups[1:]):
        rebuilt += separator + group
    return rebuilt


def _number_from_text(text: str):
    """Numeric value of ``text``, or ``None`` when it is not a number."""
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    if _THOUSANDS_WITH_DECIMAL.match(text) or _DECIMAL_COMMA.match(text):
        return float(text.replace(".", "").replace(",", "."))
    return None


def parse_number(value):
    """Return ``value`` as int/float when it looks numeric, else as clean text.

    The text is normalized first (strip and collapse spaces and line breaks),
    then tried as ``int``, ``float`` and finally as the local format where ``.``
    separates thousands and ``,`` the decimals. Numbers whose separators landed
    on their own line are rebuilt before parsing.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value

    raw = str(value)
    collapsed = " ".join(raw.split())
    if not collapsed:
        return collapsed

    repaired = " ".join(_repair_split_separators(raw).split())
    for candidate in dict.fromkeys((collapsed, repaired)):
        number = _number_from_text(candidate)
        if number is not None:
            return number

    return collapsed


#: Spans whose left edges are within this many points share a column.
COLUMN_TOLERANCE = 6.0
#: Spans whose baselines are within this many points share a row.
ROW_TOLERANCE = 4.0


def _page_spans(page) -> list[tuple[float, float, float, str]]:
    """Text spans of the page as ``(y0, x0, x1, text)``, whitespace dropped."""
    items = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                x0, y0, _x1, _y1 = span["bbox"]
                items.append((y0, x0, span["bbox"][2], text))
    return items


def _cluster_starts(values, tolerance: float = COLUMN_TOLERANCE) -> list[float]:
    """Cluster left edges into column start positions (deterministic)."""
    starts: list[list[float]] = []
    for value in sorted(values):
        if starts and value - starts[-1][-1] <= tolerance:
            starts[-1].append(value)
        else:
            starts.append([value])
    return [min(group) for group in starts]


def _grid_from_spans(page) -> list[list[list[str]]]:
    """Rebuild a table grid from text positions, ignoring PyMuPDF heuristics.

    Spreadsheets exported to PDF usually have no ruled lines, and their numeric
    columns are right aligned, so neither ``find_tables`` strategy finds them.
    Columns come from the left edges of the first row (or of every span when the
    first row is a single item); each span is assigned to the closest column
    start at or before its own left edge, which is correct for both left aligned
    text and right aligned numbers. Rows are grouped by baseline.
    """
    items = _page_spans(page)
    if not items:
        return []

    rows: list[dict] = []
    for item in sorted(items, key=lambda entry: (entry[0], entry[1])):
        if rows and abs(item[0] - rows[-1]["y"]) <= ROW_TOLERANCE:
            rows[-1]["items"].append(item)
        else:
            rows.append({"y": item[0], "items": [item]})

    header = rows[0]["items"]
    source = [item[1] for item in header] if len(header) >= 2 else [item[1] for item in items]
    starts = _cluster_starts(source)
    if len(starts) < 2:
        return []

    grid: list[list[str]] = []
    for row in rows:
        cells = [""] * len(starts)
        for _y0, x0, _x1, text in row["items"]:
            candidates = [index for index, start in enumerate(starts) if start <= x0 + 0.01]
            column = max(candidates) if candidates else 0
            cells[column] = f"{cells[column]} {text}".strip() if cells[column] else text
        grid.append(cells)

    return [grid]


def _page_tables(page) -> list[list[list[str | None]]]:
    """Detected tables of the page, or an empty list when unavailable.

    The default strategy relies on ruled lines, which most exported spreadsheets
    do not have; when it finds nothing the text strategy runs, inferring columns
    from the alignment of the text itself.
    """
    finder = getattr(page, "find_tables", None)
    if not callable(finder):
        return []

    for kwargs in ({}, {"strategy": "text"}):
        try:
            tables = [table.extract() for table in finder(**kwargs).tables]
        except Exception:
            tables = []
        if tables:
            return tables

    # Neither strategy found anything: rebuild the grid from the text positions.
    return _grid_from_spans(page)


def _write_table(sheet, rows: list[list[str | None]], start_row: int) -> int:
    """Write a table starting at ``start_row`` and return the next free row.

    Rows whose cells are all empty are dropped: the text strategy infers a row
    boundary for every text line, so a real row arrives followed by a phantom
    empty one, which would push the data down a row.
    """
    written = 0
    for row in rows:
        values = [parse_number(value) for value in row]
        if not any(value not in (None, "") for value in values):
            continue
        for column_index, value in enumerate(values, start=1):
            if value not in (None, ""):
                sheet.cell(row=start_row + written, column=column_index, value=value)
        written += 1
    return start_row + written + 1


def pdf_to_excel(input_path: Path, output_path: Path) -> None:
    """Convert a PDF to an .xlsx with one sheet per page.

    Args:
        input_path: Path to the source PDF
        output_path: Path where the .xlsx will be written

    Raises:
        PDFToExcelError: If the PDF cannot be read or the workbook cannot be saved
    """
    try:
        workbook = Workbook()
        with pymupdf.open(str(input_path)) as pdf:
            if pdf.needs_pass:
                raise UnprocessableInputError(
                    "the PDF is password-protected; unlock it first with /unlock/"
                )
            if pdf.page_count == 0:
                raise UnprocessableInputError("the PDF has no pages")

            for page_number, page in enumerate(pdf, start=1):
                if page_number == 1:
                    sheet = workbook.active
                    sheet.title = f"Pagina {page_number}"
                else:
                    sheet = workbook.create_sheet(title=f"Pagina {page_number}")

                tables = _page_tables(page)
                if tables:
                    next_row = 1
                    for rows in tables:
                        if not rows:
                            continue
                        next_row = _write_table(sheet, rows, next_row)
                else:
                    # No table detected: keep the page text in column A so the
                    # sheet is not empty.
                    for row_index, line in enumerate(page.get_text("text").splitlines(), start=1):
                        text = line.strip()
                        if text:
                            sheet.cell(row=row_index, column=1, value=parse_number(text))

        workbook.save(str(output_path))
    except UnprocessableInputError:
        raise
    except PDFToExcelError:
        raise
    except Exception as e:
        raise PDFToExcelError(f"Error converting PDF to Excel: {e}") from e
