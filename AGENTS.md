# Contexto para agentes

Notas para asistentes que trabajen en este repositorio. Leer antes de tocar
código.

## Cómo está organizado

- `app/main.py`: FastAPI, middlewares, montaje de estáticos y alta de routers.
- `app/api/routes/`: un módulo por operación; el prefijo del router es la ruta
  pública (`/compress`, `/word-to-pdf`, …).
- `app/core/`: la lógica de conversión y manipulación (PyMuPDF, pypdf, pikepdf,
  Ghostscript, LibreOffice, OCRmyPDF).
- `app/templates/` y `app/static/`: la interfaz; el menú de tarjetas vive en
  `app/templates/index.html`.
- `tests/`: pytest. `docker/`: Dockerfile, compose de desarrollo y de
  producción, y `Caddyfile`.
- Decisiones y mapa de capas: [ARCHITECTURE.md](ARCHITECTURE.md).

## Reglas

- **Toda función nueva necesita su tarjeta en el menú** (`app/templates/index.html`):
  `tests/test_menu.py` falla si un router no tiene tarjeta o si una tarjeta
  apunta a una ruta inexistente.
- Sin autenticación es una decisión tomada, no un pendiente: el servicio está
  pensado para una red interna detrás de un proxy con TLS.
- Licencia AGPL-3.0 (`LICENSE`) con atribución de terceros en `NOTICE`. No portar
  código de las partes propietarias de Stirling-PDF (`app/proprietary/`,
  `app/saas/`, `engine/`): se portan técnicas, no código.
- Validar la entrada con los modelos de `app/api/schemas.py` y resolver los
  temporales dentro de `TEMP_DIR`; nada de escribir fuera de ahí.
- No commitear `.env`, `.venv/`, `.atl/`, `*.mmdb` ni fixtures pesados.
- Los tests deben poder fallar: romper el invariante, ver el rojo, restaurar.

## Tests

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

Los tests de conversión Office → PDF necesitan LibreOffice (`soffice`) en el
sistema; si no está, se omiten. La imagen Docker ya lo trae.

## Convenciones de commit

Conventional commits en español, minúscula: `feat:`, `fix:`, `docs:`, `chore:`.
Un cambio entendido = un commit.
