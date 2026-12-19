"""What a signed-out visitor gets.

The English privacy policy and terms are the two documents a store reviewer is required to
read, and until 3.5.555 both of them answered 302 to /login for anyone not signed in. These
tests hold that open, and hold the rest of the gate shut at the same time.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
import pytest
from starlette.testclient import TestClient

import omega.api as api


@pytest.fixture()
def client():
    # No cookie jar carried in from another test, and no automatic redirect following: the
    # difference between "served the page" and "bounced me to login" is the thing under test.
    return TestClient(api.app, follow_redirects=False)


@pytest.mark.parametrize("path", ["/", "/privacy", "/terms", "/privacy/en", "/terms/en", "/health"])
def test_a_signed_out_visitor_is_served_the_page(client, path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code, r.headers.get("location"))
    assert "location" not in {k.lower() for k in r.headers.keys()}, (path, r.headers.get("location"))


def test_ready_answers_a_signed_out_caller_instead_of_bouncing_them(client):
    # 503 is the right answer here: with no DATABASE_URL the app is honest that it cannot take
    # traffic. What it must not do is redirect a probe to the login page.
    r = client.get("/ready")
    assert r.status_code in (200, 503), r.status_code
    assert "location" not in {k.lower() for k in r.headers.keys()}


@pytest.mark.parametrize(
    "path,marker",
    [
        ("/privacy/en", "Privacy Policy - OMEGA AI"),
        ("/terms/en", "Terms of Service - OMEGA AI"),
        ("/privacy", "الخصوصية"),
        ("/terms", "الشروط"),
    ],
)
def test_the_document_is_the_document(client, path, marker):
    body = client.get(path).text
    assert marker in body, (path, marker)
    assert 'lang="en"' in body or 'lang="ar"' in body


def test_the_english_pages_are_english(client):
    for path in ("/privacy/en", "/terms/en"):
        assert 'lang="en"' in client.get(path).text, path


def test_the_login_gate_is_still_shut_on_a_private_page(client):
    # The control: /vault is declared "session" and must not be served to a signed-out visitor.
    # Two answers are correct - a redirect to /login when the sign-in config is present, and a
    # fail-closed 503 when it is not, which is the case with no GOOGLE_CLIENT_ID. A 200 is not.
    r = client.get("/vault")
    assert r.status_code in (302, 503), r.status_code
    if r.status_code == 302:
        assert "/login" in (r.headers.get("location") or ""), r.headers.get("location")
