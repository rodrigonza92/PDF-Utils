"""Application settings using Pydantic.

Centralized configuration loaded from environment variables.
"""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings.
    
    All settings can be overridden with environment variables.
    """
    
    # File handling
    max_file_size: int = 50 * 1024 * 1024  # 50MB default
    temp_dir: Path = Path("/tmp/pdf_utils")
    
    # Ghostscript settings
    gs_timeout: int = 60  # 60 seconds
    compression_quality: str = "ebook"  # screen, ebook, printer, prepress
    
    # Performance settings
    batch_size: int = 50  # Páginas por lote para procesamiento de archivos grandes
    enable_cache: bool = True  # Habilitar caché de resultados intermedios
    cache_max_size: int = 100  # Número máximo de operaciones en caché
    cache_ttl: int = 3600  # TTL de caché en segundos (1 hora)
    memory_limit_mb: int = 2048  # Límite de memoria en MB para operaciones (2GB por defecto)
    max_workers: int = 4  # Número de workers para procesamiento paralelo
    
    # Timeout settings
    default_timeout: int = 60  # Timeout por defecto en segundos
    compression_timeout: int = 60  # Timeout para compresión
    merge_timeout: int = 120  # Timeout para fusión
    conversion_timeout: int = 120  # Timeout para conversiones
    extract_images_timeout: int = 120  # Timeout para extracción de imágenes
    
    # Rate limiting settings
    enable_rate_limiting: bool = True  # Habilitar rate limiting
    rate_limit_requests: int = 100  # Número de solicitudes permitidas
    rate_limit_period: int = 60  # Período en segundos (1 minuto)
    rate_limit_burst: int = 10  # Solicitudes burst permitidas
    rate_limit_storage_type: str = "memory"  # Tipo de almacenamiento: memory, redis
    rate_limit_redis_url: str = "redis://localhost:6379"  # URL de Redis para rate limiting

    # L�mites para conversiones pesadas (LibreOffice, OCR, Ghostscript, etc.)
    heavy_conversion_max_concurrency: int = 4  # Conversiones pesadas simult�neas
    heavy_rate_limit_requests: int = 5  # Solicitudes pesadas permitidas por cliente
    heavy_rate_limit_period: int = 60  # Per�odo del l�mite pesado en segundos
    
    # Allowed MIME types
    allowed_pdf_mime_types: List[str] = [
        "application/pdf",
        "application/vnd.ms-xpsdocument",  # XPS
    ]
    allowed_image_mime_types: List[str] = [
        "image/jpeg",
        "image/png",
        "image/bmp",
        "image/tiff",
        "image/gif",
        "image/webp",
        "image/x-icon",  # ICO
        "image/x-emf",  # EMF
    ]
    allowed_text_mime_types: List[str] = [
        "text/plain",
        "text/html",
    ]
    
    # Word/Office document MIME types
    allowed_word_mime_types: List[str] = [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # .docx
        "application/msword",  # .doc
        "application/vnd.oasis.opendocument.text",  # .odt
        "application/octet-stream",  # Fallback
    ]
    allowed_word_extensions: List[str] = [".docx", ".doc", ".odt"]
    
    # Word to PDF specific timeout
    word_to_pdf_timeout: int = 60  # Timeout para conversiones Word → PDF
    
    # LibreOffice settings
    libreoffice_enabled: bool = True
    libreoffice_path: str = ""  # Auto-detect si está vacío
    libreoffice_timeout: int = 120  # Timeout para conversiones con LibreOffice (segundos)
    
    # PowerPoint MIME types and extensions
    allowed_powerpoint_mime_types: List[str] = [
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",  # .pptx
        "application/vnd.ms-powerpoint",  # .ppt
        "application/vnd.oasis.opendocument.presentation",  # .odp
        "application/octet-stream",  # Fallback para algunos clientes
    ]
    allowed_powerpoint_extensions: List[str] = [".pptx", ".ppt", ".odp"]
    
    # Excel MIME types and extensions
    allowed_excel_mime_types: List[str] = [
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # .xlsx
        "application/vnd.ms-excel",  # .xls
        "application/vnd.oasis.opendocument.spreadsheet",  # .ods
        "application/octet-stream",  # Fallback
    ]
    allowed_excel_extensions: List[str] = [".xlsx", ".xls", ".ods"]
    
    # PowerPoint to PDF and Excel to PDF timeouts
    powerpoint_to_pdf_timeout: int = 60
    excel_to_pdf_timeout: int = 60
    
    # Application settings
    app_name: str = "PDF Utils - Web"
    app_version: str = "1.0.0"
    
    class Config(SettingsConfigDict):
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()
