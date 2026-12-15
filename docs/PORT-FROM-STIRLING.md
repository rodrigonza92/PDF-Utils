# Portar los métodos de conversión de Stirling-PDF

Base: `Stirling-Tools/Stirling-PDF` @ `main`, licencia MIT fuera de `app/proprietary/`, `app/saas/` y
`engine/`. Este documento mapea **cómo** hace cada conversión y qué es trasladable a este proyecto
(FastAPI/Python). No se copió código; se relevó el mecanismo.

## 1. La arquitectura real: binarios + librerías Java

Stirling no implementa las conversiones: las delega. Hay exactamente dos caminos.

**a) Binarios externos**, enumerados en `ProcessExecutor.Processes` (verificado, 416 líneas):

```
PYTHON_OPENCV   TESSERACT   QPDF   GHOSTSCRIPT   OCR_MY_PDF   FFMPEG   INSTALL_APP
```

No hay LibreOffice en esa lista. La documentación pública dice que la imagen `latest` lo incluye,
pero el código actual convierte Office→PDF **en proceso, con Apache POI**
(`stirling.software.officeconvert.topdf.OfficeToPdf`).

**b) Librerías Java**: PDFBox para leer y manipular, Apache POI para Office, y `PdfOptimizer` propio
para recomprimir imágenes.

## 2. Qué es trasladable, conversión por conversión

| Conversión | Cómo lo hace Stirling | En Python | Veredicto |
|---|---|---|---|
| Comprimir | `PdfOptimizer` (Java) + `qpdf` con flags + `gs` de respaldo | `qpdf`/`gs` por `subprocess`, mismos flags | **Directo** |
| Desencriptar | `qpdf --password=… --decrypt` | idéntico | **Directo** |
| Reparar | Ghostscript | idéntico | **Directo** |
| OCR | `ocrmypdf` + `tesseract` | `ocrmypdf` **es un paquete Python** | **Directo** |
| Imágenes → PDF | `python-opencv` + PDFBox | Pillow/opencv + pymupdf | **Directo** |
| Video → PDF | `ffmpeg` | idéntico | Directo |
| PDF → texto | `PDFTextStripper` (PDFBox) | PyMuPDF (`page.get_text()`) | Equivalente |
| PDF → Word | PDFBox + escritor propio: **texto, sin reconstruir layout** | `python-docx` desde el texto de PyMuPDF | Reimplementable, misma fidelidad |
| Word/Excel/PPT → PDF | **Apache POI en proceso** | `soffice --headless --convert-to pdf` | **No hay equivalente Python** |
| HTML → PDF | WeasyPrint / su propio pipeline | `weasyprint` (Python) | Directo |

## 3. Los flags concretos de compresión (verificado en `CompressController.java`)

Dos etapas: primero su optimizador, después `qpdf` como acabado.

```
qpdf --normalize-content=y            # si se pidió normalizar
qpdf --linearize                      # + --object-streams=generate si hay object streams
qpdf --decode-level=generalized
qpdf --compression-level=<N>          # mapeado desde el nivel de optimización pedido
```

Y una regla de negocio que vale copiar: **iteran niveles de optimización** hasta alcanzar el tamaño
objetivo, y cortan cuando llegan al máximo. Además, el resultado sólo reemplaza al original si
quedó más chico (o si se pidió escala de grises). Comprimir nunca debe agrandar un archivo.

Detalle de robustez: tratan `exit code 3` de qpdf como **éxito con advertencias**, no como falla
(`qpdfWarnings` en `ProcessExecutor`). Un `rc != 0` genérico aborta.

## 4. Las dos que no se pueden portar tal cual

**Office → PDF.** En Java es POI, en proceso, sin binario externo. En Python la única vía real es
LibreOffice headless, que da fidelidad distinta (mejor en algunos documentos, peor en otros) y consume
mucha RAM. Si esta conversión es crítica, la decisión es: aceptar soffice, o sacarla del servicio y
delegarla a un Stirling aparte.

**PDF → Word.** Conviene saber que **Stirling tampoco reconstruye layout**: extrae texto y arma el
documento. Si este proyecto ya usa `pdf2docx`, no está peor en fidelidad — está peor en robustez
(`pdf2docx` falla con PDFs reales). El camino es texto de PyMuPDF + `python-docx`, que es lo que
Stirling hace con PDFBox.

## 5. Orden propuesto

1. **Comprimir** — es donde más se nota el peso, y es 100 % trasladable (qpdf + gs).
2. **Desencriptar** — trivial y hoy probablemente roto si usa una librería pura.
3. **OCR** — `ocrmypdf` ya es Python; su valor está en los parámetros y en el manejo de idiomas.

Esas tres no dependen de Java y se pueden verificar con el mismo PDF de entrada: tamaño, cantidad de
páginas, validez del archivo de salida.

## 6. Qué NO está verificado

- La ruta del controlador de desencriptar: probé
  `app/core/.../controller/api/misc/UnlockPDFController.java` y devolvió **HTTP 404**. El flag
  `--decrypt` de qpdf es el mecanismo esperado, no leído en el código.
- Que `latest` instale LibreOffice o no: el `Processes` enum no lo lista y `OfficeToPdfService` usa
  POI, pero el Dockerfile de la variante con Office no se revisó entero.
- Ninguna conversión se ejecutó: esto es lectura de código, no una medición.
