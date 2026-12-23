"""Neutralize remote resources in HTML before rendering it with LibreOffice.

LibreOffice imports an HTML document with its own loader and can request linked
resources while converting. The production container has no Internet route,
but the input is sanitized as well: http(s), ftp, file and protocol-relative
URLs are stripped from resource-bearing attributes and CSS, while local
relative paths are kept intact.
"""

from __future__ import annotations

import html as html_lib
import re

# Schemes that can cause an external/local fetch. Protocol-relative URLs start
# with // and inherit the current scheme; backslash UNC paths are also blocked.
_BLOCKED_URL_RE = re.compile(r"^(?:(?:https?|ftp|file):|//|\\\\)", re.IGNORECASE)

_URL_ATTR_RE = re.compile(
    r'(?P<prefix>\b(?P<name>src|href|srcset|poster|data|action|formaction|background|cite|longdesc|xlink:href|manifest|ping)\s*=\s*)'
    r'(?:(?P<quote>["\'])(?P<quoted>.*?)(?P=quote)|(?P<unquoted>[^\s>]+))',
    re.IGNORECASE | re.DOTALL,
)

_CSS_URL_RE = re.compile(
    r'url\s*\(\s*(?P<quote>["\']?)(?P<url>.*?)(?P=quote)\s*\)',
    re.IGNORECASE | re.DOTALL,
)

_CSS_IMPORT_RE = re.compile(
    r'(@import\s+)(?P<quote>["\'])(?P<url>[^"\']+)(?P=quote)',
    re.IGNORECASE,
)

_META_TAG_RE = re.compile(r'<meta\b[^>]*>', re.IGNORECASE | re.DOTALL)
_CONTENT_ATTR_RE = re.compile(
    r'(?P<prefix>\bcontent\s*=\s*)(?:(?P<quote>["\'])(?P<quoted>.*?)(?P=quote)|(?P<unquoted>[^\s>]+))',
    re.IGNORECASE | re.DOTALL,
)
_REMOTE_IN_TEXT_RE = re.compile(r'(?:https?|ftp):|(?://|\\)', re.IGNORECASE)


def is_blocked_url(value: str) -> bool:
    """Whether a URL value points to an external or absolute resource."""
    if not value:
        return False
    decoded = html_lib.unescape(value)
    # Ignore control/whitespace characters and wrapping quotes that parsers strip.
    compact = re.sub(r"[\x00-\x20\x7f\u00a0]+", "", decoded).strip("\"'")
    return bool(_BLOCKED_URL_RE.match(compact))


def _sanitize_srcset(value: str) -> str:
    """Drop remote candidates from a srcset, keeping local relative ones."""
    kept: list[str] = []
    for candidate in re.split(r",\s*", value):
        candidate = candidate.strip()
        if not candidate:
            continue
        parts = candidate.split(None, 1)
        url = parts[0]
        if is_blocked_url(url):
            continue
        kept.append(candidate)
    return ", ".join(kept)


def _sanitize_attr(match: re.Match) -> str:
    name = match.group("name").lower()
    quoted = match.group("quoted")
    value = quoted if quoted is not None else match.group("unquoted")
    if value is None:
        return match.group(0)
    if name == "srcset":
        new_value = _sanitize_srcset(value)
    elif is_blocked_url(value):
        new_value = ""
    else:
        return match.group(0)

    if new_value == value:
        return match.group(0)
    prefix = match.group("prefix")
    quote = match.group("quote")
    if quote:
        return f"{prefix}{quote}{new_value}{quote}"
    return f'{prefix}"{new_value}"'


def _sanitize_css_url(match: re.Match) -> str:
    if is_blocked_url(match.group("url")):
        return "url()"
    return match.group(0)


def _sanitize_css_import(match: re.Match) -> str:
    if is_blocked_url(match.group("url")):
        return f"{match.group(1)}url()"
    return match.group(0)


def _sanitize_meta_tag(match: re.Match) -> str:
    tag = match.group(0)
    if "refresh" not in tag.lower():
        return tag

    def repl_content(content_match: re.Match) -> str:
        value = (
            content_match.group("quoted")
            if content_match.group("quoted") is not None
            else content_match.group("unquoted")
        )
        if value is None:
            return content_match.group(0)
        decoded = html_lib.unescape(value)
        if _REMOTE_IN_TEXT_RE.search(decoded):
            prefix = content_match.group("prefix")
            quote = content_match.group("quote") or '"'
            return f"{prefix}{quote}0{quote}"
        return content_match.group(0)

    return _CONTENT_ATTR_RE.sub(repl_content, tag)


def sanitize_html_for_offline_render(document: str) -> str:
    """Return HTML with remote resource URLs disabled; local paths untouched."""
    sanitized = _URL_ATTR_RE.sub(_sanitize_attr, document)
    sanitized = _CSS_URL_RE.sub(_sanitize_css_url, sanitized)
    sanitized = _CSS_IMPORT_RE.sub(_sanitize_css_import, sanitized)
    sanitized = _META_TAG_RE.sub(_sanitize_meta_tag, sanitized)
    return sanitized
