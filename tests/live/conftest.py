"""Fixtures for the live suite: it runs only when OMEGA_LIVE names the service."""
import http.cookiejar, json, os, time, urllib.error, urllib.request
import pytest

LIVE = os.environ.get("OMEGA_LIVE", "").rstrip("/")
PACE = float(os.environ.get("OMEGA_LIVE_PACE", "2.0"))


def pytest_collection_modifyitems(config, items):
    if LIVE:
        return
    skip = pytest.mark.skip(reason="set OMEGA_LIVE=https://host to run the live suite")
    for item in items:
        if "live" in item.keywords or "/live/" in str(item.fspath):
            item.add_marker(skip)


class Client:
    """One visitor: its own cookie jar, so the session is its own."""

    def __init__(self, base):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def ask(self, q, timeout=95, tries=3):
        """One question. The service rate-limits per IP (429), so a suite paces itself and
        retries rather than failing the build on a window that closes under it."""
        body = json.dumps({"message": q}).encode()
        for attempt in range(tries):
            req = urllib.request.Request(self.base + "/api/webchat", data=body, headers={
                "content-type": "application/json", "origin": self.base,
                "user-agent": "omega-tests/1"})
            try:
                with self.opener.open(req, timeout=timeout) as r:
                    d = json.loads(r.read().decode("utf-8", "replace") or "{}")
                time.sleep(PACE)
                return str(d.get("answer") or ""), [
                    x.get("url") or "" for x in (d.get("sources") or [])]
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    raise
                if attempt == tries - 1:
                    # The service allows 40 /api/webchat requests per address per hour
                    # (api.py `_RL_RULES`). Past that, no pause inside the run helps: the
                    # window has to close. Skipping says that plainly; failing would report
                    # a build problem that does not exist.
                    pytest.skip("rate limited: 40 /api/webchat requests per address per hour; "
                                "retry after %ss" % (e.headers.get("Retry-After") or "?"))
                wait = float(e.headers.get("Retry-After") or 10 * (2 ** attempt))
                time.sleep(min(wait, 60))

    def version(self):
        with self.opener.open(self.base + "/health", timeout=30) as r:
            return json.loads(r.read().decode()).get("version")


@pytest.fixture(scope="session")
def base():
    return LIVE


@pytest.fixture()
def client(base):
    return Client(base)
