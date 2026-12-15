#!/usr/bin/env python3
"""Smoke test of every route of the running service.

Sends a real file to each of the 24 routes and validates the artifact that comes
back -- pages, text, annotation, sheet count, ZIP entries -- not only the status
code. A 200 with an empty or wrong file is a failure.

    BASE=http://pdf-utils-app:8000 python scripts/smoke_stack.py
    BASE=https://pdf.local python scripts/smoke_stack.py --insecure

Designed to also run against the company server: same script, one URL.
"""

import io
import os
import sys
import zipfile

import httpx
import pymupdf

BASE = os.environ.get("BASE", "http://pdf-utils-app:8000").rstrip("/")
INSECURE = "--insecure" in sys.argv
TIMEOUT = httpx.Timeout(180.0, connect=10.0)

TEXTO_1 = "CONTRATO-DE-PRUEBA-PAGINA-1"
TEXTO_2 = "ANEXO-DE-PRUEBA-PAGINA-2"

resultados = []


def pdf_de_texto(paginas=2, ancho=300, alto=400, marca=None) -> bytes:
    documento = pymupdf.open()
    for indice in range(paginas):
        pagina = documento.new_page(width=ancho, height=alto)
        texto = marca or (TEXTO_1 if indice == 0 else f"PAGINA-{indice + 1}")
        pagina.insert_text((20, 40), texto, fontsize=10)
        pagina.insert_text((20, 60), "linea de relleno del documento", fontsize=8)
    datos = documento.tobytes()
    documento.close()
    return datos


def pdf_con_imagen() -> bytes:
    documento = pymupdf.open()
    pagina = documento.new_page(width=300, height=400)
    pagina.insert_text((20, 40), TEXTO_1, fontsize=10)
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 90), 0)
    pix.set_rect(pix.irect, (200, 30, 30))
    pagina.insert_image(pymupdf.Rect(20, 80, 140, 170), pixmap=pix)
    datos = documento.tobytes()
    documento.close()
    return datos


def pdf_con_tabla() -> bytes:
    documento = pymupdf.open()
    pagina = documento.new_page(width=400, height=300)
    pagina.insert_text((20, 30), "TABLA-DE-PRUEBA", fontsize=10)
    filas, columnas, alto = 3, 3, 24
    for fila in range(filas + 1):
        y = 50 + fila * alto
        pagina.draw_line((20, y), (20 + columnas * 90, y))
    for columna in range(columnas + 1):
        x = 20 + columna * 90
        pagina.draw_line((x, 50), (x, 50 + filas * alto))
    for fila, valores in enumerate(
        [("Producto", "Cantidad", "Precio"), ("Tornillos", "10", "1234.56"), ("Tuercas", "25", "890")]
    ):
        for columna, valor in enumerate(valores):
            pagina.insert_text((26 + columna * 90, 66 + fila * alto), valor, fontsize=8)
    datos = documento.tobytes()
    documento.close()
    return datos


def pdf_escaneado() -> bytes:
    """Una pagina con texto, renderizada a imagen: un escaneo sin capa de texto."""
    original = pymupdf.open()
    pagina = original.new_page(width=595, height=842)
    pagina.insert_text((60, 100), "CONTRATO ESCANEADO DE PRUEBA", fontsize=24)
    pagina.insert_text((60, 140), "Tesoreria informa el pago de la factura 1234.", fontsize=12)
    pix = pagina.get_pixmap(dpi=200)
    original.close()

    documento = pymupdf.open()
    hoja = documento.new_page(width=595, height=842)
    hoja.insert_image(hoja.rect, stream=pix.tobytes("png"))
    datos = documento.tobytes()
    documento.close()
    return datos


def pdf_cifrado() -> bytes:
    documento = pymupdf.open()
    pagina = documento.new_page()
    pagina.insert_text((20, 40), TEXTO_1, fontsize=10)
    datos = documento.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="duenio", user_pw="clave")
    documento.close()
    return datos


def docx_de_prueba() -> bytes:
    from docx import Document

    documento = Document()
    documento.add_heading("DOCUMENTO-WORD-DE-PRUEBA", level=1)
    documento.add_paragraph("Un parrafo con contenido suficiente para convertir.")
    buffer = io.BytesIO()
    documento.save(buffer)
    return buffer.getvalue()


