# Despliegue en un servidor con Docker y TLS

Esta guía lleva el servicio desde el repositorio hasta un servidor Debian con Docker, con
TLS, sin puertos publicados en la aplicación y con los documentos viviendo en memoria.

Todo lo que dice acá está verificado en una máquina local antes de escribirse. Los
números, los códigos de estado y las rutas son los que devolvió el stack real.

---

## Qué se despliega

Dos contenedores, definidos en `docker/docker-compose.prod.yml`:

| Contenedor | Qué hace | Puertos |
|---|---|---|
| `pdf-utils-app` | FastAPI + LibreOffice + Ghostscript + qpdf | **ninguno publicado**; sólo `expose: 8000` |
| `pdf-utils-edge` | Caddy 2.11: TLS, tope de cuerpo, cabeceras, logs | `80`, `443` |

La app no es alcanzable desde la red: sólo Caddy la ve, por la red interna del compose.
Eso no es una optimización, es la garantía de que nadie saltea el límite de tamaño ni el
TLS.

El compose separa dos redes: `internal` (`internal: true`, sin gateway) donde vive sólo
`app`, y `public` para la pata de Caddy que atiende 80/443. La app no puede iniciar
conexiones salientes a Internet ni a la LAN del host (mitiga el fetch remoto/SSRF de
LibreOffice); además, `/html-to-pdf/` neutraliza URLs remotas antes de convertir y
`CORS_ALLOW_ORIGINS` queda vacío por default (mismo origen, sin credenciales).

## Requisitos del servidor

- Debian 12 o 13, con Docker Engine 24+ y el plugin `docker compose` (`docker compose version`).
- 2 GB de RAM libres como mínimo (`mem_limit` de la app es 2 GB; Caddy suma poco).
- 8 GB de disco para la imagen: LibreOffice es el bulto grande.
- 80 y 443 libres. **Si el servidor ya tiene un Caddy o un Nginx escuchando ahí, este
  compose no va a levantar** — ver «Problemas conocidos».
- Un nombre que resuelva al servidor: `pdf.example.local` en el DNS interno, o una IP
  fija más una entrada en `/etc/hosts` de cada máquina.

La arquitectura no importa: desde que se fue Aspose, la imagen se construye igual en
`amd64` y en `arm64`.

---

## 1. Nombre y DNS

Elegí el nombre y confirmá que resuelve **desde el servidor** y **desde una máquina
cliente**:

```bash
getent hosts pdf.example.local
```

Si no resuelve, no sigas: Caddy emite el certificado para ese nombre, y un certificado
para un nombre que nadie resuelve no sirve para nada.

## 2. Copiar el código y definir el nombre

```bash
git clone <url-del-repo> pdf-utils
cd pdf-utils
printf 'PDF_HOST=pdf.example.local\n' > docker/.env
```

El `.env` va en **`docker/`**, al lado del compose. Con `-f docker/docker-compose.prod.yml`
compose toma ese directorio como raíz del proyecto y busca el `.env` ahí, no en el
directorio desde donde se ejecuta el comando. Ponerlo en la raíz del repo no da error:
simplemente se ignora, `PDF_HOST` queda en `localhost` y el sitio responde sólo a ese
nombre.

El nombre tiene que resolver desde el servidor y desde las máquinas de los usuarios.

`.env` no se commitea. Si el repo no lo ignora, agregalo a `.gitignore` antes de seguir.

## 3. Construir y levantar

```bash
docker compose -f docker/docker-compose.prod.yml up -d --build
```

La primera construcción tarda entre 8 y 15 minutos: descarga LibreOffice y compila la
capa de Python. Las siguientes, con el código sin cambios, son de segundos.

## 4. Verificar

Estos ocho chequeos son el despliegue. Si alguno falla, el servicio no está listo,
aunque los otros siete pasen.

| # | Comando | Esperado |
|---|---|---|
| 1 | `docker compose -f docker/docker-compose.prod.yml ps` | `app` y `caddy` en `Up (healthy)` |
| 2 | `curl -k https://pdf.example.local/health` | `200` con JSON de estado |
| 3 | `docker ps --filter name=pdf-utils-app --format '{{.Ports}}'` | `8000/tcp` y **nada más** |
| 4 | `docker inspect pdf-utils-app --format '{{.HostConfig.ReadonlyRootfs}}'` | `true` |
| 5 | `docker exec pdf-utils-app ls -A /tmp/pdf_utils` | vacío, sin salida |
| 6 | Convertir un `.docx` real (abajo) | `200` y un PDF válido |
| 7 | Subir 55 MB (abajo) | `413` con el límite en el mensaje |
| 8 | OCR sobre un escaneo real (abajo) | `200` y texto extraíble en la salida |

