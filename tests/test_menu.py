"""The menu is the product: a route without a card does not exist for the user.

Twice now a working route shipped with no way to reach it -- PDF to Word, Excel
and PowerPoint, and later HTML to PDF. Nobody could click them while the API
answered fine. This test makes that impossible: every route needs a card, and
the two that do not are listed here with the reason.
"""

import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parent.parent

# Deliberately without a card:
#   /merge-pikepdf  segunda implementación de merge, la UI usa /merge
#   /pdf-to-docx    alias de /pdf-to-word, su página redirige
SIN_TARJETA = {"/merge-pikepdf", "/pdf-to-docx"}


def rutas_de_la_api() -> set[str]:
    rutas = set()
    for archivo in (RAIZ / "app" / "api" / "routes").glob("*.py"):
        encontrado = re.search(r'APIRouter\(prefix="([^"]*)"', archivo.read_text())
        if encontrado:
            rutas.add(encontrado.group(1))
    return rutas


def tarjetas_del_menu() -> set[str]:
    html = (RAIZ / "app" / "templates" / "index.html").read_text()
    return set(re.findall(r'<a href="(/[^"]*)" class="card', html))


def test_cada_ruta_tiene_su_tarjeta_en_el_menu() -> None:
    faltan = sorted(rutas_de_la_api() - tarjetas_del_menu() - SIN_TARJETA)
    assert faltan == [], f"rutas sin tarjeta en el menú: {faltan}"


def test_ninguna_tarjeta_apunta_a_una_ruta_inexistente() -> None:
    """A card whose link 404s is worse than a missing card."""
    sobran = sorted(tarjetas_del_menu() - rutas_de_la_api())
    assert sobran == [], f"tarjetas que no llevan a ninguna ruta: {sobran}"


def test_el_menu_tiene_las_divisiones_balanceadas() -> None:
    """A card deleted by hand used to leave an empty column behind."""
    html = (RAIZ / "app" / "templates" / "index.html").read_text()
    assert html.count("<div") == html.count("</div>")
