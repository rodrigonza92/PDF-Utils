# ARCHITECTURE.md

Documento de arquitectura de **PDF Utils Web**. Verificado contra el árbol de trabajo en el commit `fbde743`; cuando el documento y el código discrepen, manda el código.

---

## 1. Qué es

Una aplicación web monolítica que expone 26 operaciones sobre PDF (comprimir, unir, dividir, rotar, proteger, desbloquear, extraer imágenes, adjuntar archivos, OCR y conversiones en ambas direcciones) a través de una API REST y una interfaz Jinja2 server-rendered.

El objetivo operativo es concreto: procesar documentos dentro de una red interna sin sacarlos de ella, con una imagen Docker autocontenida y sin SDKs comerciales.

---

## 2. Principios que el código realmente sigue

Estos cinco principios están implementados; son los que hay que respetar al agregar una operación nueva.

1. **Sólo motores libres, sin SDKs comerciales.** `requirements.txt` instala únicamente PyMuPDF, pikepdf, PyPDF2, pdf2docx, python-docx, python-pptx, openpyxl, markdown, ocrmypdf, Pillow. No hay Aspose ni Spire. Las herramientas de sistema (Ghostscript, qpdf, LibreOffice, Tesseract) se llaman por `subprocess`, nunca por binding.
2. **Un único motor por operación.** No hay cadenas de fallback entre librerías. Cada operación elige un motor y falla con un error de dominio claro. La única excepción es la compresión, donde la cadena sí es parte del diseño (§11).
3. **Aislamiento por subproceso para lo externo.** Todo binario externo se ejecuta con `subprocess.run(capture_output=True, timeout=...)`, se traduce su `stderr` a un mensaje de dominio y se limpia su salida parcial. Nunca se deja un proceso huérfano.
4. **Nunca empeorar el resultado.** La compresión verifica que la salida no sea más grande que la entrada; si lo es, devuelve el original (§11).
5. **Los temporales no sobreviven al request.** Cada request trabaja en un workspace propio dentro de `settings.temp_dir` y se destruye con `BackgroundTask` después de enviar la respuesta (§8).

---

## 3. Mapa de capas

```
┌──────────────────────────────────────────────────────────────┐
│  Presentación                                                │
│  app/main.py · app/templates/ (26) · app/static/             │
│  Páginas Jinja2 + endpoints de operación (health, métricas)   │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│  API REST                                                    │
│  app/api/routes/ (26 routers) · schemas.py · dependencies.py │
│  Validación de entrada, contrato HTTP, mapeo de errores      │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│  Middleware (Starlette)                                      │
│  CORSMiddleware (allow_origins=["*"]) · RateLimitMiddleware   │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│  Dominio — app/core/                                         │
│  Un orquestador por operación + motores + transversales      │
│  (exceptions, common, performance, rate_limit)               │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│  Servicios — app/services/file_manager.py                    │
│  Upload, workspace por request, borrado diferido             │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────┐
│  Externo                                                     │
│  ghostscript · qpdf · LibreOffice · tesseract                │
│  PyMuPDF · pikepdf · PyPDF2 · pdf2docx · python-docx/pptx     │
│  openpyxl · markdown · Pillow · filesystem (/tmp/pdf_utils)   │
└──────────────────────────────────────────────────────────────┘
```

La dependencia va en un solo sentido: `api` conoce `core` y `services`, `core` no conoce `api`. La única violación deliberada es que `core` importa `app.config.settings`.

---

## 4. Estructura del repositorio

```
app/
├── main.py                  # App FastAPI, CORS, rate limit, páginas, ops
├── api/
│   ├── routes/              # 26 routers, uno por operación
│   ├── schemas.py           # Modelos Pydantic de request
│   └── dependencies.py      # Validadores de upload (MIME, tamaño, estructura)
├── config/settings.py       # Settings (pydantic-settings) + .env
├── core/
│   ├── exceptions.py        # Jerarquía de errores de dominio
│   ├── common.py            # Validadores de archivo + sanitize_filename
│   ├── compress.py          # Compresión (Ghostscript → qpdf → pikepdf)
│   ├── performance.py       # Cache, batching, timeout, monitor
│   ├── rate_limit.py        # Limitador con storage memory/redis
│   ├── office_to_pdf/       # Word/PowerPoint/Excel → PDF (LibreOffice)
│   └── *_open.py            # Conversores PDF (PyMuPDF/openpyxl/pptx/docx)
├── middleware/rate_limit.py # RateLimitMiddleware (BaseHTTPMiddleware)
├── services/file_manager.py # FileManager + cleanup_workspace
├── templates/               # 26 plantillas Jinja2
└── static/                  # css, js, fonts, img, favicon
docker/                      # Dockerfile, compose dev/prod, Caddyfile
docs/                        # 8 documentos operativos y de API
scripts/smoke_stack.py       # Smoke test contra un servicio levantado
tests/                       # 30 archivos, ver §19
```