**Chequeo 6 — una conversión de verdad.** No alcanza con que `/health` responda: eso
prueba que Python arrancó, no que LibreOffice convierte.

```bash
curl -k -F "file=@informe.docx" -o salida.pdf -w '%{http_code}\n' \
  https://pdf.example.local/word-to-pdf/
head -c 4 salida.pdf        # tiene que imprimir %PDF
```

**Chequeo 8 — el OCR funciona, no sólo está instalado.** Tesseract puede estar en la
imagen y aun así fallar por una fuente, un locale o un permiso. La prueba es un escaneo
de verdad: un PDF cuya única página sea una imagen sin texto.

```bash
curl -k -F "file=@escaneado.pdf" -F "language=spa+eng" -o con-texto.pdf \
  -w '%{http_code}\n' https://pdf.example.local/ocr/

# Tiene que devolver 200 y el PDF traer texto seleccionable:
curl -k -F "file=@con-texto.pdf" https://pdf.example.local/pdf-to-text/ -o texto.txt
grep -i "contrato" texto.txt
```

Si `/ocr/` devuelve `500` con "ocrmypdf is not installed", la imagen se construyó sin el
`apt install` de Tesseract: reconstruir, no parchear el contenedor en caliente.

**Chequeo 7 — el tope de tamaño.** El límite de la aplicación es 50 MiB
(`MAX_FILE_SIZE=52428800`). Por encima de eso, y por debajo del tope del borde:

```bash
head -c 55000000 /dev/urandom > grande.bin
curl -k -F "file=@grande.bin" -w '%{http_code}\n' \
  https://pdf.example.local/word-to-pdf/
# 413  {"detail":"File too large: 55000000 bytes (max: 52428800 bytes)"}
rm grande.bin
```

Un archivo por encima de ~60 MB ni siquiera llega: Caddy corta la conexión. El tope del
borde existe para que nada gigante entre al parser; el de la app existe para que el
usuario reciba un mensaje y no un corte.

**Privacidad, verificable.** Después de las pruebas de arriba:

```bash
docker exec pdf-utils-app ls -A /tmp/pdf_utils | wc -l    # 0
```

Los temporales viven en `tmpfs` (RAM), uno por request, y se borran también cuando la
conversión falla. Si ese número no es 0, algo está escribiendo fuera del workspace y hay
que mirarlo antes de abrir el servicio a los usuarios.

## 5. Que los navegadores confíen en el certificado

El Caddyfile usa `tls internal`: Caddy genera su propia autoridad y firma con ella. El
navegador de cada usuario no la conoce, así que sin este paso van a ver «conexión no
privada» en cada visita.

### Opción A — nombre público (recomendado si existe)

Si el nombre resuelve desde internet y 80/443 llegan al servidor, cambiá en
`docker/Caddyfile`:

```
{$PDF_HOST:localhost} {
	tls internal
```

por

```
{$PDF_HOST:localhost} {
```

y Caddy emite un certificado de Let's Encrypt. Nada que instalar en las máquinas. Es el
camino sin fricción y el que conviene si el servidor tiene nombre público.

### Opción B — red interna

Exportá la CA y distribuirla:

```bash
docker compose -f docker/docker-compose.prod.yml exec caddy \
  cat /data/caddy/pki/authorities/local/root.crt > caddy-root.crt
```

- **Windows**: doble clic en `caddy-root.crt` → *Instalar certificado* → *Equipo local* →
  *Colocar todos los certificados en el siguiente almacén* → **Entidades de certificación
  raíz de confianza**. Requiere permisos de administrador.
- **macOS**: doble clic → *Acceso a Llaveros* → *Sistema* → buscar el certificado →
  doble clic → *Confiar* → *Confiar siempre*.
- **Linux**: `sudo cp caddy-root.crt /usr/local/share/ca-certificates/ && sudo update-ca-certificates`.
  Firefox y Chrome pueden tener su propio almacén: en Firefox, *Preferencias* →
  *Privacidad y seguridad* → *Certificados* → *Ver certificados* → *Autoridades* → *Importar*.

