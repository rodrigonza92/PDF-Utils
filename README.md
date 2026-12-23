<div align="center">
  <img src="assets/banner.png" alt="PDF Utils" width="850" />
</div>

<br />

<p align="center">
  <a href="https://github.com/rodrigonza92/PDF-Utils/stargazers"><img src="https://badgen.net/github/stars/rodrigonza92/PDF-Utils?icon=github" alt="GitHub stars" /></a>
  &nbsp;
  <a href="https://github.com/rodrigonza92/PDF-Utils/commits/main"><img src="https://badgen.net/github/last-commit/rodrigonza92/PDF-Utils" alt="Last commit" /></a>
  &nbsp;
  <a href="https://github.com/rodrigonza92/PDF-Utils/blob/main/LICENSE"><img src="https://badgen.net/github/license/rodrigonza92/PDF-Utils" alt="License" /></a>
</p>

**PDF Utils** es una herramienta web autoalojada para convertir y manipular PDFs. Todo el procesamiento ocurre en la propia máquina: los archivos no se envían a servicios de terceros y no quedan guardados en disco.

Interfaz web con una tarjeta por operación, API REST bajo el mismo origen y una imagen Docker autocontenida (FastAPI + LibreOffice + Ghostscript + Tesseract).

## Qué hace

**Manipular PDF**

- Comprimir · Desbloquear · Proteger con contraseña
- Unir · Rotar · Eliminar páginas · Dividir páginas · Separar páginas
- Adjuntar un archivo al PDF · Extraer imágenes · Imágenes a PDF
- Reconocer texto (OCR)

**Convertir a PDF**

- Word (DOC/DOCX/ODT) · Excel (XLS/XLSX/ODS) · PowerPoint (PPT/PPTX/ODP)
- Texto · Markdown · HTML

**Convertir desde PDF**

- PDF a Word · PDF a Excel · PDF a PowerPoint
- PDF a texto · PDF a HTML · PDF a SVG · PDF a imágenes

La lista exacta de tarjetas está en la portada (`/`); cada operación tiene su
ruta documentada en [docs/API-OPERACIONES.md](docs/API-OPERACIONES.md) y
[docs/API_CONVERSIONS.md](docs/API_CONVERSIONS.md).

## Previews

<table>
  <tr>
    <td align="center"><img src="assets/screenshots/portada.png" alt="Portada con las tarjetas de herramientas" width="300"><br><sub>Portada: las 24 herramientas en tres secciones</sub></td>
    <td align="center"><img src="assets/screenshots/comprimir.png" alt="Página de Comprimir PDF" width="440"><br><sub>Comprimir PDF: formulario y nivel de compresión</sub></td>
  </tr>
</table>

## Stack

| Capa | Tecnología |
|---|---|
| Backend | FastAPI 0.167 · Pydantic 2.14 · uvicorn 0.56 · Python 3.12 |
| Motores PDF | PyMuPDF 2.2 · pypdf 7.3 · pikepdf 10.18 · Ghostscript · qpdf |
| Office | LibreOffice headless · pdf2docx · python-docx · python-pptx · openpyxl |
| OCR | OCRmyPDF 17.15 + Tesseract (spa, eng) |
| UI | Jinja2 + Bootstrap, sin bundler |
| Infra | Docker multi-stage · Caddy (producción) · `tmpfs` para temporales |
| Tests | pytest |

## Cómo se levanta

### Docker (recomendado)

```bash
docker compose -f docker/docker-compose.yml up -d --build
# http://localhost:8000
```

La imagen instala LibreOffice, Ghostscript, qpdf y Tesseract, y pesa ~1,3 GB.
Las dependencias de Python se instalan desde `requirements.lock` con
`--require-hashes`. Para cambiarlas:

```bash
uv pip compile requirements.txt -o requirements.lock --python-version 3.12 --generate-hashes
uv pip compile requirements-dev.txt -o requirements-dev.lock --python-version 3.12 --generate-hashes -c requirements.lock
```

Las imágenes base de Docker están fijadas por digest y las GitHub Actions por
SHA; `pip-audit` audita el lock en CI y Dependabot propone actualizaciones
semanales de pip, Docker y Actions.

### Con TLS y Caddy (producción)

```bash
printf 'PDF_HOST=pdf.example.local\n' > docker/.env
docker compose -f docker/docker-compose.prod.yml up -d --build
```

El stack de producción no publica el puerto de la app: sólo Caddy lo alcanza por
la red interna. Los temporales viven en `tmpfs`, el contenedor es de sólo
lectura, sin capabilities y con límites de memoria/CPU/procesos. El runbook
completo, con los ocho chequeos de verificación, está en
[docs/DEPLOY.md](docs/DEPLOY.md).

### Local (sin Docker)