> `app/core/aspose_pdf/` y `app/core/spire_pdf/` existen pero **no contienen código**: sólo `__pycache__` residual de una versión anterior basada en SDKs comerciales. No forman parte de la arquitectura y se pueden borrar.

---

## 5. Presentación

### 5.1 `app/main.py`

Un solo módulo cumple tres roles:

1. **Construcción de la app**: `FastAPI(title=..., version=...)`, `CORSMiddleware(allow_origins=["*"])` — decisiones tomadas para uso en LAN —, y `RateLimitMiddleware` sólo si `settings.enable_rate_limiting` está activo.
2. **Páginas**: 26 `@app.get` que devuelven HTML. Nombres de página y prefijos de API coinciden (`/compress`, `/merge`, `/pdf-to-word`, …). `/pdf-to-docx` es un **301** a `/pdf-to-word`: la conversión se unificó y el nombre viejo se conserva por los enlaces guardados.
3. **Superficie operativa**: `/health`, `/performance/stats`, `/performance/metrics` (GET/DELETE), `/performance/cache/stats`, `/performance/cache` (DELETE), `/rate-limit/stats`, `/rate-limit/clear` (DELETE).

**`render_template()`** (`main.py:56`) no usa `Jinja2Templates.TemplateResponse`: lo evita por un bug de cacheo de plantillas de Starlette que levanta `TypeError: unhashable type: dict`. Renderiza con `templates.env.get_template(...).render(**ctx)` y envuelve en `HTMLResponse`. Cualquier página nueva pasa por acá.

### 5.2 Plantillas y assets

- `base.html` define dos bloques (`title`, `content`), una navbar fija y un `#successModal` global. El pie muestra `settings.app_version`.
- Bootstrap 5.3 se carga desde `cdn.jsdelivr.net` **con `integrity` (SRI)**, `crossorigin="anonymous"` y `referrerpolicy="no-referrer"`. La tipografía viene de Google Fonts sin SRI.
- Los iconos son un subset propio de Tabler (`static/css/icons.css` → `static/fonts/tabler-subset.woff2`, ~8,5 KB): no se carga el paquete completo.
- `static/css/style.css` define tokens de diseño en `:root` y tres cortes responsive (768 px, 575.98 px, `prefers-reduced-motion`).

### 5.3 `static/js/main.js`

Un único archivo (sin build step) con una API global que todas las páginas comparten:

| Helper | Rol |
| --- | --- |
| `initializeSuccessModal()` | Construye el modal de Bootstrap y reintenta hasta que `bootstrap` esté disponible |
| `showSuccessModal({title, message, downloadUrl, downloadFilename})` | Modal con enlace de descarga |
| `showProgress(message)` / `hideProgress()` | Estado de progreso durante el upload |
| `showError(message)` / `hideError()` | Banda de error inline — la interfaz no depende de `alert()` |
| `formatFileSize(bytes)` | Tamaños legibles |
| `resetForm()`, `getById()`, `safeSet()`, `safeAddEventListener()` | Utilidades defensivas de DOM |

Debajo de esa API, el archivo tiene un bloque por página, activado por `DOMContentLoaded` según el `id` del formulario presente. Ese patrón es el que corresponde al agregar una herramienta: un `if (getById('<pagina>Form'))` y no un archivo nuevo.

---

## 6. API REST

### 6.1 Routers

Cada módulo de `app/api/routes/` declara `router = APIRouter(prefix="/<operación>", tags=[...])` y un único `POST /`. La tabla completa:

