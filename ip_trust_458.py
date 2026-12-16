"""3.5.458: one identity resolver, and no forwarded header is ever an identity.

Measured on the live 3.5.457 (16 Dec 2026):
  - the rate limit holds: 46 POSTs to /api/webchat from one client, each with a different first
    x-forwarded-for entry, hit the 40/hour wall at request 35 (plus the 6 already spent that
    hour). _rl_ip reads the edge-appended entry, so that half is not escapable as written.
  - _client_ip (line 513) takes the FIRST x-forwarded-for entry, the one the caller writes, and
    feeds _is_probe_ip -> _bearer_is_probe -> _cap_cid. A forged first entry therefore buys the
    probe identity (its tool allowance) with no key, and a rotating one resets the guest tool
    allowance bucket.
  - _cap_cid (5894) derives the guest bucket from that same first entry.
  - _door_client_ip (55939) is the one function with the right rule and almost nothing uses it.

This patch makes _door_client_ip the single resolver, removes every other parse, and makes
cf-connecting-ip a log field only: a direct hit on the origin presents the same private peer as
our own edge, so a header only Cloudflare is supposed to set proves nothing about its sender.

Run from /app. Idempotent: it refuses a second run.
"""
import hashlib
import re
import sys

PATH = "omega/api.py"

INSERT_BLOCK = '''# 3.5.458: Cloudflare's published ranges and our own edge's private ranges. A forwarded entry
# inside either is a proxy hop, never a client; a peer outside both is a direct connection.
_CF_NETS = (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22", "141.101.64.0/18",
    "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20", "197.234.240.0/22", "198.41.128.0/17",
    "162.158.0.0/15", "104.16.0.0/13", "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32",
    "2a06:98c0::/29", "2c0f:f248::/32",
)
_PRIVATE_NETS = (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16",
    "::1/128", "fc00::/7", "fe80::/10",
)
_PROXY_NETS = _CF_NETS + _PRIVATE_NETS
_IP_SHAPES = set()


def _ip_in_nets(ip: str, nets) -> bool:
    """True when the address parses and sits inside one of the networks. Never raises."""
    try:
        import ipaddress  # noqa: PLC0415
        a = ipaddress.ip_address(str(ip or "").strip())
    except Exception:  # noqa: BLE001 - an unparseable address is not inside anything
        return False
    for n in nets:
        try:
            if a in ipaddress.ip_network(n, strict=False):
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _cf_header(request) -> str:
    """Cloudflare's header, read for the log line only. It is never an identity (3.5.458)."""
    try:
        return str(request.headers.get("cf-connecting-ip") or "").strip()[:64]
    except Exception:  # noqa: BLE001
        return ""


def _ip_shape_note(peer: str, cf: str, xff_n: int, chosen: str) -> None:
    """One line per distinct header shape since boot, and never an address (3.5.458).

    The identity this resolver returns cannot be measured from outside the app, because the
    visitor identity the logs carry is the cookie's, not the address's. This prints the shape:
    is the peer one of ours, did Cloudflare's header arrive, how many forwarded entries, which
    one was used.
    """
    try:
        if len(_IP_SHAPES) >= 8:
            return
        key = (bool(peer) and _ip_in_nets(peer, _PRIVATE_NETS), bool(cf), int(xff_n or 0), chosen)
        if key in _IP_SHAPES:
            return
        _IP_SHAPES.add(key)
        logging.getLogger("omega.ip").info(
            "client ip shape peer_private=%s cf=%s xff_n=%d chosen=%s",
            key[0], key[1], key[2], key[3])
    except Exception:  # noqa: BLE001 - a diagnostic never breaks a request
        pass


'''

OLD_DOOR = '''def _door_client_ip(request) -> str:
    """The caller's address as the edge saw it, or the socket peer, and never a header the
    caller wrote. cf-connecting-ip is Cloudflare's own: a request that tries to set it gets a
    403 at the edge, so a value that arrives is the real one. With no Cloudflare header the
    socket peer is the only honest answer, and it is shared when a proxy sits in front - a
    shared bucket is a nuisance, a caller-written key is not a limit at all.
    """
    try:
        cf = str(request.headers.get("cf-connecting-ip") or "").strip()
        if cf:
            return cf[:64]
    except Exception:  # noqa: BLE001 - a broken header read is not a caller identity
        pass
    try:
        peer = str(getattr(getattr(request, "client", None), "host", "") or "").strip()
        return peer[:64] or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"
'''