Hacen falta los binarios del sistema que trae la imagen: `ghostscript`, `qpdf`,
`fonts-freefont-ttf`, `libreoffice-writer`, `libreoffice-impress`,
`libreoffice-calc`, `tesseract-ocr`, `tesseract-ocr-spa` y `tesseract-ocr-eng`.

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock
python -m pip install --require-hashes -r requirements-dev.lock
uvicorn app.main:app --port 8000 --reload
```

## Configuración

Todo por variables de entorno, o por un `.env` en la raíz. La plantilla está en
[.env.example](.env.example).

| Variable | Default | Para qué |
|---|---|---|
| `MAX_FILE_SIZE` | `52428800` | tamaño máximo de archivo (50 MiB); por encima devuelve 413 |
| `TEMP_DIR` | `/tmp/pdf_utils` | directorio de trabajo por request |
| `COMPRESSION_QUALITY` | `ebook` | preset de Ghostscript: `screen`, `ebook`, `printer`, `prepress` |
| `GS_TIMEOUT` | `60` | timeout de Ghostscript (s) |
| `CONVERSION_TIMEOUT` | `120` | timeout de conversiones (s) |
| `LIBREOFFICE_ENABLED` | `true` | permite Office → PDF |
| `LIBREOFFICE_PATH` | `""` | ruta a `soffice`; vacío = autodetección |
| `ENABLE_RATE_LIMITING` | `true` | límite por IP |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_PERIOD` | `100` / `60` | peticiones por período (s) |
| `CORS_ALLOW_ORIGINS` | `""` | orígenes CORS explícitos separados por coma (o lista JSON); vacío = mismo origen, sin credenciales ni comodines |
| `HEAVY_CONVERSION_MAX_CONCURRENCY` | `4` | conversiones pesadas simultáneas (excedido: 503) |
| `HEAVY_RATE_LIMIT_REQUESTS` / `HEAVY_RATE_LIMIT_PERIOD` | `5` / `60` | cuota por IP para endpoints pesados (excedida: 429) |
| `ENABLE_CACHE` / `CACHE_TTL` | `true` / `3600` | caché de resultados intermedios |
| `MAX_WORKERS` | `4` | workers de procesamiento |
| `MEMORY_LIMIT_MB` | `2048` | tope de memoria por operación |

## API

Cada operación es un `POST` multipart con el archivo en el campo `file` y
devuelve el artefacto resultante:

```bash
curl -F "file=@informe.docx" -o informe.pdf http://localhost:8000/word-to-pdf/
curl -F "file=@escaneo.pdf" -F "language=spa+eng" -o con-texto.pdf http://localhost:8000/ocr/
curl -F "file=@documento.pdf" -F "quality=ebook" -o comprimido.pdf http://localhost:8000/compress/
```

- Referencia de operaciones (unir, dividir, comprimir, OCR, …): [docs/API-OPERACIONES.md](docs/API-OPERACIONES.md)
- Referencia de conversiones: [docs/API_CONVERSIONS.md](docs/API_CONVERSIONS.md)
- Salud y métricas: `GET /health`, `/performance/stats`, `/performance/metrics`, `/rate-limit/stats`

## Tests

```bash
python -m pytest tests -q
```

Los tests que necesitan LibreOffice se omiten si no hay `soffice` en el sistema
(la imagen Docker sí lo trae). Los de `tests/e2e/` son opt-in con `-m e2e`.
Para validar un stack ya levantado:

```bash
BASE=http://localhost:8000 python scripts/smoke_stack.py
```

## Seguridad

> [!WARNING]
> **No tiene autenticación por diseño**: está pensado para correr en una red interna o detrás de un proxy con TLS. El perímetro es la red, no la aplicación.

Controles y límites aceptados en [SECURITY.md](SECURITY.md). Resumen:

- Tope de archivo en la app (50 MiB, devuelve 413) y en el borde (Caddy, 60 MB).
- Rate limiting por IP.
- Temporales en `tmpfs` en producción; contenedor de sólo lectura, sin root, sin
  capabilities y con límites de recursos.
- Cabeceras de seguridad y TLS en Caddy (`docker/Caddyfile`).

## Límites conocidos

- Sin autenticación, sin cuotas por usuario y sin historial: no se guarda nada.
- OCR con los idiomas instalados en la imagen (`spa`, `eng`) y hasta 100
  páginas por documento.
- El rate limiting usa almacenamiento en memoria: con más de un worker el límite
  se multiplica.
- Un solo proceso uvicorn (el `CMD` de la imagen).
- Las conversiones Office → PDF dependen de LibreOffice; si falta o falla, la
  ruta responde 500 con el motivo en el body.
- Las rutas `/performance/*` y `/rate-limit/*` no están autenticadas.

## Estructura

```
app/        FastAPI: api/routes, api/schemas, core, services, middleware, config,
            templates (UI), static
tests/      unit, api, integration, e2e y fixtures
docker/     Dockerfile, docker-compose.yml, docker-compose.prod.yml, Caddyfile
docs/       API-OPERACIONES, API_CONVERSIONS, DEPLOY, PORT-FROM-STIRLING
scripts/    smoke_stack.py
requirements.txt · requirements.lock · requirements-dev.txt · requirements-dev.lock
```

## Documentación

- [ARCHITECTURE.md](ARCHITECTURE.md) — mapa de capas y decisiones
- [SECURITY.md](SECURITY.md) — postura de seguridad y riesgos aceptados
- [docs/DEPLOY.md](docs/DEPLOY.md) — despliegue con Docker y TLS
- [docs/API-OPERACIONES.md](docs/API-OPERACIONES.md) y [docs/API_CONVERSIONS.md](docs/API_CONVERSIONS.md)
- [docs/PORT-FROM-STIRLING.md](docs/PORT-FROM-STIRLING.md) — qué se portó desde Stirling-PDF

## Licencia

Copyright (C) 2026 Rodrigo Gonza

GNU Affero General Public License v3.0 — ver [LICENSE](LICENSE).

La atribución de terceros (incluido el código portado desde Stirling-PDF bajo MIT) está en [NOTICE](NOTICE).