| Prefijo | Módulo de dominio | Motor |
| --- | --- | --- |
| `/compress` | `compress.compress_pdf` | Ghostscript → qpdf → pikepdf |
| `/unlock` | `unlock` | pikepdf |
| `/protect` | `protect_open` | PyMuPDF |
| `/merge` | `merge.merge_pdfs` | PyPDF2 |
| `/merge-pikepdf` | `merge_pikepdf` | pikepdf |
| `/split-pages` | `split_pages` | PyMuPDF |
| `/split-single-pages` | `split_single_pages` | pikepdf |
| `/delete-pages` | `delete_pages` | PyMuPDF |
| `/rotate` | `rotate` | PyMuPDF |
| `/attach` | `attach` | PyMuPDF |
| `/extract-images` | `extract_images` | PyMuPDF + `zipfile` |
| `/images` | `images_to_pdf` | Pillow + PyPDF2 |
| `/pdf-to-word` | `pdf_to_word_open` | PyMuPDF + python-docx |
| `/pdf-to-docx` | `pdf_to_docx` | pdf2docx (fallback a `pdf_to_word`) |
| `/pdf-to-excel` | `pdf_to_excel_open` | PyMuPDF + openpyxl |
| `/pdf-to-powerpoint` | `pdf_to_powerpoint_open` | PyMuPDF + python-pptx |
| `/pdf-to-html` | `pdf_to_html_open` | PyMuPDF (imágenes base64) |
| `/pdf-to-svg` | `pdf_to_svg_open` | PyMuPDF |
| `/pdf-to-text` | `pdf_to_text_open` | PyMuPDF |
| `/text-to-pdf` | `text_to_pdf_open` | PyMuPDF |
| `/html-to-pdf` | `html_to_pdf_open` | LibreOffice |
| `/markdown-to-pdf` | `markdown_to_pdf_open` | `markdown` → HTML → LibreOffice |
| `/word-to-pdf` | `office_to_pdf` | LibreOffice |
| `/powerpoint-to-pdf` | `office_to_pdf` | LibreOffice |
| `/excel-to-pdf` | `office_to_pdf` | LibreOffice |
| `/ocr` | `ocr_open` | `ocrmypdf` (Tesseract) |

Las tres conversiones Office → PDF devuelven `FileResponse` directamente; el resto también responde con el artefacto binario, salvo compresión, que agrega cabeceras de medición.

### 6.2 Schemas (`app/api/schemas.py`)

Los archivos viajan como `multipart/form-data`, así que la mayoría de los modelos son cuerpos vacíos y los parámetros reales son `Form(...)` en el router. Los que sí llevan datos:

| Modelo | Campos |
| --- | --- |
| `RotateRequest` | `rotation` (0–270, múltiplo de 90), `page_number` (−1 = todas) |
| `AttachRequest` | `page_number`, `x_position`, `y_position` |
| `DeletePagesRequest` | `mode` (`single`/`range`/`list`), `page_number`, `from_page`, `to_page`, `pages` |
| `SplitPagesRequest` | `rows` (1–10), `columns` (1–10) |
| `SuccessResponse` / `ErrorResponse` / `DownloadResponse` / `FileListResponse` | Envoltorios genéricos; **no se usan como `response_model`** en ninguna ruta |

### 6.3 Dependencies (`app/api/dependencies.py`)

Un `FileManager` singleton, obtenido por `get_file_manager()`, y un validador por familia de archivo:

| Dependency | Contrato |
| --- | --- |
| `validate_pdf_upload` | MIME permitido → **415**; tamaño → **413**; estructura PDF → **422** (borra el archivo si falla) |
| `validate_image_upload` | MIME + estructura de imagen (el tamaño lo controla `save_upload_file`) |
| `validate_html_upload` | MIME + comprobación de que el contenido sea HTML real |
| `validate_word_upload` / `validate_powerpoint_upload` / `validate_excel_upload` | MIME → **415**, tamaño → **413**, estructura → **422** |

Regla: el validador siempre **borra el archivo subido** cuando rechaza, para que un request inválido no deje basura en el temporal compartido.

---

## 7. Contrato de referencia: `POST /compress/`

Es la ruta más completa y sirve de plantilla.

```
POST /compress/
  file     : UploadFile (obligatorio)
  quality  : Form, "screen" | "ebook" | "printer" | "prepress"  (default "ebook")
```

1. `validate_pdf_upload(file, file_manager)` → guarda en `settings.temp_dir` y devuelve el `Path`.
2. `CompressionProfile(quality.lower())`; un valor desconocido es **400** `{"detail": "Invalid quality: ..."}`.
3. Se abre un workspace propio: `file_manager.get_temp_dir("compress")`.
4. `with_timeout(settings.compression_timeout)` (60 s) envolviendo `memory_cleanup()` y `compress_pdf(...)`.
5. Respuesta: `FileResponse(media_type="application/pdf", filename="compressed_<original>")` con `X-File-Size`, `X-Original-Size` y `X-Processing-Time`, y `background=BackgroundTask(cleanup_workspace, workspace, input_path)`.
6. `PerformanceMonitor("compress_pdf")` mide y registra en `get_performance_metrics()`.

El patrón es uniforme en todo el proyecto: **validar → workspace propio → procesar → responder con el artefacto → limpiar en background**.

---

## 8. Servicios: `FileManager` y ciclo de vida de temporales

`app/services/file_manager.py`