NEW_DOOR = '''def _door_client_ip(request) -> str:
    """The caller's address, from a value the caller cannot write.

    3.5.458. cf-connecting-ip is never an identity: a direct hit on the origin presents the same
    private peer as our own edge does, so a header only Cloudflare is supposed to set proves
    nothing about who sent it. The rules are:

    - a peer that is public and not a known proxy is a direct connection: it is the client and
      every header is ignored;
    - otherwise the client is the rightmost x-forwarded-for entry that is not itself a proxy,
      with our private ranges and Cloudflare's published ranges both counted as proxy. That is
      the entry our own edge appended; anything the caller wrote sits to its left, unread.
    """
    peer = ""
    try:
        peer = str(getattr(getattr(request, "client", None), "host", "") or "").strip()
    except Exception:  # noqa: BLE001 - no peer is no identity, never a crash
        peer = ""
    cf = _cf_header(request)
    if peer and not _ip_in_nets(peer, _PROXY_NETS):
        _ip_shape_note(peer, cf, 0, "peer")
        return peer[:64]
    parts = []
    try:
        parts = [p.strip() for p in str(request.headers.get("x-forwarded-for") or "").split(",")
                 if p.strip()]
    except Exception:  # noqa: BLE001
        parts = []
    for p in reversed(parts):
        if _ip_in_nets(p, _PROXY_NETS):
            continue
        _ip_shape_note(peer, cf, len(parts), "xff")
        return p[:64]
    if parts:
        _ip_shape_note(peer, cf, len(parts), "xff_last")
        return parts[-1][:64]
    _ip_shape_note(peer, cf, 0, "peer_fallback")
    return peer[:64] or "unknown"
'''

OLD_CLIENT = '''def _client_ip(request) -> str:
    """The address a request really came from, behind Render's proxy."""
    try:
        ip = str(request.headers.get("cf-connecting-ip")
                 or request.headers.get("x-forwarded-for") or "")
        ip = ip.split(",")[0].strip()
        if not ip:
            ip = str(getattr(getattr(request, "client", None), "host", "") or "")
        return ip
    except Exception:  # noqa: BLE001 - an identity check never breaks a turn
        return ""
'''

NEW_CLIENT = '''def _client_ip(request) -> str:
    """The address a request really came from. 3.5.458: one resolver, and no header trust.

    This used to take the first x-forwarded-for entry, which is the one the caller writes.
    """
    try:
        ip = _door_client_ip(request)
        return "" if ip == "unknown" else ip
    except Exception:  # noqa: BLE001 - an identity check never breaks a turn
        return ""
'''

OLD_RL = '''    """The caller's address as the edge saw it.

    Cloudflare sets cf-connecting-ip and Render sets the last x-forwarded-for entry; the first
    entry is whatever the caller wrote, so it is never the key here.
    """
    try:
        cf = str(request.headers.get("cf-connecting-ip") or "").strip()
        if cf:
            return cf[:64]
        fwd = str(request.headers.get("x-forwarded-for") or "")
        parts = [p.strip() for p in fwd.split(",") if p.strip()]
        if parts:
            return parts[-1][:64]
        return str(getattr(request.client, "host", "") or "unknown")[:64]
    except Exception:  # noqa: BLE001
        return "unknown"
'''

NEW_RL = '''    """The caller's address as the edge saw it. 3.5.458: the same resolver as _client_ip.

    It used to believe any cf-connecting-ip that arrived, which a direct hit on the origin can
    write for itself.
    """
    try:
        return str(_client_ip(request) or "unknown")[:64]
    except Exception:  # noqa: BLE001
        return "unknown"
'''

OLD_CAP = '''        ip = str(request.headers.get("cf-connecting-ip")
                 or request.headers.get("x-forwarded-for") or "")
        ip = ip.split(",")[0].strip()
        if not ip:
            ip = str(getattr(getattr(request, "client", None), "host", "") or "")
'''

NEW_CAP = '''        ip = str(_client_ip(request) or "")
'''

OLD_DOOR2 = '''    _xff = str(request.headers.get("x-forwarded-for") or "").split(",")[-1].strip()
    ip = _xff or getattr(getattr(request, "client", None), "host", "") or "?"
'''

NEW_DOOR2 = '''    ip = _client_ip(request) or "?"
'''

EDITS = [
    ("door_client_ip", OLD_DOOR, NEW_DOOR, 1),
    ("client_ip", OLD_CLIENT, NEW_CLIENT, 1),
    ("rl_ip", OLD_RL, NEW_RL, 1),
    ("cap_cid", OLD_CAP, NEW_CAP, 1),
    ("spend_door", OLD_DOOR2, NEW_DOOR2, 1),
]


def main() -> int:
    src = open(PATH, encoding="utf-8").read()
    if "_ip_in_nets" in src:
        print("already applied: _ip_in_nets is present")
        return 2
    for name, old, new, want in EDITS:
        n = src.count(old)
        if n != want:
            print("anchor %s matched %d times, expected %d" % (name, n, want))
            return 1
        src = src.replace(old, new, want)
    anchor = "def _door_client_ip(request) -> str:"
    if src.count(anchor) != 1:
        print("anchor _door_client_ip matched %d times" % src.count(anchor))
        return 1
    src = src.replace(anchor, INSERT_BLOCK + anchor, 1)
    m = re.search(r'^VERSION = "3\.5\.[0-9]+"', src, re.M)
    if not m:
        print("no VERSION line")
        return 1
    src = src[:m.start()] + 'VERSION = "3.5.458"' + src[m.end():]
    import ast
    ast.parse(src)
    open(PATH, "w", encoding="utf-8").write(src)
    print("applied: 5 anchors, resolver block inserted, VERSION = 3.5.458")
    print("md5 %s bytes %d lines %d" % (hashlib.md5(src.encode("utf-8")).hexdigest(),
                                        len(src.encode("utf-8")), src.count("\n") + 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
