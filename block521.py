# --- 3.5.521 links begin ---
# A reply is text the model wrote, and the model can be steered by a page. The chat draws markdown
# images and links, so an image whose address carries the visitor's own words would send them to
# whoever owns that address the moment the reply renders. Images are ours or they are text; a link
# is kept when it points at our own pages, at our two contact channels, or at a host that was one
# of this answer's sources (and, off a source host, without a query string unless the whole address
# is a source). Everything else keeps its words and loses its address.
_LK_IMG = _re.compile(r"!\[([^\]\n]*)\]\(([^)\s]*)\)")
_LK_LINK = _re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^)\s]+)\)")
_LK_LOCAL_IMG = _re.compile(r"^/img/[0-9a-f]+\.(?:jpg|png|svg)$")
_LK_OWN_HOSTS = ("omega-ai-z5fx.onrender.com",)
_LK_OWN_URLS = ("https://wa.me/201032861841", "https://t.me/gscbnebot")


def _lk_host(url) -> str:
    try:
        h = (urllib.parse.urlparse(str(url or "")).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def _lk_norm(url) -> str:
    u = str(url or "").split("#", 1)[0].strip().lower()
    return u[:-1] if u.endswith("/") else u


def _links_clean(a, srcs=None):
    s = str(a if a is not None else "")
    if "](" not in s:
        return s
    hosts = set(_LK_OWN_HOSTS)
    exact = set()
    for x in (srcs or []):
        u = str((x or {}).get("url") or "") if isinstance(x, dict) else str(x or "")
        h = _lk_host(u)
        if h:
            hosts.add(h)
            exact.add(_lk_norm(u))

    def _img(m):
        return m.group(0) if _LK_LOCAL_IMG.match(m.group(2)) else m.group(1)

    def _lnk(m):
        text, url = m.group(1), m.group(2)
        if url.startswith("/") and not url.startswith("//"):
            return m.group(0)
        if not _re.match(r"https?://", url, _re.I):
            return text
        if any(url.lower().startswith(o) for o in _LK_OWN_URLS):
            return m.group(0)
        h = _lk_host(url)
        ok = bool(h) and any(h == x or h.endswith("." + x) or x.endswith("." + h) for x in hosts)
        if ok and "?" in url and _lk_norm(url) not in exact:
            ok = False
        return m.group(0) if ok else text

    return _outside_fences(s, lambda seg: _LK_LINK.sub(_lnk, _LK_IMG.sub(_img, seg)))
# --- 3.5.521 links end ---