| Miembro | Rol |
| --- | --- |
| `save_upload_file(upload_file)` | Valida tamaño contra `max_file_size` (**413**), sanitiza el nombre, evita colisiones con `stem_N.suffix` y escribe con `aiofiles` |
| `validate_file_size(path)` | **413** si el archivo en disco excede el límite |
| `create_temp_directory(prefix)` / `get_temp_dir(prefix)` | `tempfile.mkdtemp` dentro de `settings.temp_dir` |
| `get_temp_path(filename)` | Ruta dentro del temporal compartido |
| `delete_paths(*paths)` | Borra lo que exista, sin propagar `OSError` |
| `cleanup_temp_files(temp_dir)` | Limpieza masiva (arranque/administración) |
| `cleanup_workspace(workspace, *inputs)` | Función de módulo pensada como `BackgroundTask`: `rmtree` del workspace y `unlink` de cada entrada |

**Ciclo de vida canónico**

```
upload → /tmp/pdf_utils/<archivo>            (compartido, save_upload_file)
       → /tmp/pdf_utils/<op>XXXX/            (workspace por request)
       → salida dentro del workspace
       → FileResponse(..., background=BackgroundTask(cleanup_workspace, workspace, input))
       → el cliente recibe el cuerpo y recién ahí se borra todo
```

Si el request falla antes de responder, el `finally` de la ruta llama a `cleanup_workspace` igual. Consecuencia: un request no deja archivos detrás, ni en éxito ni en error. En producción este directorio vive en **tmpfs**, así que nada toca el disco (§18).

---

## 9. Dominio: `app/core/`

### 9.1 Transversales

- **`exceptions.py`** — jerarquía única para todo el dominio, con `PDFProcessingError` como raíz y `UnprocessableInputError` como la única subclase que significa "la culpa es del archivo que subió el usuario" (§14).
- **`common.py`** — `validate_pdf_file`, `validate_image_file`, `validate_word_file`, `validate_powerpoint_file`, `validate_excel_file`, `get_pdf_page_count`, `sanitize_filename`. Todo lo que decide si un archivo sirve vive acá, no en las rutas.
- **`performance.py`** — cache, batching, timeout, monitor (§16).
- **`rate_limit.py`** — limitador y storages (§15).

### 9.2 Orquestadores

Un módulo por operación, sin estado, con funciones síncronas que reciben `Path` y escriben en un `Path` de salida. La firma es deliberadamente angosta: el orquestador no conoce HTTP ni sabe de uploads. Eso es lo que hace testeable el dominio sin levantar la app.

Las variantes `*_open.py` son las implementaciones basadas en librerías libres (PyMuPDF, python-docx, python-pptx, openpyxl, `markdown`). El sufijo `_open` las distingue de las que usaban SDKs comerciales; de esas sólo sobreviven los nombres de directorio vacíos mencionados en §4.

### 9.3 `office_to_pdf/`

```
office_to_pdf/
├── __init__.py           # exporta convert_word_to_pdf, convert_powerpoint_to_pdf, convert_excel_to_pdf
├── libreoffice.py        # único motor: detección del binario + invocación
├── word_to_pdf.py        # coordinador Word → PDF
├── powerpoint_to_pdf.py  # coordinador PowerPoint → PDF
└── excel_to_pdf.py       # coordinador Excel → PDF
```

Los tres coordinadores son idénticos en forma: validan la extensión, verifican `settings.libreoffice_enabled`, verifican que el binario exista, invocan `LibreOfficeProcessor.convert_to_pdf()` y traducen **cualquier** excepción a su error de dominio (`WordToPDFError`, `PowerPointToPDFError`, `ExcelToPDFError`). Ver §12.

---

## 10. Motores de conversión

| Conversión | Implementación | Notas |
| --- | --- | --- |
| PDF → Word/DOCX | `pdf_to_word_open` (PyMuPDF + python-docx) | Extrae texto y tablas con geometría de página. `pdf_to_docx` usa `pdf2docx` y cae a esta implementación |
| PDF → Excel | `pdf_to_excel_open` | Detecta columnas por posición (`_cluster_starts`) y escribe tablas con openpyxl |
| PDF → PowerPoint | `pdf_to_powerpoint_open` | Una diapositiva por página; imágenes y texto reescalados al tamaño de la página |
| PDF → HTML | `pdf_to_html_open` | Imágenes embebidas como base64 para que el HTML sea autocontenido |
| PDF → SVG | `pdf_to_svg_open` | Un SVG por página, apilados verticalmente |
| PDF → texto | `pdf_to_text_open` | Texto plano por página |
| Texto → PDF | `text_to_pdf_open` | `insert_text` con `textwrap` |
| HTML → PDF | `html_to_pdf_open` | Vía LibreOffice |
| Markdown → PDF | `markdown_to_pdf_open` | `markdown` → HTML temporal → LibreOffice |
| Office → PDF | `office_to_pdf` | Vía LibreOffice |
| PDF → imágenes / imágenes → PDF | `extract_images` / `images_to_pdf` | PyMuPDF + `zipfile` / Pillow + PyPDF2 |
| OCR | `ocr_open` | CLI `ocrmypdf` sobre Tesseract |