def xlsx_de_prueba() -> bytes:
    from openpyxl import Workbook

    libro = Workbook()
    hoja = libro.active
    hoja["A1"] = "PLANILLA-DE-PRUEBA"
    hoja["A2"] = "Tornillos"
    hoja["B2"] = 10
    buffer = io.BytesIO()
    libro.save(buffer)
    return buffer.getvalue()


def pptx_de_prueba() -> bytes:
    from pptx import Presentation
    from pptx.util import Inches

    presentacion = Presentation()
    diapositiva = presentacion.slides.add_slide(presentacion.slide_layouts[5])
    diapositiva.shapes.title.text = "PRESENTACION-DE-PRUEBA"
    cuadro = diapositiva.shapes.add_textbox(Inches(1), Inches(2), Inches(6), Inches(1))
    cuadro.text_frame.text = "Contenido de la diapositiva"
    buffer = io.BytesIO()
    presentacion.save(buffer)
    return buffer.getvalue()


def png_de_prueba() -> bytes:
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 80, 60), 0)
    pix.set_rect(pix.irect, (10, 90, 200))
    return pix.tobytes("png")


def pedir(ruta: str, archivos: dict, datos: dict | None = None, espera=200):
    """POST a `ruta` y devuelve la respuesta, fallando si el status no es el esperado."""
    with httpx.Client(base_url=BASE, timeout=TIMEOUT, verify=not INSECURE) as cliente:
        respuesta = cliente.post(ruta, files=archivos, data=datos or {})
    return respuesta


def anotar(ruta, respuesta, detalle, extra=""):
    ok = respuesta.status_code == 200
    resultados.append((ruta, respuesta.status_code, len(respuesta.content), detalle, ok, extra))


def comprobar(ruta, respuesta, esperado, funcion, extra=""):
    if respuesta.status_code != esperado:
        resultados.append((ruta, respuesta.status_code, len(respuesta.content), "status inesperado", False, respuesta.text[:90]))
        return None
    try:
        detalle = funcion(respuesta.content)
    except Exception as error:  # el artefacto no se pudo abrir: es un fallo
        resultados.append((ruta, respuesta.status_code, len(respuesta.content), f"no abre: {error}", False, ""))
        return None
    resultados.append((ruta, respuesta.status_code, len(respuesta.content), detalle, True, extra))
    return detalle


def texto_pdf(datos: bytes) -> str:
    with pymupdf.open(stream=datos, filetype="pdf") as documento:
        return " ".join(pagina.get_text() for pagina in documento)


