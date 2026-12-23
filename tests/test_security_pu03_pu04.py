"""Regression tests for PU-03 (remote HTML resources / Docker egress) and PU-04 (CORS)."""

import asyncio
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config.settings import Settings, settings
from app.core.html_sanitize import is_blocked_url, sanitize_html_for_offline_render
from app.core import html_to_pdf_open
from app.main import app, configure_cors, normalize_cors_origins

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# PU-04: CORS explicit origins, no credentials, no wildcards
# ---------------------------------------------------------------------------


def _cors_app(origins):
    test_app = FastAPI()

    @test_app.get("/ping")
    async def ping():
        return {"ok": True}

    @test_app.post("/ping")
    async def post_ping():
        return {"ok": True}

    configure_cors(test_app, origins)
    return test_app


def test_default_app_does_not_advertise_cors_for_unlisted_origin(client):
    response = client.get("/health", headers={"Origin": "https://evil.example"})

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-credentials" not in response.headers


def test_listed_origin_gets_exact_origin_without_credentials():
    test_app = _cors_app(["https://ui.example", "https://ui.example/"])
    with TestClient(test_app) as client:
        response = client.get("/ping", headers={"Origin": "https://ui.example"})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://ui.example"
    assert "access-control-allow-credentials" not in response.headers
    assert response.headers.get("access-control-allow-origin") != "*"


def test_unlisted_origin_gets_no_acao_header():
    test_app = _cors_app(["https://ui.example"])
    with TestClient(test_app) as client:
        response = client.get("/ping", headers={"Origin": "https://evil.example"})

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
    assert "access-control-allow-credentials" not in response.headers


def test_preflight_works_for_listed_origin():
    test_app = _cors_app(["https://ui.example"])
    with TestClient(test_app) as client:
        response = client.options(
            "/ping",
            headers={
                "Origin": "https://ui.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://ui.example"
    assert "POST" in response.headers.get("access-control-allow-methods", "")
    assert "access-control-allow-credentials" not in response.headers


def test_preflight_for_unlisted_origin_is_rejected_without_acao():
    test_app = _cors_app(["https://ui.example"])
    with TestClient(test_app) as client:
        response = client.options(
            "/ping",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
            },
        )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_wildcard_origins_are_safely_ignored():
    assert normalize_cors_origins(["*", "https://*.evil.example", "https://ok.example/"]) == [
        "https://ok.example"
    ]
    test_app = _cors_app(["*", "https://*.evil.example", "https://ok.example"])
    with TestClient(test_app) as client:
        evil = client.get("/ping", headers={"Origin": "https://other.example"})
        ok = client.get("/ping", headers={"Origin": "https://ok.example"})

    assert "access-control-allow-origin" not in evil.headers
    assert ok.headers.get("access-control-allow-origin") == "https://ok.example"
    # Wildcards in settings are dropped too.
    assert Settings(cors_allow_origins="*, https://ok.example").cors_allow_origins == [
        "https://ok.example"
    ]
    assert Settings(cors_allow_origins=["https://ok.example"]).cors_allow_origins == [
        "https://ok.example"
    ]


# ---------------------------------------------------------------------------
# PU-03: HTML remote-resource neutralization
# ---------------------------------------------------------------------------


def test_sanitizer_decodes_css_escapes_before_scheme_check():
    document = (
        '<style>body{background:url(\\68\\74\\74\\70://evil.example/x)}</style>'
        '<style>@import "h\\74 tp://evil.example/import.css";</style>'
        '<div style="background:url(\\66\\69\\6c\\65:///etc/passwd)"></div>'
        '<div style="background:url(/*comment*/https://evil.example/y)"></div>'
    )
    sanitized = sanitize_html_for_offline_render(document)
    assert "evil.example" not in sanitized
    assert "etc/passwd" not in sanitized


def test_sanitizer_neutralizes_remote_resources_and_keeps_local_paths():
    document = """<!DOCTYPE html>
<html><head>
<link rel="stylesheet" href="https://evil.example/a.css">
<link rel="preload" href="//evil.example/font.woff2">
<style>
@import "https://evil.example/import.css";
@import url('//evil.example/import2.css');
body { background: url(https://evil.example/bg.png); }
.local { background: url('../img/bg.png'); }
</style>
<meta http-equiv="refresh" content="0;url=https://evil.example/next">
</head><body>
<img src="https://evil.example/a.png" srcset="https://evil.example/x.png 1x, local/one.png 2x, //evil.example/x2.png 3x">
<a href="http://evil.example/link">remote</a>
<a href="local/page.html">local</a>
<video poster="https://evil.example/poster.jpg" src="//evil.example/video.mp4"></video>
<form action="http://evil.example/post">
  <button formaction="https://evil.example/b">go</button>
</form>
<div style="background:url('https://evil.example/style.png')"></div>
<div style="background:url(&quot;http://evil.example/entity.png&quot;)"></div>
<img src="&#104;ttps://evil.example/encoded.png">
<img src="img/local.png">
</body></html>"""
    sanitized = sanitize_html_for_offline_render(document)

    assert "evil.example" not in sanitized
    assert 'href="local/page.html"' in sanitized
    assert 'src="img/local.png"' in sanitized
    assert "../img/bg.png" in sanitized
    assert "local/one.png 2x" in sanitized


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/a",
        "http://evil.example/a",
        "HTTPS://EVIL.EXAMPLE/a",
        "//evil.example/a",
        "ftp://evil.example/a",
        "file:///etc/passwd",
        "\\\\evil.example\\share",
        "  https://evil.example/a",
        "&#104;ttps://evil.example/a",
        "&quot;https://evil.example/a&quot;",
    ],
)
def test_is_blocked_url_detects_remote_variants(url):
    assert is_blocked_url(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "images/a.png",
        "./images/a.png",
        "../images/a.png",
        "/static/img/a.png",
        "#section",
        "data:image/png;base64,AAAA",
        "",
    ],
)
def test_is_blocked_url_preserves_local_and_data_urls(url):
    assert is_blocked_url(url) is False