Ninguna de estas operaciones mantiene un proceso vivo entre requests: el binario externo se lanza, se espera con timeout y se descarta.

---

## 11. Compresión: cadena e invariantes

`app/core/compress.py` es el único módulo con una cadena real de motores, y la cadena es el diseño.

**Perfiles** (`CompressionProfile`): `screen`, `ebook` (default), `printer`, `prepress` — se traducen a los presets `/screen`, `/ebook`, `/printer`, `/prepress` de Ghostscript. `PROFILE_AGGRESSIVENESS` ordena de menos a más agresivo.

**Flujo de `compress_pdf(input_pdf, output_pdf, profile, *, target_size=None)`**

1. Workspace temporal propio (`pdfutils-compress-`).
2. `_check_ghostscript()`: si `gs` no está en el PATH, `GhostscriptNotAvailable`.
3. Para cada perfil de `_profile_sequence(profile, target_size)` (sin `target_size`, uno solo; con `target_size`, degradando hacia `screen`): `_compress_with_ghostscript`. Un fallo corta el bucle conservando el error.
4. Si no hay candidato válido → **fallback a pikepdf** (`optimize_content` + `compress_streams` + object streams). Si pikepdf también falla, el error encadena ambos mensajes.
5. Si existe `qpdf`: pase final `--linearize --object-streams=generate`. Su fallo **nunca** invalida el candidato: se registra como warning. El código de salida 3 se trata como warning, no como error.
6. **Invariante "nunca crece"**: si la salida es mayor que la entrada, se devuelve el original con `profile=None` y `method="original"`, más un warning.
7. `CompressionResult` documenta lo que pasó: `output`, `profile`, `method` (`ghostscript` | `ghostscript+qpdf` | `pikepdf` | `original`), `original_size`, `output_size`, `attempts`, `warnings`.

**Por qué la cadena está bien:** el usuario nunca recibe un archivo más grande ni un error opaco. Si Ghostscript no está, pikepdf igual comprime. Si qpdf no está o falla, se entrega el resultado de Ghostscript.

> La ruta `POST /compress/` hoy descarta el `CompressionResult` y arma las cabeceras desde `stat()`. El dato de qué método se usó está disponible pero no se expone; es una mejora pendiente, no un bug.

---

## 12. Office → PDF: LibreOffice como único motor

**Detección del binario** (`libreoffice.py`), en este orden:

1. `settings.libreoffice_path`, si está definido y existe.
2. `shutil.which("libreoffice")` o `shutil.which("soffice")`.
3. Una lista de 12 rutas candidatas (`/usr/bin`, `/opt/libreoffice*/program/soffice`, macOS, Windows).

Si no encuentra nada, la construcción de `LibreOfficeProcessor` levanta el error de dominio correspondiente: **falla al inicio, no a mitad de la conversión**.

**Invocación**:

```
soffice --headless --norestore --nofirststartwizard --convert-to pdf --outdir <dir> <input>
```

- Timeout: `settings.libreoffice_timeout` (120 s).
- `env={"HOME": "/tmp"}` — el entorno se **reemplaza completo**. No es un descuido: LibreOffice necesita un perfil escribible y en producción el contenedor es de sólo lectura, así que `/tmp` (tmpfs) es el único lugar posible.
- `--outdir` obliga a renombrar `input_stem.pdf` al nombre de salida pedido.
- Todo fallo (exit code distinto de cero, salida ausente, timeout, `OSError`) se convierte en el error de dominio con el `stderr` recortado.

**Requisitos de plataforma que no son obvios** y están resueltos en `docker-compose.prod.yml`: `shm_size: 512m` (LibreOffice se cuelga con el `/dev/shm` de 64 MB que Docker da por defecto) y `HOME=/tmp`.

---

## 13. OCR

`ocr_open.py` ejecuta el CLI `ocrmypdf` (que a su vez usa Tesseract) sobre el PDF de entrada, con los idiomas instalados en la imagen (`spa`, `eng`). Antes de invocar, cuenta páginas y comprueba si ya hay texto, para no re-OCRear un documento que ya lo tiene. Errores: `ocrmypdf` ausente y timeout son casos explícitos, no genéricos.

---

## 14. Errores y mapeo a HTTP

**Jerarquía** (`app/core/exceptions.py`):

