# Seguridad

PDF Utils **no tiene autenticación por diseño**. Está pensado para correr en una
red interna o detrás de un proxy con TLS: el perímetro es la red, no la
aplicación. Este documento describe los controles que sí existen y los límites
aceptados.

## Reportar una vulnerabilidad

Abrí un reporte privado de vulnerabilidad (GitHub security advisory) en:
<https://github.com/rodrigonza92/PDF-Utils/security/advisories/new>

No publiques detalles explotables en un issue público antes de que exista una
corrección.

## Controles implementados

| Área | Control |
|---|---|
| Tamaño | `MAX_FILE_SIZE` (50 MiB por default) en la app; Caddy corta requests de más de 60 MB |
| Validación | MIME y extensión por operación; los PDF se abren con pikepdf para comprobar que son válidos; los idiomas de OCR se validan con una expresión regular |
| Rate limiting | Por IP: 100 peticiones por minuto por default, configurable; 5/min adicionales en conversiones pesadas |
| CORS | Orígenes explícitos vía `CORS_ALLOW_ORIGINS` (vacío = mismo origen), sin credenciales y sin comodines |
| Red de producción | La app sólo está en una red interna de Docker sin gateway a Internet; Caddy es el único con red pública |
| HTML a PDF | Las URLs remotas (`http(s)`, `//`, etc.) se neutralizan antes de entregar el HTML a LibreOffice; se conservan rutas relativas locales |
| Temporales | Un workspace por request dentro de `TEMP_DIR`; se borra también si la conversión falla. En producción `tmpfs` (RAM) |
| Contenedor | Usuario no root, `read_only`, `cap_drop: ALL`, `no-new-privileges`, límites de memoria, CPU y procesos, `shm_size: 512m` |
| Borde (Caddy) | TLS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, logs JSON con rotación |
| Sin servicios externos | Todo el procesamiento es local; ninguna librería manda documentos a internet |
| Subprocess | Ghostscript, qpdf, LibreOffice y Tesseract se llaman con listas de argumentos y timeouts |
| Cadena de suministro | Imágenes base y Caddy fijadas por digest; GitHub Actions por SHA; dependencias Python instaladas con `--require-hashes` desde `requirements.lock` y `requirements-dev.lock`; `pip-audit` en CI y Dependabot semanal para pip, Docker y Actions |

## Riesgos aceptados y límites

- **Sin autenticación.** Cualquiera que alcance la URL puede convertir archivos.
  No publicar el puerto de la app ni exposiciones a internet sin un proxy con
  autenticación por delante.
- **Rutas de operación sin auth**: `/performance/*` y `/rate-limit/*`, incluido
  `DELETE /rate-limit/clear`, que resetea el limitador.
- **Rate limiter en memoria**: con más de un worker el límite se multiplica; el
  `CMD` de la imagen corre un solo proceso.
- **Sin cuotas por usuario ni historial**: no se guarda nada, pero tampoco hay
  límites de uso más allá de los topes de tamaño y rate limit.
- **Sin almacenamiento externo**: los resultados se descargan; no quedan en
  ningún lado.
- **OCR limitado** a los idiomas instalados en la imagen y a 100 páginas por
  documento.
- Dependencias bajo AGPL/MPL (PyMuPDF, Ghostscript, OCRmyPDF, pikepdf): ver
  `NOTICE`.

## Buenas prácticas de despliegue

1. Red interna o VPN por delante; si hay que exponer, hacerlo detrás de un proxy
   con autenticación.
2. Usar `docker/docker-compose.prod.yml`: TLS, headers, límites de recursos y
   temporales en RAM (ver `docs/DEPLOY.md`).
3. No montar volúmenes de documentos dentro del contenedor.
4. Mantener la imagen al día (`docker compose ... up -d --build` sobre `main`
   limpio).
