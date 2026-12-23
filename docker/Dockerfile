# ============================================================
# STAGE 1: Builder — Mono + .NET packages pesados
# ============================================================
FROM python:3.13-slim@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534 AS builder

ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY
ENV HTTP_PROXY=${HTTP_PROXY} HTTPS_PROXY=${HTTPS_PROXY} NO_PROXY=${NO_PROXY} \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Configure apt proxy.
RUN set -eu; \
    echo "Acquire::http::Proxy \"${HTTP_PROXY}\";" > /etc/apt/apt.conf.d/proxy.conf; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    apt-get clean; \
    rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/proxy.conf

WORKDIR /app


# ============================================================
# STAGE 2: Runtime — producción
# ============================================================
FROM python:3.13-slim@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534 AS runtime
LABEL org.opencontainers.image.title="PDF Utils" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.description="Herramientas PDF autohospedadas: convertir, comprimir, OCR, organizar"

ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY
ENV HTTP_PROXY=${HTTP_PROXY} HTTPS_PROXY=${HTTPS_PROXY} NO_PROXY=${NO_PROXY} \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Paquetes apt: --no-install-recommends; las versiones las fija el snapshot
# Debian de la imagen base pineada por digest (fijarlas acá exigiría además
# fijar un snapshot de Debian).
RUN set -eu; \
    echo "Acquire::http::Proxy \"${HTTP_PROXY}\";" > /etc/apt/apt.conf.d/proxy.conf; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        ghostscript qpdf fonts-freefont-ttf \
        libreoffice-writer libreoffice-impress libreoffice-calc \
        tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng; \
    apt-get clean; \
    rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/proxy.conf; \
    rm -rf /usr/share/doc /usr/share/man /usr/share/locale

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages

COPY requirements.txt requirements.lock ./
# Instala desde el lock con hashes: mismo árbol en cada build.
# Al cambiar requirements.txt:
# uv pip compile requirements.txt -o requirements.lock --python-version 3.12 --generate-hashes
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY app/ ./app/

RUN mkdir -p /tmp/pdf_utils \
    && addgroup --system --gid 1001 appgroup \
    && adduser --system --uid 1001 --ingroup appgroup --no-create-home appuser \
    && chown -R appuser:appgroup /app /tmp/pdf_utils

ENV HOME=/tmp
USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