```
PDFProcessingError
├── UnprocessableInputError        # el archivo del usuario no sirve → 422
├── PDFCorruptedError
├── PDFEncryptedError
├── PDFCompressionError
│   ├── GhostscriptNotAvailable
│   └── CompressionFailed
├── WordProcessingError
│   ├── WordToPDFError
│   ├── PowerPointToPDFError
│   └── ExcelToPDFError
└── (una subclase por operación: MergeError, ImageConversionError,
     PDFToDocxError, ImageExtractionError, RotationError, AttachmentError,
     PageDeletionError, PageSplitError, SinglePageSplitError,
     PikePDFMergeError, TextToPDFError, PDFToHTMLError, PDFToSVGError,
     PDFToExcelError, PDFToWordError, PDFToPowerPointError, PDFToTextError,
     HTMLToPDFError, MarkdownToPDFError)
```

**Mapeo**: no hay `add_exception_handler` global. Cada ruta hace su propio `try/except` con este patrón:

```python
try:
    ...
except HTTPException:
    raise
except UnprocessableInputError as e:
    raise HTTPException(status_code=422, detail=str(e)) from e
except Exception as e:
    raise HTTPException(status_code=500, detail=f"...: {e}") from e
```

**Consecuencia real, y hay que conocerla:** el **422** sólo existe en las rutas que atrapan `UnprocessableInputError` explícitamente (las conversiones PDF → X, OCR, protect, compresión vía dependencia). Las rutas Office → PDF sólo atrapan su `WordProcessingError` y devuelven **500** incluso cuando el problema es un `.docx` ilegible. Al agregar una ruta, atrapar `UnprocessableInputError` es obligatorio si se quiere distinguir culpa del cliente de falla del servidor.

---

## 15. Rate limiting

**Componentes**

- `app/core/rate_limit.py`: `RateLimitInfo`, `RateLimitStorage` (base), `MemoryRateLimitStorage`, `RedisRateLimitStorage`, `RateLimiter`, `get_rate_limiter()`, `reset_rate_limiter()`.
- `app/middleware/rate_limit.py`: `RateLimitMiddleware(BaseHTTPMiddleware)`, `RateLimitExceeded`, `check_rate_limit_dependency`.

**Algoritmo**: contador de **ventana fija** por cliente (`settings.rate_limit_period`, 60 s) con una **sub-ventana de burst de 1 segundo** (`rate_limit_burst`, 10) que corta ráfagas. La clave es un hash de IP + endpoint; las IPv6 se agrupan por /64.

**Identificación del cliente**: `X-Forwarded-For` (primer salto) → `X-Real-IP` → `request.client.host` → `"unknown"`. Detrás de Caddy esto funciona porque el proxy agrega el header.

**Storage**: `memory` (default, dict por proceso) o `redis`. Con Redis configurado y no disponible, **degrada en silencio a memoria** en vez de fallar: el límite se sigue aplicando, pero por proceso. Conviene saberlo antes de asumir un contador compartido.

**Respuesta**: cabeceras `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` en cada respuesta permitida; **429** con `{error, message, retry_after, limit, period}` y `Retry-After` cuando se bloquea. Se excluyen `/health`, `/static`, `/docs`, `/openapi.json`, `/redoc` y los métodos `OPTIONS`/`HEAD`.

**Limitación conocida**: con storage en memoria y varios procesos/workers, cada uno cuenta por separado; el límite efectivo se multiplica. En la imagen el `CMD` de uvicorn no usa `--workers`, así que hoy hay un solo proceso, pero la configuración no lo garantiza.

---

## 16. Performance

`app/core/performance.py` ofrece cuatro cosas y no hay que confundirlas:

| Grupo | API |
| --- | --- |
| Batching | `process_in_batches(total, batch_size, func)` (secuencial), `process_in_batches_parallel(...)` (ThreadPoolExecutor, `settings.max_workers`), `should_use_batch_processing`, `get_optimal_batch_size`, `estimate_processing_time` |
| Cache | `OperationCache` (LRU por timestamp, TTL), `get_operation_cache()`, `@cached_operation(max_size, ttl)` con `cache_clear`/`cache_delete`/`cache_stats` |
| Timeout y memoria | `with_timeout(segundos)`, `TimeoutException`, `validate_memory_usage`, `memory_cleanup()` (fuerza `gc.collect()`) |
| Observabilidad | `PerformanceMonitor(operation)` → `start()`/`stop()` con tiempo y memoria, `PerformanceMetrics.record/get_metrics/get_summary`, `get_memory_usage`, `get_cpu_usage`, `get_disk_usage`, `get_system_memory_info` |

**Advertencia de diseño**: `with_timeout` sólo verifica el tiempo transcurrido **al salir** del bloque; no puede interrumpir una llamada en curso. Protege contra un trabajo que termina tarde, no contra uno que se cuelga. El único timeout que realmente corta es el `timeout=` del `subprocess.run` en cada motor externo.

---

## 17. Configuración

`app/config/settings.py` — `Settings(BaseSettings)` con `env_file=".env"`, `case_sensitive=False`. Un singleton `settings` importado en todo el proyecto.

