"""Custom exceptions for PDF processing.

All exceptions inherit from PDFProcessingError for consistent error handling.
"""


class PDFProcessingError(Exception):
    """Base exception for all PDF processing errors."""
    pass


class UnprocessableInputError(PDFProcessingError):
    """The uploaded file itself cannot be converted, whatever the server does.

    Raised only for what the client can fix by changing the file: empty text or
    Markdown, a Markdown file that is not UTF-8, an encrypted or page-less PDF, an
    unreadable document. Failures of the environment (a missing ``soffice``, a
    timeout, a failed write, an unexpected exception) keep the core's own error
    and stay a server error.
    """
    pass


class PDFCorruptedError(PDFProcessingError):
    """PDF is corrupted or invalid."""
    pass


class PDFEncryptedError(PDFProcessingError):
    """PDF is password-protected."""
    pass


# Compression exceptions
class PDFCompressionError(PDFProcessingError):
    """Base exception for compression errors."""
    pass


class GhostscriptNotAvailable(PDFCompressionError):
    """Ghostscript binary is not available on the system."""
    pass


class CompressionFailed(PDFCompressionError):
    """Compression failed with all available methods."""
    pass


# Other operation exceptions
class MergeError(PDFProcessingError):
    """Error merging PDFs."""
    pass


class ImageConversionError(PDFProcessingError):
    """Error converting images to PDF."""
    pass


class PDFToDocxError(PDFProcessingError):
    """Error converting PDF to DOCX."""
    pass


# Word document processing exceptions
class WordProcessingError(PDFProcessingError):
    """Base exception for Word document processing errors."""
    pass


class WordToPDFError(WordProcessingError):
    """Error converting Word document (DOC/DOCX) to PDF."""
    pass


class PowerPointToPDFError(WordProcessingError):
    """Error converting PowerPoint presentation (PPT/PPTX) to PDF."""
    pass


class ExcelToPDFError(WordProcessingError):
    """Error converting Excel spreadsheet (XLS/XLSX) to PDF."""
    pass


# PyMuPDF operation exceptions
class ImageExtractionError(PDFProcessingError):
    """Error extracting images from PDF."""
    pass


class RotationError(PDFProcessingError):
    """Error rotating PDF pages."""
    pass


class AttachmentError(PDFProcessingError):
    """Error attaching file to PDF."""
    pass


class PageDeletionError(PDFProcessingError):
    """Error deleting PDF pages."""
    pass


class PageSplitError(PDFProcessingError):
    """Error splitting PDF pages."""
    pass


class SinglePageSplitError(PDFProcessingError):
    """Error splitting PDF into single pages."""
    pass


class PikePDFMergeError(PDFProcessingError):
    """Error merging PDFs with pikepdf."""
    pass


class TextToPDFError(PDFProcessingError):
    """Error convirtiendo texto a PDF."""
    pass


class PDFToHTMLError(PDFProcessingError):
    """Error convirtiendo PDF a HTML."""
    pass


class PDFToSVGError(PDFProcessingError):
    """Error convirtiendo PDF a SVG."""
    pass



class PDFToExcelError(PDFProcessingError):
    """Error convirtiendo PDF a Excel."""
    pass



class PDFToWordError(PDFProcessingError):
    """Error convirtiendo PDF a Word."""
    pass


class PDFToPowerPointError(PDFProcessingError):
    """Error convirtiendo PDF a PowerPoint."""
    pass



class PDFToTextError(PDFProcessingError):
    """Error convirtiendo PDF a Text."""
    pass


class HTMLToPDFError(PDFProcessingError):
    """Error convirtiendo HTML a PDF."""
    pass



class MarkdownToPDFError(PDFProcessingError):
    """Error convirtiendo Markdown a PDF."""
    pass
