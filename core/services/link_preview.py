"""Extraction sécurisée d'aperçus de liens OpenGraph avec garde anti-SSRF."""

import ipaddress
import re
import socket
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
MAX_BYTES = 256 * 1024
FETCH_TIMEOUT = 3


def extract_first_url(text: str | None) -> str | None:
    """Extrait la première URL HTTP(S) d'un message texte."""
    if not text:
        return None
    match = URL_RE.search(text)
    return match.group(0).rstrip(".,);!?") if match else None


def is_safe_public_url(url: str) -> bool:
    """Bloque toute URL non HTTP(S) ou résolvant vers une adresse privée/loopback/interne (anti-SSRF)."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False

    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local") or host.endswith(".internal"):
        return False

    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except OSError:
        return False

    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def parse_opengraph_html(html: str, url: str) -> dict:
    """Extrait titre, description et image OpenGraph d'un document HTML."""
    soup = BeautifulSoup(html, "html.parser")

    def _meta(prop: str) -> str:
        tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
        return (tag.get("content") or "").strip() if tag else ""

    title = _meta("og:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
    description = _meta("og:description") or _meta("description")
    image = _meta("og:image")
    site_name = _meta("og:site_name") or urlparse(url).netloc

    if not title and not description:
        return {}
    return {
        "url": url,
        "title": title[:160],
        "description": description[:280],
        "image": image[:500] if image.startswith(("http://", "https://")) else "",
        "site_name": site_name[:80],
    }


def fetch_opengraph_preview(url: str) -> dict | None:
    """Récupère les métadonnées OpenGraph d'une URL publique sûre (ou None en cas d'échec/SSRF)."""
    if not is_safe_public_url(url):
        return None
    try:
        req = Request(url, headers={"User-Agent": "RinoChatLinkPreview/2.0"})
        with urlopen(req, timeout=FETCH_TIMEOUT) as resp:
            ctype = resp.headers.get("Content-Type", "")
            if "text/html" not in ctype.lower():
                return None
            raw = resp.read(MAX_BYTES).decode("utf-8", errors="ignore")
        return parse_opengraph_html(raw, url) or None
    except Exception:
        return None