| Grupo | Campos (defaults) |
| --- | --- |
| Archivos | `max_file_size` (50 MB), `temp_dir` (`/tmp/pdf_utils`), listas `allowed_*_mime_types` y `allowed_*_extensions` por familia |
| Ghostscript | `gs_timeout` (60), `compression_quality` (`ebook`) |
| Performance | `batch_size` (50), `enable_cache`, `cache_max_size` (100), `cache_ttl` (3600), `memory_limit_mb` (2048), `max_workers` (4) |
| Timeouts | `default_timeout` (60), `compression_timeout` (60), `merge_timeout` (120), `conversion_timeout` (120), `extract_images_timeout` (120) |
| Rate limiting | `enable_rate_limiting`, `rate_limit_requests` (100), `rate_limit_period` (60), `rate_limit_burst` (10), `rate_limit_storage_type` (`memory`), `rate_limit_redis_url` |
| LibreOffice | `libreoffice_enabled`, `libreoffice_path` (vacío = autodetect), `libreoffice_timeout` (120) |
| Office | `word_to_pdf_timeout`, `powerpoint_to_pdf_timeout`, `excel_to_pdf_timeout` (60) |
| App | `app_name`, `app_version` (visible en el pie de página) |

Las variables de entorno del orquestador (`MAX_FILE_SIZE`, `COMPRESSION_QUALITY`, `GS_TIMEOUT`, `DEFAULT_TIMEOUT`, `CONVERSION_TIMEOUT`, `ENABLE_RATE_LIMITING`, …) sobrescriben estos valores sin tocar código.

---

## 18. Despliegue

### 18.1 Imagen (`docker/Dockerfile`)

Dos etapas, ambas `python:3.12-slim`. La etapa runtime instala las dependencias de **sistema** que el código necesita en tiempo de ejecución:

```
ghostscript qpdf fonts-freefont-ttf
libreoffice-writer libreoffice-impress libreoffice-calc
tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng
```

Después copia `requirements.txt`, instala con `pip --no-cache-dir`, copia `app/`, crea `/tmp/pdf_utils`, crea el usuario `appuser` (uid 1001) y corre como ese usuario. `ENV HOME=/tmp`. `EXPOSE 8000`. `HEALTHCHECK` contra `/health` cada 30 s. `CMD` = `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

### 18.2 `docker-compose.yml` (desarrollo)

Publica `8000:8000`, volumen nombrado para `/tmp/pdf_utils`, tres variables de entorno (`MAX_FILE_SIZE`, `COMPRESSION_QUALITY`, `GS_TIMEOUT`) más los proxies.

### 18.3 `docker-compose.prod.yml` (servidor con TLS)

La app **no publica puerto**: sólo la alcanza Caddy por la red interna. Diferencias que importan:

- `/tmp/pdf_utils` y `/tmp` en **tmpfs** → ningún documento toca el disco.
- `read_only: true`, `cap_drop: ALL`, `no-new-privileges`.
- Límites: `mem_limit 2g`, `memswap_limit 2g`, `cpus 2.0`, `pids_limit 256` → un archivo patológico se vuelve lento, no tumba el servidor.
- `shm_size: 512m` y `HOME=/tmp` → requeridos por LibreOffice.
- Healthcheck con `start_period` mayor y logs con rotación (`10m` × `3`).

### 18.4 `docker/Caddyfile`

TLS (`tls internal` por defecto, o Let's Encrypt si el nombre resuelve desde internet), tope de cuerpo de **60 MB** antes de que la app vea el archivo, compresión `zstd gzip`, cabeceras de seguridad (`nosniff`, `DENY`, `no-referrer`, `Permissions-Policy`) y log JSON con rotación. `response_header_timeout 180s`, sin reintentos silenciosos.

El tope de 60 MB del borde y el de 50 MB de `settings.max_file_size` son complementarios: el borde corta antes de que un parser abra nada.

---

## 19. Tests

```
tests/
├── conftest.py                 # fixtures compartidas
├── test_*.py                   # 19 archivos, por operación
├── api/                        # 1 archivo, contrato HTTP
├── integration/                # 2 archivos
├── unit/                       # 1 archivo (FileManager)
├── e2e/                        # 1 archivo, marcado e2e
└── fixtures/sample.pdf
```

**`pytest.ini`**: `testpaths = tests`, `asyncio_mode = auto`, `addopts = -m "not e2e" --strict-markers --tb=short`, marcador `e2e` registrado.

```bash
pytest              # unit + api + integración (e2e excluido)
pytest -m e2e       # sólo end-to-end, requiere entorno completo
```

**Convenciones de `conftest.py`, y son importantes:**

- `ENABLE_RATE_LIMITING=false` se setea **antes** de importar `app.main`; si no, el middleware contamina las pruebas.
- El fixture `client` reemplaza `get_file_manager` con un `FileManager(temp_dir=tmp_path)` y limpia los `dependency_overrides` al terminar: cada test escribe en su propio directorio.
- Todos los insumos se generan en runtime (`make_pdf`, `make_docx`, `make_xlsx`, `make_pptx`, `make_encrypted_pdf`, `make_png`, `make_table_pdf`, `make_aligned_columns_pdf`), con helpers `pdf_part`, `image_part`, `office_part`, `open_pdf`. `sample_pdf_bytes`, `sample_pdf_multipage`, `sample_docx`, `sample_pptx` y `sample_xlsx` son envoltorios de esos mismos generadores, para los tests que necesitan bytes sueltos o rutas ya listas.

**`tests/` no es un paquete.** Los módulos de la raíz hacen `from conftest import ...`, así que `tests/__init__.py` los rompe a todos: si alguna herramienta lo genera, sácalo.

**Prerrequisitos de entorno**: los tests que necesitan un binario externo se autoexcluyen cuando no está instalado (`skipif` sobre `ocrmypdf` y `soffice`). Corridos en la imagen Docker, donde el `Dockerfile` instala ambos, se ejecutan de verdad. Un `skip` en un host sin las herramientas no es una prueba verde.

Regla para una operación nueva: un test de contrato en `tests/api/`, un test de dominio cuando hay lógica no trivial (geometría, detección de tablas, splits) y, si toca un binario externo, un caso que verifique el artefacto real (páginas, texto, entradas del ZIP), no sólo el status code.

---

## 20. Scripts y documentación

| Recurso | Contenido |
| --- | --- |
| `scripts/smoke_stack.py` | Smoke test contra un servicio **levantado**: recorre las rutas y valida el contenido de los artefactos (páginas, texto, entradas de ZIP), no sólo el código de estado. `BASE=http://host python scripts/smoke_stack.py` |
| `docs/API-OPERACIONES.md` | Referencia de la API de operaciones PDF |
| `docs/API_CONVERSIONS.md` | Referencia de la API de conversiones |
| `docs/DEPLOY.md` | Runbook de despliegue (Caddy + compose prod + verificación con curl) |
| `docs/PORT-FROM-STIRLING.md` | Notas sobre los métodos portados desde Stirling-PDF |
| `LICENSE`, `NOTICE` | Licencia AGPL-3.0 y atribución de terceros |
| `README.md` | Onboarding: features, stack, instalación, uso, configuración, testing |

