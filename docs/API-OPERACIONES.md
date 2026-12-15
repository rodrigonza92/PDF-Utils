# API de operaciones con PDF

Todo lo que el servicio hace **salvo convertir**: unir, separar, girar, borrar páginas,
adjuntar, comprimir, quitar y poner contraseña, extraer imágenes, armar un PDF desde
imágenes y reconocer texto.

Las conversiones están en [API_CONVERSIONS.md](API_CONVERSIONS.md).

---

## Reglas comunes a todas las rutas

| Regla | Detalle |
|---|---|
| Base de la URL | `https://pdf.example.local` |
| Cuerpo | `multipart/form-data` en todas |
| Campo del archivo | `file` en casi todas; `files` (repetido) en las que reciben varios |
| Tope de entrada | 60 MB en el borde (Caddy/nginx), `max_file_size` en la app |
| Página de error | `{"detail": "..."}` |
| Temporales | el servidor borra su espacio de trabajo; un error no deja restos |
| **Número de página** | **base 0**: la primera página es `0`. La UI lo dice en sus formularios |

Códigos, en corto:

```
400  la petición está mal armada (falta un parámetro, contraseña corta, modo inválido)
413  el archivo supera el tope
415  no es un PDF (o no es una imagen, en /images/)
422  es un PDF válido pero no se puede hacer lo pedido (escaneado sin texto, ya protegido)
500  el servidor falló (dependencia caída, disco lleno, timeout)
```

---

## Unir

### `POST /merge/`
Une los PDF en el orden en que llegan.

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `files` | archivo (repetible) | sí | dos o más PDF |

Respuesta: `merged.pdf`. Cabeceras `X-File-Count`, `X-File-Size`, `X-Processing-Time`.

```bash
curl -k -F "files=@parte1.pdf" -F "files=@parte2.pdf" \
  https://pdf.example.local/merge/ -o unido.pdf
```

Errores: `400` con menos de dos archivos ("At least 2 PDF files are required to merge").

### `POST /merge-pikepdf/`
Lo mismo, con otra biblioteca. Existe como alternativa cuando un PDF problemático falla en
la principal. Mismos campos; agrega `X-Merge-Method: pikepdf`.

---

## Separar

### `POST /split-pages/`
Parte cada página en una grilla de `rows` × `columns` y devuelve **un solo PDF** con todas
las piezas, una por página.

| Campo | Tipo | Default | Descripción |
|---|---|---|---|
| `file` | archivo | — | PDF |
| `rows` | entero | 2 | filas, 1 a 10 |
| `columns` | entero | 2 | columnas, 1 a 10 |

```bash
curl -k -F "file=@pliego.pdf" -F "rows=2" -F "columns=2" \
  https://pdf.example.local/split-pages/ -o piezas.pdf
```

Ejemplo real: 4 páginas con `2x2` → un PDF de **16 páginas** de la mitad de tamaño cada una.

### `POST /split-single-pages/`
Devuelve **un ZIP** con un PDF por página.

```bash
curl -k -F "file=@informe.pdf" \
  https://pdf.example.local/split-single-pages/ -o paginas.zip
```

> **Ojo con la diferencia**: una separa en piezas dentro de un PDF, la otra devuelve varios
> archivos. Es el contrato actual y no es simétrico.

---

## Girar

### `POST /rotate/`

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `file` | archivo | sí | PDF |
| `rotation` | entero | sí | 0, 90, 180 o 270 |
| `page_number` | entero | no (`-1`) | página a girar, base 0; `-1` = todas |

```bash
curl -k -F "file=@escaneo.pdf" -F "rotation=90" -F "page_number=0" \
  https://pdf.example.local/rotate/ -o girado.pdf
```

Errores: `400` si la página no existe, con el rango en el mensaje
(`PDF has 12 pages (0-11)`).

---

## Borrar páginas

### `POST /delete-pages/`

| Campo | Tipo | Descripción |
|---|---|---|
| `file` | archivo | PDF |
| `mode` | texto | `single`, `range` o `multiple` |
| `page_number` | entero | para `single` (base 0) |
| `from_page` / `to_page` | entero | para `range`, inclusivos (base 0) |
| `pages` | texto | para `multiple`: `"1,3,5"` (base 0) |

```bash
curl -k -F "file=@contrato.pdf" -F "mode=single" -F "page_number=2" \
  https://pdf.example.local/delete-pages/ -o sin-pagina.pdf
```

Comportamiento dispar entre modos, a tener en cuenta:
- `single` y `range` **fallan** con `400` si la página no existe.
- `multiple` **ignora en silencio** las páginas fuera de rango.

---

## Adjuntar un archivo dentro del PDF

### `POST /attach/`
Inserta el archivo como adjunto (anotación `FileAttachment`), no como imagen.

| Campo | Tipo | Default | Descripción |
|---|---|---|---|
| `main_file` | archivo | — | PDF que recibe |
| `attachment_file` | archivo | — | archivo a adjuntar (cualquier tipo) |
| `page_number` | entero | 0 | página donde va el ícono (base 0) |
| `x_position` / `y_position` | entero | 100 / 100 | posición del ícono, en puntos |

