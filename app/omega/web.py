"""Internet access: search + fetch. Results are untrusted data; callers must label them."""
import html
import ipaddress
import re
import socket
from urllib.parse import parse_qs, quote_plus, unquote, urljoin, urlparse

import httpx

UA = {"User-Agent": "Mozilla/5.0 (compatible; OmegaAI/0.2)"}
MAX_BYTES = 1_000_000


def check_url(url: str) -> None:
    """Block non-http(s) and private/loopback/link-local targets (SSRF guard)."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("Only http/https URLs are allowed")
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except socket.gaierror as exc:
        raise ValueError("Cannot resolve host") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
                or ip.is_multicast or ip.is_unspecified):
            raise ValueError("Target address is not public")


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def fetch(url: str, max_chars: int = 8000) -> str:
    current = url
    with httpx.Client(timeout=10, follow_redirects=False, headers=UA) as client:
        for _ in range(4):
            check_url(current)
            with client.stream("GET", current) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    current = urljoin(current, r.headers["location"])
                    continue
                r.raise_for_status()
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        break
                text = body.decode(r.encoding or "utf-8", "replace")
                if "html" in r.headers.get("content-type", ""):
                    text = html_to_text(text)
                return text[:max_chars]
    raise ValueError("Too many redirects")


def parse_search(page: str, limit: int = 5) -> list:
    results = []
    for m in re.finditer(
        r'(?s)<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
        r'(?:class="result__snippet"[^>]*>(.*?)</a>)?', page):
        href = html.unescape(m.group(1))
        if "uddg=" in href:
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        if href.startswith("//"):
            href = "https:" + href
        results.append({"title": html_to_text(m.group(2)), "url": href,
                        "snippet": html_to_text(m.group(3) or "")})
        if len(results) >= limit:
            break
    return results


def search(query: str, limit: int = 5) -> list:
    url = "https://html.duckduckgo.com/html/?q=" + quote_plus(query)
    with httpx.Client(timeout=10, headers=UA) as client:
        r = client.get(url)
        r.raise_for_status()
    return parse_search(r.text, limit)
