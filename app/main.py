"""FastAPI application entry point.

Main application file for PDF Utils Web.
"""

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime

from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import settings
from app.middleware import RateLimitMiddleware
from app.api.routes import (
    compress, unlock, merge, images, pdf_to_docx, extract_images,
    rotate, attach, delete_pages, split_pages, split_single_pages, merge_pikepdf,
    pdf_to_word, pdf_to_excel, pdf_to_powerpoint, html_to_pdf,
    pdf_to_html, pdf_to_svg, text_to_pdf,
    pdf_to_text, markdown_to_pdf,
    word_to_pdf,
    powerpoint_to_pdf, excel_to_pdf,
    ocr, protect
)

# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Web-based PDF processing tools: compress, unlock, merge, images to PDF, PDF to DOCX, extract images, rotate, attach, delete pages, split pages, split single pages, pikepdf merge, PDF to Word, PDF to Excel, PDF to PowerPoint, HTML to PDF, PDF to HTML, PDF to SVG, PDF to XPS, Text to PDF, XPS to PDF",
)

def normalize_cors_origins(origins) -> list[str]:
    """Return explicit, usable CORS origins; wildcard entries are ignored.

    The service is same-origin by default. An origin containing ``*`` cannot
    be listed literally and would widen access, so it is dropped instead of
    being forwarded to Starlette.
    """
    normalized: list[str] = []
    for raw in origins or []:
        origin = str(raw).strip().rstrip("/")
        if not origin or "*" in origin:
            continue
        if origin not in normalized:
            normalized.append(origin)
    return normalized


def configure_cors(target_app: FastAPI, origins=None) -> None:
    """Install CORS with explicit origins and without credentials."""
    allow_origins = normalize_cors_origins(
        settings.cors_allow_origins if origins is None else origins
    )
    target_app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )


# Configure CORS: empty by default (same-origin only), explicit origins opt-in.
configure_cors(app)

# Add rate limiting middleware
if settings.enable_rate_limiting:
    app.add_middleware(RateLimitMiddleware)
    print("Rate limiting middleware enabled")

# Configure templates and static files
templates = Jinja2Templates(directory="app/templates")
# El año del footer no se escribe a mano: se calcula en cada render.
templates.env.globals["current_year"] = lambda: datetime.now().year
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Global context for templates
def get_template_context():
    """Get common template context."""
    return {"settings": settings}


def render_template(template_name: str, request: Request, **extra_context):
    """
    Render a template using Jinja2 directly.

    This bypasses Starlette's TemplateResponse which has a bug with
    template caching that causes 'TypeError: unhashable type: dict'.

    Args:
        template_name: Name of the template file
        request: FastAPI Request object
        **extra_context: Additional context variables

    Returns:
        HTMLResponse with rendered template
    """
    from fastapi.responses import HTMLResponse

    context = get_template_context()
    context["request"] = request
    context.update(extra_context)

    template = templates.env.get_template(template_name)
    rendered_content = template.render(**context)

    return HTMLResponse(content=rendered_content)

# Include API routes
app.include_router(compress.router)
app.include_router(unlock.router)
app.include_router(merge.router)
app.include_router(images.router)
app.include_router(pdf_to_docx.router)
app.include_router(extract_images.router)
app.include_router(rotate.router)
app.include_router(attach.router)
app.include_router(delete_pages.router)
app.include_router(split_pages.router)
app.include_router(split_single_pages.router)
app.include_router(merge_pikepdf.router)
app.include_router(pdf_to_word.router)
app.include_router(pdf_to_excel.router)
app.include_router(pdf_to_powerpoint.router)
app.include_router(html_to_pdf.router)
app.include_router(pdf_to_html.router)
app.include_router(pdf_to_svg.router)
app.include_router(text_to_pdf.router)
app.include_router(pdf_to_text.router)
app.include_router(markdown_to_pdf.router)
app.include_router(word_to_pdf.router)
app.include_router(powerpoint_to_pdf.router)
app.include_router(excel_to_pdf.router)
app.include_router(ocr.router)
app.include_router(protect.router)


@app.get("/")
async def root(request: Request):
    """Render home page."""
    return render_template("index.html", request)


@app.get("/compress")
async def compress_page(request: Request):
    """Render compress page."""
    return render_template("compress.html", request)


@app.get("/unlock")
async def unlock_page(request: Request):
    """Render unlock page."""
    return render_template("unlock.html", request)


@app.get("/merge")
async def merge_page(request: Request):
    """Render merge page."""
    return render_template("merge.html", request)


@app.get("/images")
async def images_page(request: Request):
    """Render images page."""
    return render_template("images.html", request)


@app.get("/pdf-to-docx")
async def pdf_to_docx_page(request: Request):
    """Redirect the old duplicate page to the one that is kept."""
    return RedirectResponse(url="/pdf-to-word", status_code=301)


@app.get("/extract-images")
async def extract_images_page(request: Request):
    """Render extract images page."""
    return render_template("extract_images.html", request)


@app.get("/rotate")
async def rotate_page(request: Request):
    """Render rotate page."""
    return render_template("rotate.html", request)


@app.get("/attach")
async def attach_page(request: Request):
    """Render attach page."""
    return render_template("attach.html", request)


@app.get("/delete-pages")
async def delete_pages_page(request: Request):
    """Render delete pages page."""
    return render_template("delete_pages.html", request)