Respuesta: el PDF con el adjunto. Cabecera `X-Attachment-Name`.

```bash
curl -k -F "main_file=@contrato.pdf" -F "attachment_file=@anexo.xlsx" \
  https://pdf.example.local/attach/ -o con-anexo.pdf
```

---

## Comprimir

### `POST /compress/`

| Campo | Tipo | Default | Descripción |
|---|---|---|---|
| `file` | archivo | — | PDF |
| `quality` | texto | `ebook` | `screen` (más chico), `ebook`, `printer`, `prepress` (mejor calidad) |

Garantía: **nunca devuelve un archivo más grande que el original**. Si comprimir no gana
nada, devuelve el original intacto.

```bash
curl -k -F "file=@escaneo.pdf" -F "quality=screen" \
  https://pdf.example.local/compress/ -o chico.pdf
```

---

## Contraseñas

### `POST /unlock/`
Quita la protección.

| Campo | Tipo | Descripción |
|---|---|---|
| `file` | archivo | PDF protegido |
| `password` | texto | la clave; si no se envía y el PDF la pide, `400` |

```bash
curl -k -F "file=@protegido.pdf" -F "password=CLAVE" \
  https://pdf.example.local/unlock/ -o libre.pdf
```

### `POST /protect/`
Pone una contraseña para abrir.

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `file` | archivo | sí | PDF sin proteger |
| `password` | texto | sí | mínimo 4 caracteres; es la que se pide al abrir |
| `owner_password` | texto | no | clave de permisos; si se omite, es la misma |

Cifrado **AES-256**. Cabecera `X-Encryption: AES-256`.

```bash
curl -k -F "file=@contrato.pdf" -F "password=CLAVE-SEGURA" \
  https://pdf.example.local/protect/ -o protegido.pdf
```

Qué **no** hace: no impide que quien tenga la clave copie el texto, ni que lo destrabe con
otra herramienta. La contraseña de propietario es una convención del formato, no una
barrera técnica.

Errores: `400` si la clave tiene menos de 4 caracteres; `422` si el PDF **ya** está
protegido (hay que pasar primero por `/unlock/`).

---

## Imágenes

### `POST /images/`
Arma un PDF con una imagen por página.

| Campo | Tipo | Descripción |
|---|---|---|
| `files` | archivo (repetible) | imágenes PNG o JPG |

```bash
curl -k -F "files=@foto1.jpg" -F "files=@foto2.jpg" \
  https://pdf.example.local/images/ -o album.pdf
```

Cabecera `X-Image-Count`. EMF y otros formatos vectoriales no están soportados: convertir a
PNG o JPG primero.

### `POST /extract-images/`
Devuelve un **ZIP** con las imágenes que contiene el PDF.

```bash
curl -k -F "file=@catalogo.pdf" \
  https://pdf.example.local/extract-images/ -o imagenes.zip
```

Errores: `400` "No images found in PDF" si no hay ninguna.

---

## Reconocer texto en un escaneo

### `POST /ocr/`

| Campo | Tipo | Default | Descripción |
|---|---|---|---|
| `file` | archivo | — | PDF escaneado |
| `language` | texto | `spa+eng` | idiomas de Tesseract, códigos de tres letras unidos con `+` |

Agrega una capa de texto invisible bajo la imagen; el PDF se sigue viendo igual. La salida
es **PDF/A** cuando el archivo lo permite.

```bash
curl -k -F "file=@escaneado.pdf" -F "language=spa" \
  https://pdf.example.local/ocr/ -o con-texto.pdf
```

Errores: `400` idioma mal formado; `422` si ya tiene texto en todas las páginas, si está
protegido, si supera las 100 páginas o si no se reconoció texto. Detalle completo en
[API_CONVERSIONS.md](API_CONVERSIONS.md#reconocer-texto-ocr).

---

## Resumen de rutas

```
POST /merge/               unir, orden de llegada
POST /merge-pikepdf/       unir, implementación alternativa
POST /split-pages/         grilla de piezas dentro de un PDF
POST /split-single-pages/  un PDF por página, en un ZIP
POST /rotate/              girar una página o todas
POST /delete-pages/        borrar por número, rango o lista
POST /attach/              adjuntar un archivo dentro del PDF
POST /compress/            achicar sin crecer nunca
POST /unlock/              quitar contraseña
POST /protect/             poner contraseña (AES-256)
POST /images/              imágenes a PDF
POST /extract-images/      imágenes del PDF, en un ZIP
POST /ocr/                 capa de texto sobre un escaneo
```

## Verificación desde la línea de comandos

`scripts/smoke_stack.py` manda un archivo real a cada ruta y valida el artefacto que vuelve
—páginas, texto, anotación, hojas, entradas del ZIP—, no sólo el código de estado:

```bash
BASE=https://pdf.example.local python scripts/smoke_stack.py --insecure
```

Es la misma prueba que conviene correr después de cada despliegue.