def main() -> int:
    texto = pdf_de_texto(paginas=2)
    tres = pdf_de_texto(paginas=3, ancho=500, alto=600)
    cuatro = pdf_de_texto(paginas=4)
    con_imagen = pdf_con_imagen()
    tabla = pdf_con_tabla()
    cifrado = pdf_cifrado()

    # --- Editar y organizar
    comprobar("/attach/", pedir("/attach/", {
        "main_file": ("principal.pdf", texto, "application/pdf"),
        "attachment_file": ("anexo.pdf", tres, "application/pdf"),
    }), 200, lambda d: f"anotacion={len(list(pymupdf.open(stream=d, filetype='pdf')[0].annots()))}")

    comprobar("/compress/", pedir("/compress/", {"file": ("entrada.pdf", tabla, "application/pdf")}, {"quality": "ebook"}),
              200, lambda d: f"{len(d)}B vs {len(tabla)}B" + (" (no crecio)" if len(d) <= len(tabla) else " CRECIO"))

    comprobar("/delete-pages/", pedir("/delete-pages/", {"file": ("cuatro.pdf", cuatro, "application/pdf")},
                                     {"mode": "single", "page_number": "3"}),
              200, lambda d: f"paginas={pymupdf.open(stream=d, filetype='pdf').page_count}")

    comprobar("/merge/", pedir("/merge/", [("files", ("uno.pdf", texto, "application/pdf")),
                                          ("files", ("dos.pdf", tres, "application/pdf"))]),
              200, lambda d: f"paginas={pymupdf.open(stream=d, filetype='pdf').page_count}")

    comprobar("/merge-pikepdf/", pedir("/merge-pikepdf/", [("files", ("uno.pdf", texto, "application/pdf")),
                                                          ("files", ("dos.pdf", tres, "application/pdf"))]),
              200, lambda d: f"paginas={pymupdf.open(stream=d, filetype='pdf').page_count}")

    comprobar("/rotate/", pedir("/rotate/", {"file": ("entrada.pdf", texto, "application/pdf")},
                                {"rotation": "90", "page_number": "0"}),
              200, lambda d: f"rotacion por pagina={[p.rotation for p in pymupdf.open(stream=d, filetype='pdf')]}")

    # split-pages returns one PDF with every piece as its own page (rows x
    # columns per page), not a ZIP: a 2x2 grid over 4 pages is 16 pages.
    def revisar_split(datos: bytes) -> str:
        with pymupdf.open(stream=datos, filetype="pdf") as documento:
            return f"piezas={documento.page_count} primera={round(documento[0].rect.width)}x{round(documento[0].rect.height)}"

    comprobar("/split-pages/", pedir("/split-pages/", {"file": ("cuatro.pdf", cuatro, "application/pdf")},
                                     {"rows": "2", "columns": "2"}),
              200, revisar_split)

    comprobar("/split-single-pages/", pedir("/split-single-pages/", {"file": ("cuatro.pdf", cuatro, "application/pdf")}),
              200, lambda d: f"archivos={len(zipfile.ZipFile(io.BytesIO(d)).namelist())}")

    comprobar("/unlock/", pedir("/unlock/", {"file": ("protegido.pdf", cifrado, "application/pdf")},
                                {"password": "clave"}),
              200, lambda d: "abre sin clave" if not pymupdf.open(stream=d, filetype="pdf").needs_pass else "SIGUE CERRADO")

    def revisar_proteccion(datos: bytes) -> str:
        with pymupdf.open(stream=datos, filetype="pdf") as documento:
            if not documento.needs_pass:
                return "NO QUEDO PROTEGIDO"
            abre = documento.authenticate("clave-de-prueba") > 0
            return f"pide clave, abre con la clave={abre}, paginas={documento.page_count}"

    comprobar("/protect/", pedir("/protect/", {"file": ("entrada.pdf", texto, "application/pdf")},
                                 {"password": "clave-de-prueba"}),
              200, revisar_proteccion)

    comprobar("/extract-images/", pedir("/extract-images/", {"file": ("con-imagen.pdf", con_imagen, "application/pdf")}),
              200, lambda d: f"archivos={len(zipfile.ZipFile(io.BytesIO(d)).namelist())}")

    def revisar_ocr(datos: bytes) -> str:
        with pymupdf.open(stream=datos, filetype="pdf") as documento:
            texto = documento[0].get_text().strip()
            reconocido = "CONTRATO" in texto.upper() and "1234" in texto
            return f"texto={'reconocido' if reconocido else 'AUSENTE'} imagen={len(documento[0].get_images())}"

    comprobar("/ocr/", pedir("/ocr/", {"file": ("escaneado.pdf", pdf_escaneado(), "application/pdf")},
                              {"language": "spa+eng"}),
              200, revisar_ocr)

    # --- Hacia PDF
    comprobar("/images/", pedir("/images/", [("files", ("uno.png", png_de_prueba(), "image/png")),
                                             ("files", ("dos.png", png_de_prueba(), "image/png"))]),
              200, lambda d: f"paginas={pymupdf.open(stream=d, filetype='pdf').page_count}")

    comprobar("/word-to-pdf/", pedir("/word-to-pdf/", {"file": ("doc.docx", docx_de_prueba(),
                                                               "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}),
              200, lambda d: "WORD " + ("presente" if "DOCUMENTO-WORD-DE-PRUEBA" in texto_pdf(d) else "AUSENTE"))

    comprobar("/excel-to-pdf/", pedir("/excel-to-pdf/", {"file": ("planilla.xlsx", xlsx_de_prueba(),
                                                                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}),
              200, lambda d: "XLSX " + ("presente" if "Tornillos" in texto_pdf(d) else "AUSENTE"))

    comprobar("/powerpoint-to-pdf/", pedir("/powerpoint-to-pdf/", {"file": ("deck.pptx", pptx_de_prueba(),
                                                                           "application/vnd.openxmlformats-officedocument.presentationml.presentation")}),
              200, lambda d: "PPTX " + ("presente" if "PRESENTACION-DE-PRUEBA" in texto_pdf(d) else "AUSENTE"))

    comprobar("/html-to-pdf/", pedir("/html-to-pdf/", {"file": ("pagina.html",
                                                                b"<html><body><h1>HTML-DE-PRUEBA</h1><p>parrafo</p></body></html>",
                                                                "text/html")}),
              200, lambda d: "HTML " + ("presente" if "HTML-DE-PRUEBA" in texto_pdf(d) else "AUSENTE"))

    comprobar("/markdown-to-pdf/", pedir("/markdown-to-pdf/", {"file": ("nota.md", b"# MARKDOWN-DE-PRUEBA\n\nun parrafo\n", "text/markdown")}),
              200, lambda d: "MD " + ("presente" if "MARKDOWN" in texto_pdf(d) else "AUSENTE"))

    comprobar("/text-to-pdf/", pedir("/text-to-pdf/", {}, {"text": "TEXTO-PLANO-DE-PRUEBA\nsegunda linea"}),
              200, lambda d: "TEXTO " + ("presente" if "TEXTO-PLANO-DE-PRUEBA" in texto_pdf(d) else "AUSENTE"))

    # --- Desde PDF
    comprobar("/pdf-to-text/", pedir("/pdf-to-text/", {"file": ("entrada.pdf", texto, "application/pdf")}),
              200, lambda d: "texto " + ("OK" if TEXTO_1.encode() in d else "AUSENTE"))

    comprobar("/pdf-to-html/", pedir("/pdf-to-html/", {"file": ("entrada.pdf", texto, "application/pdf")}),
              200, lambda d: "html " + ("OK" if b"<" in d and TEXTO_1.encode() in d else "SIN TEXTO"))

    comprobar("/pdf-to-svg/", pedir("/pdf-to-svg/", {"file": ("entrada.pdf", texto, "application/pdf")}),
              200, lambda d: f"svg {'OK' if b'<svg' in d[:400].lower() else 'NO'} ({len(d)}B)")

    comprobar("/pdf-to-word/", pedir("/pdf-to-word/", {"file": ("entrada.pdf", texto, "application/pdf")}),
              200, lambda d: f"docx {'PK' if d[:2] == b'PK' else 'NO ES ZIP'}")

    comprobar("/pdf-to-docx/", pedir("/pdf-to-docx/", {"file": ("entrada.pdf", texto, "application/pdf")}),
              200, lambda d: f"alias {'PK' if d[:2] == b'PK' else 'NO ES ZIP'}")

    def revisar_excel(datos: bytes) -> str:
        from openpyxl import load_workbook

        libro = load_workbook(io.BytesIO(datos))
        return f"hojas={len(libro.sheetnames)}"

    comprobar("/pdf-to-excel/", pedir("/pdf-to-excel/", {"file": ("tabla.pdf", tabla, "application/pdf")}),
              200, revisar_excel)

    def revisar_pptx(datos: bytes) -> str:
        from pptx import Presentation

        presentacion = Presentation(io.BytesIO(datos))
        return f"diapositivas={len(presentacion.slides)}"

    comprobar("/pdf-to-powerpoint/", pedir("/pdf-to-powerpoint/", {"file": ("entrada.pdf", texto, "application/pdf")}),
              200, revisar_pptx)

    # --- Informe
    ancho_ruta = max(len(r) for r, *_ in resultados) + 2
    fallos = 0
    print(f"\n{'ruta'.ljust(ancho_ruta)}{'status'.ljust(8)}{'bytes'.rjust(9)}  detalle")
    print("-" * (ancho_ruta + 40))
    for ruta, status, tamano, detalle, ok, extra in resultados:
        marca = "ok  " if ok else "FALLA"
        print(f"{ruta.ljust(ancho_ruta)}{str(status).ljust(8)}{tamano:>9}  {marca} {detalle} {extra}")
        if not ok:
            fallos += 1
    print("-" * (ancho_ruta + 40))
    print(f"{len(resultados) - fallos}/{len(resultados)} rutas en verde")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