@app.get("/split-pages")
async def split_pages_page(request: Request):
    """Render split pages page."""
    return render_template("split_pages.html", request)


@app.get("/split-single-pages")
async def split_single_pages_page(request: Request):
    """Render split single pages page."""
    return render_template("split_single_pages.html", request)


@app.get("/pdf-to-word")
async def pdf_to_word_page(request: Request):
    """Render PDF to Word page."""
    return render_template("pdf_to_word.html", request)


@app.get("/word-to-pdf")
async def word_to_pdf_page(request: Request):
    """Render Word to PDF page."""
    return render_template("word_to_pdf.html", request)


@app.get("/powerpoint-to-pdf")
async def powerpoint_to_pdf_page(request: Request):
    """Render PowerPoint to PDF page."""
    return render_template("powerpoint_to_pdf.html", request)


@app.get("/excel-to-pdf")
async def excel_to_pdf_page(request: Request):
    """Render Excel to PDF page."""
    return render_template("excel_to_pdf.html", request)


@app.get("/pdf-to-excel")
async def pdf_to_excel_page(request: Request):
    """Render PDF to Excel page."""
    return render_template("pdf_to_excel.html", request)


@app.get("/pdf-to-powerpoint")
async def pdf_to_powerpoint_page(request: Request):
    """Render PDF to PowerPoint page."""
    return render_template("pdf_to_powerpoint.html", request)


@app.get("/html-to-pdf")
async def html_to_pdf_page(request: Request):
    """Render HTML to PDF page."""
    return render_template("html_to_pdf.html", request)


@app.get("/pdf-to-html")
async def pdf_to_html_page(request: Request):
    """Render PDF to HTML page."""
    return render_template("pdf_to_html.html", request)


@app.get("/pdf-to-svg")
async def pdf_to_svg_page(request: Request):
    """Render PDF to SVG page."""
    return render_template("pdf_to_svg.html", request)


@app.get("/text-to-pdf")
async def text_to_pdf_page(request: Request):
    """Render Text to PDF page."""
    return render_template("text_to_pdf.html", request)


@app.get("/pdf-to-text")
async def pdf_to_text_page(request: Request):
    """Render PDF to Text page."""
    return render_template("pdf_to_text.html", request)


@app.get("/ocr")
async def ocr_page(request: Request):
    """Render OCR page."""
    return render_template("ocr.html", request)


@app.get("/protect")
async def protect_page(request: Request):
    """Render protect page."""
    return render_template("protect.html", request)


@app.get("/markdown-to-pdf")
async def markdown_to_pdf_page(request: Request):
    """Render Markdown to PDF page."""
    return render_template("markdown_to_pdf.html", request)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
    }


@app.get("/performance/stats")
async def performance_stats():
    """Get performance statistics."""
    from app.core.performance import (
        get_memory_usage,
        get_system_memory_info,
        get_cpu_usage,
        get_disk_usage,
        get_performance_metrics
    )
    
    metrics = get_performance_metrics()
    summary = metrics.get_summary()
    
    return {
        "memory": {
            "current_mb": get_memory_usage(),
            "system": get_system_memory_info()
        },
        "cpu": {
            "usage_percent": get_cpu_usage()
        },
        "disk": get_disk_usage(),
        "metrics_summary": summary,
        "settings": {
            "batch_size": settings.batch_size,
            "enable_cache": settings.enable_cache,
            "cache_max_size": settings.cache_max_size,
            "cache_ttl": settings.cache_ttl,
            "memory_limit_mb": settings.memory_limit_mb,
            "max_workers": settings.max_workers
        }
    }


@app.get("/performance/metrics")
async def get_metrics(operation: str = None, limit: int = 100):
    """Get performance metrics.
    
    Args:
        operation: Optional operation name to filter
        limit: Maximum number of metrics to return
    """
    from app.core.performance import get_performance_metrics
    
    metrics = get_performance_metrics()
    return {
        "metrics": metrics.get_metrics(operation=operation, limit=limit),
        "summary": metrics.get_summary(operation=operation)
    }


@app.delete("/performance/metrics")
async def clear_metrics(operation: str = None):
    """Clear performance metrics.
    
    Args:
        operation: Optional operation name to clear (None for all)
    """
    from app.core.performance import get_performance_metrics
    
    metrics = get_performance_metrics()
    metrics.clear(operation=operation)
    
    return {
        "message": "Metrics cleared",
        "operation": operation or "all"
    }


@app.get("/performance/cache/stats")
async def cache_stats():
    """Get cache statistics."""
    from app.core.performance import get_operation_cache
    
    cache = get_operation_cache()
    return cache.get_stats()


@app.delete("/performance/cache")
async def clear_cache():
    """Clear operation cache."""
    from app.core.performance import get_operation_cache
    
    cache = get_operation_cache()
    cache.clear()
    
    return {
        "message": "Cache cleared"
    }


@app.get("/rate-limit/stats")
async def rate_limit_stats():
    """Get rate limiting statistics."""
    from app.core.rate_limit import get_rate_limiter
    
    rate_limiter = get_rate_limiter()
    return rate_limiter.get_stats()


@app.delete("/rate-limit/clear")
async def clear_rate_limits():
    """Clear all rate limit data."""
    from app.core.rate_limit import get_rate_limiter
    
    rate_limiter = get_rate_limiter()
    rate_limiter.clear_all()
    
    return {
        "message": "Rate limit data cleared"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Enable auto-reload for development
    )