Se puede distribuir por GPO si la organización la tiene; es el mismo archivo.

## Límites del servicio

| Límite | Valor | Dónde | Qué pasa al superarlo |
|---|---|---|---|
| Tamaño de archivo | 50 MiB | `MAX_FILE_SIZE` en el compose | `413` con el límite en el mensaje |
| Tamaño de request | 60 MB | `request_body` en el Caddyfile | la conexión se corta antes de la app |
| Tiempo de respuesta | 180 s | Caddy `response_header_timeout` | `504` del borde |
| Conversión | 120 s | `CONVERSION_TIMEOUT` | error de la app con el motivo |
| Ghostscript | 60 s | `GS_TIMEOUT` | error con el stderr de `gs` |
| Memoria de la app | 2 GB | `mem_limit` | el contenedor se reinicia |
| Procesos | 256 | `pids_limit` | se rechaza el fork |
| CPU | 2 núcleos | `cpus` | las conversiones se encolan |

Un archivo de 50 MB puede inflarse mucho al convertirse: estos topes hacen que el peor
caso sea lento, no que el servidor se caiga.

## Operación

**Logs.**

```bash
docker compose -f docker/docker-compose.prod.yml logs -f app     # aplicación
docker compose -f docker/docker-compose.prod.yml logs -f caddy   # borde
```

El Caddyfile además escribe un log con formato JSON en `/var/log/caddy/pdf-utils.log`
dentro del contenedor, rotado a 10 MB por 3 archivos.

**Actualizar.**

```bash
git pull
docker compose -f docker/docker-compose.prod.yml up -d --build
```

Con el árbol limpio. Construir mientras alguien edita el repo cuece una versión a medias:
con `python-pptx` eso ya dejó la app en un bucle de reinicio.

**Volver atrás.** Si el `git pull` trajo algo roto:

```bash
git log --oneline -5
git checkout <commit-anterior>
docker compose -f docker/docker-compose.prod.yml up -d --build
```

Los documentos no se pierden en un rollback: no hay estado en disco, sólo configuración.

**Reiniciar sin reconstruir.**

```bash
docker compose -f docker/docker-compose.prod.yml restart app
```

## Problemas conocidos

| Síntoma | Causa | Arreglo |
|---|---|---|
| `https://<ip-del-servidor>` no conecta (`tls: internal error`, sin respuesta) | con `tls internal`, un certificado emitido para una IP no se puede seleccionar: el cliente no manda SNI cuando la URL es una IP | usar un nombre: una entrada en el DNS interno o en el `hosts` de cada máquina, y poner ese nombre en `PDF_HOST` |
| `bind: address already in use` en el arranque | otro Caddy o Nginx ocupa 80/443 | parar el otro servicio, o sacar los `ports` de `caddy` y poner este detrás del proxy existente |
| «conexión no privada» en el navegador | falta la CA de Caddy | paso 5, opción B |
| Conversión que se cuelga sin error | `/dev/shm` chico: LibreOffice se cuelga con los 64 MB por defecto | ya resuelto con `shm_size: 512m`; si reaparece, revisar que el compose sea el que corre |
| `soffice` falla con «no puede crear el perfil» | `HOME` sin escritura en un contenedor de sólo lectura | ya resuelto con `HOME=/tmp` y el `tmpfs` |
| El contenedor se reinicia solo | `mem_limit` alcanzado por un archivo patológico | mirar los logs, y si es recurrente subir a `3g` o bajar `MAX_FILE_SIZE` |
| `404` en una URL vieja | se borró esa conversión | ver la tabla del README; `/pdf-to-docx` redirige a `/pdf-to-word` |

## Lo que este despliegue no trae

Para que nadie lo descubra en producción:

- **No hay autenticación.** Cualquiera que llegue a la URL puede convertir archivos. Si el
  servidor es alcanzable desde fuera de la red interna, eso es una puerta abierta.
  El orden correcto es: primero red interna o VPN, después autenticación.
- **No hay cuotas por usuario ni historial.** No se guarda nada, que es la promesa del
  producto, pero también significa que no hay límites de uso más allá de los topes de
  arriba.
- **No hay almacenamiento externo.** Los resultados se descargan; no quedan en ningún
  lado.
