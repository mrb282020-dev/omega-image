"""Redaction core.

Design rule, enforced by construction rather than by discipline:

  * the raw matched value exists only as a local variable inside
    leakwatch.detect_line();
  * the only thing that leaves that function is a Finding, and Finding has
    no field that can hold a value;
  * the only trace kept is an HMAC fingerprint under a per-install random
    salt, which is used to tell two findings apart and cannot be reversed
    without the salt, and which is never written to the report;
  * nothing in this program can send a value anywhere, because no function
    outside detect_line() ever holds one.

If you are about to add a "show the key" option, don't.
"""
import hashlib
import hmac
import secrets
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Finding:
    """Everything known about a hit. Deliberately cannot hold a secret value."""

    repo: str
    path: str
    line: int
    kind: str
    label: str
    fingerprint: str      # HMAC-SHA256(kind||value)[:12], salted locally
    value_len: int        # length only, never the characters
    live_at_head: bool
    commit: str           # commit that introduced it
    commit_date: str      # ISO date of that commit
    last_commit: str = ""
    last_commit_date: str = ""

    # No __str__ that could carry a value: there is none to carry.
    def masked(self) -> str:
        return "%s · %d chars" % (self.label, self.value_len)


class Redactor:
    """Salted, one-way fingerprinting."""

    def __init__(self, salt: bytes):
        if len(salt) < 16:
            raise ValueError("salt too short")
        self._salt = salt

    def fingerprint(self, kind: str, value: str) -> str:
        mac = hmac.new(self._salt, (kind + "\x00" + value).encode("utf-8"), hashlib.sha256)
        return mac.hexdigest()[:12]


def new_salt() -> bytes:
    return secrets.token_bytes(32)


def assert_absent(haystack: str, needle: str, where: str) -> None:
    """Self-check used by the test suite: the value must not appear anywhere."""
    if needle and needle in haystack:
        raise AssertionError("secret value leaked into %s" % where)