@pytest.mark.asyncio
async def test_html_to_pdf_converts_sanitized_copy_and_cleans_it(tmp_path, monkeypatch):
    captured = {}

    class FakeProcessor:
        async def convert_to_pdf(self, input_path: Path, output_path: Path) -> None:
            captured["html"] = input_path.read_text(encoding="utf-8")
            captured["path"] = input_path
            output_path.write_bytes(b"%PDF-1.4\n")

    monkeypatch.setattr(html_to_pdf_open, "LibreOfficeProcessor", FakeProcessor)
    source = tmp_path / "informe.html"
    source.write_text(
        '<html><body><img src="https://evil.example/x.png"><img src="local.png"></body></html>',
        encoding="utf-8",
    )
    output = tmp_path / "informe.pdf"

    await html_to_pdf_open.html_to_pdf(source, output)

    assert output.read_bytes() == b"%PDF-1.4\n"
    assert "evil.example" not in captured["html"]
    assert 'src="local.png"' in captured["html"]
    # Sanitized copy was created next to the source and removed afterwards.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["informe.html", "informe.pdf"]


def test_html_route_uses_sanitized_input(client, temp_dir, monkeypatch):
    captured = {}

    class FakeProcessor:
        async def convert_to_pdf(self, input_path: Path, output_path: Path) -> None:
            captured["html"] = input_path.read_text(encoding="utf-8")
            output_path.write_bytes(b"%PDF-1.4\n")

    monkeypatch.setattr(html_to_pdf_open, "LibreOfficeProcessor", FakeProcessor)
    payload = (
        b'<!DOCTYPE html><html><body>'
        b'<img src="https://evil.example/a.png">'
        b'<p>Texto local</p>'
        b'</body></html>'
    )

    response = client.post(
        "/html-to-pdf/",
        files={"file": ("pagina.html", payload, "text/html")},
    )

    assert response.status_code == 200, response.text
    assert response.content[:4] == b"%PDF"
    assert "evil.example" not in captured["html"]
    assert "Texto local" in captured["html"]
    assert list(temp_dir.iterdir()) == []


# ---------------------------------------------------------------------------
# PU-03: production compose has an internal-only app network
# ---------------------------------------------------------------------------


def _load_compose(name: str) -> dict:
    with (PROJECT_ROOT / "docker" / name).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def test_prod_compose_app_has_no_internet_route_and_caddy_bridges_public():
    compose = _load_compose("docker-compose.prod.yml")
    services = compose["services"]
    networks = compose["networks"]

    app_service = services["app"]
    caddy_service = services["caddy"]

    assert "ports" not in app_service
    app_networks = app_service["networks"]
    assert app_networks
    for network_name in app_networks:
        assert networks[network_name].get("internal") is True, (
            f"app network {network_name} must be internal"
        )

    caddy_networks = caddy_service["networks"]
    assert any(name in app_networks for name in caddy_networks)
    public_networks = [name for name in caddy_networks if name not in app_networks]
    assert public_networks
    assert all(not networks[name].get("internal", False) for name in public_networks)
    assert {"80:80", "443:443"}.issubset(set(caddy_service["ports"]))


def test_dev_compose_remains_usable():
    compose = _load_compose("docker-compose.yml")
    service = compose["services"]["pdf-utils"]

    assert service["ports"] == ["8000:8000"]
    assert "build" in service