Este documento cubre el **cómo está construido**; `README.md` cubre el **cómo se usa** y `docs/` cubre el **cómo se opera**. No dupliques contenido entre ellos.

---

## 21. Deuda técnica conocida

Observado en la lectura del árbol, no verificado en ejecución. Está acá para que nadie lo redescubra ni lo confunda con un diseño intencional.

| # | Hallazgo | Impacto |
| --- | --- | --- |
| 2 | Sin `add_exception_handler` global; el mapeo es por ruta | Rutas Office → PDF devuelven **500** ante errores del cliente (§14) |
| 3 | `performance.py` define `cached_operation` dos veces (línea ~95 y ~448); la segunda definición gana al importar | La primera queda muerta. Confunde al leer y al importar |
| 4 | `with_timeout` sólo mide al salir del bloque | No corta un trabajo colgado; sólo el `timeout` de `subprocess` lo hace |
| 5 | `validate_image_upload` y `validate_html_upload` no llaman a `validate_file_size` | El límite queda sólo en `save_upload_file` |
| 6 | Las rutas de operación (`/performance/*`, `/rate-limit/*`) no tienen autenticación | Expuestas en la LAN; `/rate-limit/clear` permite resetear el limitador |
| 7 | `RateLimitMiddleware` excluye `/license-status`, ruta que no existe | Resto de la versión con SDKs comerciales |
| 8 | Con storage en memoria y más de un worker, el límite se multiplica | Hoy mitigado por el `CMD` de un solo proceso |
| 9 | `routes/compress.py` importa `cleanup_temp_files`, `ErrorResponse` y `cached_operation` sin usarlos; descarta el `CompressionResult` | Limpieza menor; el `method` real de compresión no se expone |
| 10 | `DeletePagesRequest` tiene tres modos mutuamente dependientes sin validador de modelo | La exclusividad se valida (o no) en la ruta |
| 11 | El docstring de `RateLimiter` dice "sliding window"; la implementación es ventana fija con burst de 1 s | Documentación interna incorrecta |
| 12 | El docstring de `routes/word_to_pdf.py` describe un fallback numerado que ya no existe | Contradice §12 |
