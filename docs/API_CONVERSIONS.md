# Documentación de API de Conversiones

Este documento proporciona documentación detallada de cada funcionalidad de conversión de PDF Utils.

## 📋 Tabla de Contenidos

- [PDF a Word](#pdf-a-word)
- [PDF a Excel](#pdf-a-excel)
- [PDF a PowerPoint](#pdf-a-powerpoint)
- [PDF a HTML](#pdf-a-html)
- [PDF a Text](#pdf-a-text)
- [HTML a PDF](#html-a-pdf)
- [Markdown a PDF](#markdown-a-pdf)
- [Word a PDF](#word-a-pdf)
- [PowerPoint a PDF](#powerpoint-a-pdf)
- [Excel a PDF](#excel-a-pdf)
- [Reconocer texto (OCR)](#reconocer-texto-ocr)

---

## PDF a Word

### Descripción
Convierte documentos PDF a formato Word (DOC/DOCX) con opciones de reconocimiento.

### Endpoint
`POST /pdf-to-word/`

`POST /pdf-to-docx/` es un alias del mismo conversor: se mantiene para no romper clientes
que ya lo llaman, y la página `/pdf-to-docx` redirige a `/pdf-to-word`.

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo PDF a convertir | Requerido |
| format | string | Formato de salida: "doc" o "docx" | "docx" |
| mode | string | Modo de reconocimiento: "flow" o "textboxes" | "flow" |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/pdf-to-word/ \
  -F "file=@documento.pdf" \
  -F "format=docx" \
  -F "mode=flow" \
  -O documento.docx
```

#### Python
```python
import requests

url = "http://localhost:8000/pdf-to-word/"
files = {"file": open("documento.pdf", "rb")}

response = requests.post(url, files=files, data={
    "format": "docx",
    "mode": "flow"
})

with open("documento.docx", "wb") as f:
    f.write(response.content)
```

### Modos de Reconocimiento

| Modo | Descripción | Ventajas | Desventajas |
|-------|-------------|-----------|-------------|
| **flow** | Mejor preservación de layout y formato | Más lento | Recomendado para documentos complejos |
| **textboxes** | Más rápido | Menos precisa en layout | Recomendado para documentos simples |

### Formatos de Salida

| Formato | Extensión | Descripción |
|---------|-----------|-------------|
| DOC | .doc | Formato Word 97-2003 |
| DOCX | .docx | Formato Word 2007+ | Recomendado |

### Respuesta

- **Éxito**: Archivo DOCX descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Preserva formato, tablas e imágenes cuando es posible
- El modo "flow" es más preciso pero más lento

---

## PDF a Excel

### Descripción
Convierte documentos PDF a formato Excel (XLS/XLSX) con control de columnas y hojas.

### Endpoint
`POST /pdf-to-excel/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo PDF a convertir | Requerido |
| format | string | Formato de salida: "xls" o "xlsx" | "xlsx" |
| insert_blank_column | boolean | Insertar columna en blanco al inicio | False |
| minimize_worksheets | boolean | Minimizar número de hojas de trabajo | False |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/pdf-to-excel/ \
  -F "file=@documento.pdf" \
  -F "format=xlsx" \
  -F "insert_blank_column=true" \
  -F "minimize_worksheets=true" \
  -O documento.xlsx
```

#### Python
```python
import requests

url = "http://localhost:8000/pdf-to-excel/"
files = {"file": open("documento.pdf", "rb")}

response = requests.post(url, files=files, data={
    "format": "xlsx",
    "insert_blank_column": True,
    "minimize_worksheets": True
})

with open("documento.xlsx", "wb") as f:
    f.write(response.content)
```

### Formatos de Salida

| Formato | Extensión | Descripción |
|---------|-----------|-------------|
| XLS | .xls | Formato Excel 97-2003 |
| XLSX | .xlsx | Formato Excel 2007+ | Recomendado |

### Respuesta

- **Éxito**: Archivo XLSX descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Detecta automáticamente tablas en el PDF
- Controla columnas y hojas de trabajo
- Preserva fórmulas cuando es posible

---

## PDF a PowerPoint

### Descripción
Convierte documentos PDF a formato PowerPoint (PPT/PPTX) con opción de slides como imágenes.

### Endpoint
`POST /pdf-to-powerpoint/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo PDF a convertir | Requerido |
| format | string | Formato de salida: "ppt" o "pptx" | "pptx" |
| slides_as_images | boolean | Convertir slides como imágenes | False |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/pdf-to-powerpoint/ \
  -F "file=@documento.pdf" \
  -F "format=pptx" \
  -F "slides_as_images=true" \
  -O documento.pptx
```

#### Python
```python
import requests

url = "http://localhost:8000/pdf-to-powerpoint/"
files = {"file": open("documento.pdf", "rb")}

response = requests.post(url, files=files, data={
    "format": "pptx",
    "slides_as_images": True
})

with open("documento.pptx", "wb") as f:
    f.write(response.content)
```

### Formatos de Salida

| Formato | Extensión | Descripción |
|---------|-----------|-------------|
| PPT | .ppt | Formato PowerPoint 97-2003 |
| PPTX | .pptx | Formato PowerPoint 2007+ | Recomendado |

### Respuesta

- **Éxito**: Archivo PPTX descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Convierte cada página del PDF a un slide de PowerPoint
- La opción `slides_as_images` convierte slides a imágenes para mejor compatibilidad

---

## PDF a HTML

### Descripción
Convierte documentos PDF a formato HTML con opciones de embedding y media queries.

### Endpoint
`POST /pdf-to-html/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo PDF a convertir | Requerido |
| media_type | string | Tipo de media: "print" o "screen" | "print" |
| enable_media_queries | boolean | Habilitar media queries | True |
| font_embedding | string | Embedding de fuentes: "embed" o "none" | "embed" |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/pdf-to-html/ \
  -F "file=@documento.pdf" \
  -F "media_type=screen" \
  -F "enable_media_queries=true" \
  -F "font_embedding=embed" \
  -O documento.html
```

#### Python
```python
import requests

url = "http://localhost:8000/pdf-to-html/"
files = {"file": open("documento.pdf", "rb")}

response = requests.post(url, files=files, data={
    "media_type": "screen",
    "enable_media_queries": True,
    "font_embedding": "embed"
})

with open("documento.html", "wb") as f:
    f.write(response.content)
```

### Tipos de Media

| Tipo | Descripción | Uso recomendado |
|------|-------------|-------------------|
| **print** | Optimizado para impresión | Documentos para imprimir |
| **screen** | Optimizado para visualización en pantalla | Documentos web |

### Embedding de Fuentes

| Tipo | Descripción |
|------|-------------|
| **embed** | Fuentes embedidas en HTML | Mejor portabilidad |
| **none** | Fuentes no embedidas | HTML más pequeño |

### Respuesta

- **Éxito**: Archivo HTML descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Convierte PDF a HTML con CSS para estilos
- Soporta media queries para diseño responsivo
- Preserva enlaces internos del PDF

---

## PDF a Text

### Descripción
Extrae texto de documentos PDF y lo guarda en formato TXT.

### Endpoint
`POST /pdf-to-text/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo PDF a convertir | Requerido |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/pdf-to-text/ \
  -F "file=@documento.pdf" \
  -O documento.txt
```

#### Python
```python
import requests

url = "http://localhost:8000/pdf-to-text/"
files = {"file": open("documento.pdf", "rb")}

response = requests.post(url, files=files)

with open("documento.txt", "wb") as f:
    f.write(response.content)
```

### Respuesta

- **Éxito**: Archivo TXT descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Extrae texto preservando el orden de párrafos
- Maneja diferentes codificaciones de texto

---

## HTML a PDF

### Descripción
Convierte documentos HTML a formato PDF con soporte de media queries.

### Endpoint
`POST /html-to-pdf/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo HTML a convertir | Requerido |
| media_type | string | Tipo de media: "print" o "screen" | "print" |
| enable_media_queries | boolean | Habilitar media queries | True |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/html-to-pdf/ \
  -F "file=@documento.html" \
  -F "media_type=screen" \
  -F "enable_media_queries=true" \
  -O documento.pdf
```

#### Python
```python
import requests

url = "http://localhost:8000/html-to-pdf/"
files = {"file": open("documento.html", "rb")}

response = requests.post(url, files=files, data={
    "media_type": "screen",
    "enable_media_queries": True
})

with open("documento.pdf", "wb") as f:
    f.write(response.content)
```

### Respuesta

- **Éxito**: Archivo PDF descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Convierte HTML a PDF con CSS para estilos
- Soporta media queries para diseño responsivo
- Preserva enlaces y recursos del HTML

---

## Markdown a PDF

### Descripción
Convierte documentos Markdown a formato PDF.

### Endpoint
`POST /markdown-to-pdf/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo Markdown a convertir | Requerido |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/markdown-to-pdf/ \
  -F "file=@documento.md" \
  -O documento.pdf
```

#### Python
```python
import requests

url = "http://localhost:8000/markdown-to-pdf/"
files = {"file": open("documento.md", "rb")}

response = requests.post(url, files=files)

with open("documento.pdf", "wb") as f:
    f.write(response.content)
```

### Respuesta

- **Éxito**: Archivo PDF descargado automáticamente
- **Error**: JSON con mensaje de error

### Limitaciones

- Máximo 1000 páginas (configurable)
- Timeout: 120 segundos (configurable)
- No requiere Aspose ni Spire: usa el stack abierto del contenedor

### Notas Técnicas

- Implementación abierta (PyMuPDF, python-docx, openpyxl, python-pptx o LibreOffice según el caso)
- Convierte Markdown a PDF con formato básico
- Preserva encabezados, listas y código

---

## Word a PDF

### Descripción
Convierte documentos Word (DOC/DOCX) y OpenDocument (ODT) a formato PDF.

### Endpoint
`POST /word-to-pdf/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo Word a convertir | Requerido |

### Formatos de Entrada Soportados

| Formato | Extensión | Descripción |
|---------|-----------|-------------|
| DOC | .doc | Word 97-2003 |
| DOCX | .docx | Word 2007+ |
| ODT | .odt | OpenDocument Text (LibreOffice Writer) |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/word-to-pdf/ \
  -F "file=@documento.docx" \
  -O documento.pdf
```

#### Python
```python
import requests

url = "http://localhost:8000/word-to-pdf/"
files = {"file": open("documento.docx", "rb")}

response = requests.post(url, files=files)

with open("documento.pdf", "wb") as f:
    f.write(response.content)
```

### Respuesta

- **Éxito**: Archivo PDF descargado automáticamente
- **Error**: JSON con mensaje de error

### Motor de Conversión

- **LibreOffice** (headless) — Motor único

### Limitaciones

- Tamaño máximo: 50MB (configurable)
- LibreOffice: sin límite de páginas

### Notas Técnicas

- Utiliza LibreOffice headless como motor de conversión
- Detecta automáticamente soffice en PATH y rutas comunes
- Validación de integridad del documento con python-docx
- Limpieza automática de archivos temporales

---

## PowerPoint a PDF

### Descripción
Convierte presentaciones PowerPoint (PPT/PPTX) y OpenDocument (ODP) a formato PDF.

### Endpoint
`POST /powerpoint-to-pdf/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo PowerPoint a convertir | Requerido |

### Formatos de Entrada Soportados

| Formato | Extensión | Descripción |
|---------|-----------|-------------|
| PPT | .ppt | PowerPoint 97-2003 |
| PPTX | .pptx | PowerPoint 2007+ |
| ODP | .odp | OpenDocument Presentation (LibreOffice Impress) |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/powerpoint-to-pdf/ \
  -F "file=@presentacion.pptx" \
  -O presentacion.pdf
```

#### Python
```python
import requests

url = "http://localhost:8000/powerpoint-to-pdf/"
files = {"file": open("presentacion.pptx", "rb")}

response = requests.post(url, files=files)

with open("presentacion.pdf", "wb") as f:
    f.write(response.content)
```

### Respuesta

- **Éxito**: Archivo PDF descargado automáticamente
- **Error**: JSON con mensaje de error

### Motor de Conversión

- **LibreOffice** (headless) — Motor único

### Limitaciones

- Tamaño máximo: 50MB (configurable)
- LibreOffice: sin límite de páginas

### Notas Técnicas

- Utiliza LibreOffice headless como motor de conversión
- Detecta automáticamente soffice en PATH y rutas comunes
- Validación de estructura PPT/PPTX (ZIP + ppt/presentation.xml) y ODP (ZIP + mimetype + content.xml)
- Limpieza automática de archivos temporales

---

## Excel a PDF

### Descripción
Convierte hojas de cálculo Excel (XLS/XLSX) y OpenDocument (ODS) a formato PDF.

### Endpoint
`POST /excel-to-pdf/`

### Parámetros

| Parámetro | Tipo | Descripción | Valor por defecto |
|-----------|------|-------------|------------------|
| file | File | Archivo Excel a convertir | Requerido |

### Formatos de Entrada Soportados

| Formato | Extensión | Descripción |
|---------|-----------|-------------|
| XLS | .xls | Excel 97-2003 |
| XLSX | .xlsx | Excel 2007+ |
| ODS | .ods | OpenDocument Spreadsheet (LibreOffice Calc) |

### Ejemplo de Uso

#### cURL
```bash
curl -X POST http://localhost:8000/excel-to-pdf/ \
  -F "file=@hoja.xlsx" \
  -O hoja.pdf
```

#### Python
```python
import requests

url = "http://localhost:8000/excel-to-pdf/"
files = {"file": open("hoja.xlsx", "rb")}

response = requests.post(url, files=files)

with open("hoja.pdf", "wb") as f:
    f.write(response.content)
```

### Respuesta

- **Éxito**: Archivo PDF descargado automáticamente
- **Error**: JSON con mensaje de error

### Motor de Conversión

- **LibreOffice** (headless) — Motor único

### Limitaciones

- Tamaño máximo: 50MB (configurable)
- LibreOffice: sin límite de páginas

### Notas Técnicas

- Utiliza LibreOffice headless como motor de conversión
- Detecta automáticamente soffice en PATH y rutas comunes
- Validación de estructura XLS/XLSX (ZIP + xl/workbook.xml) y ODS (ZIP + mimetype + content.xml)
- Limpieza automática de archivos temporales

---

## Limitaciones Generales

Todas las conversiones tienen las siguientes limitaciones comunes:

- **Tamaño máximo de archivo**: 50MB (configurable)
- **Número máximo de páginas**: 1000 (configurable) — aplica solo a conversiones que usan Aspose.PDF
- **Timeout**: 120 segundos (configurable)
- **Conversiones Office → PDF**: Usan LibreOffice como motor único (sin límite de páginas)
- **Conversiones con Aspose.PDF** (html, epub, latex, markdown, postscript, xml → PDF): Requieren Aspose.PDF; modo free puede incluir marca de agua
- **Conversiones con Spire.PDF** (xps, svg, html, excel → PDF): Requieren Spire.PDF; modo free puede incluir limitaciones

## Errores Comunes

| Código HTTP | Descripción |
|-----------|-------------|
| 400 | Bad Request - Parámetros inválidos |
| 404 | Not Found - Archivo no encontrado |
| 413 | Payload Too Large - Archivo excede tamaño máximo |
| 422 | Unprocessable Entity - El archivo no se puede convertir: formato no soportado, texto o Markdown vacío, Markdown que no es UTF-8, PDF cifrado, PDF sin páginas o sin capa de texto |
| 500 | Internal Server Error - Error del servidor: motor ausente, timeout, fallo de escritura o excepción inesperada |
| 504 | Gateway Timeout - Operación excedió tiempo límite |

## Soporte

Para más información o soporte técnico:

- **Documentación del proyecto**: [`README.md`](README.md)
- **Documentación web**: [`README_WEB.md`](README_WEB.md)
- **Arquitectura**: [`ARCHITECTURE.md`](ARCHITECTURE.md)
- **API Swagger**: http://localhost:8000/docs
- **API ReDoc**: http://localhost:8000/redoc

---

## Reconocer texto (OCR)

### Descripción
Agrega una capa de texto invisible debajo de las imágenes de un PDF escaneado. El archivo
se sigue viendo igual, pero el texto pasa a ser seleccionable, buscable y convertible a
Word, Excel o texto.

Lo hace OCRmyPDF sobre Tesseract. La salida es **PDF/A-2b**: el mismo archivo sirve para
archivo a largo plazo.

### Endpoint
`POST /ocr/`

### Parámetros

| Parámetro | Tipo | Default | Descripción |
|---|---|---|---|
| `file` | archivo | — | PDF escaneado |
| `language` | form | `spa+eng` | Idiomas de Tesseract, de tres letras y unidos con `+` |

### Ejemplo de Uso

```bash
curl -X POST https://pdf.local/ocr/ \
  -F "file=@escaneado.pdf" \
  -F "language=spa" \
  -o escaneado_ocr.pdf
```

### Respuesta
PDF con la capa de texto agregada. Cabeceras `X-Language` y `X-Max-Pages`.

### Errores

| Código | Cuándo |
|---|---|
| 400 | `language` mal formado (no son códigos de tres letras unidos con `+`) |
| 422 | El PDF ya tiene texto en todas las páginas, está protegido con contraseña, supera las 100 páginas, o no se reconoció texto legible |
| 500 | Tesseract falló o superó el tiempo máximo: el problema es del servidor |

### Limitaciones
- **100 páginas por pedido.** A dos segundos por página, más ya no es un pedido interactivo.
- **Sólo `spa` y `eng` están instalados.** Otro idioma válido en el formato falla en el
  servidor con 500 hasta que se agregue su paquete de Tesseract a la imagen.
- Un PDF que ya tiene texto no necesita OCR: la ruta lo rechaza en vez de gastar un minuto
  en devolver una copia.

### Notas Técnicas
- `--skip-text`: las páginas que ya tienen texto no se tocan. Un documento mixto (escaneo
  con páginas digitales) conserva las digitales intactas.
- Tiempo medido: 2 a 4 segundos por página a 200 dpi en la Raspberry Pi 5.
- Si después del OCR no hay texto en ninguna página, la ruta devuelve 422: devolver un
  archivo idéntico al de entrada sería reportar un éxito falso.
