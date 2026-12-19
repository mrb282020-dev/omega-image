"""requirements.lock is the environment, not a wish list.

If these two drift apart, the next image is built from a list that does not describe what the
site actually runs, which is the exact failure this build change exists to end.
"""
import re
from importlib import metadata
from pathlib import Path

import conftest

LOCK = Path(conftest.APP_ROOT, "build-info", "requirements.lock")

# Installed by the test stage on top of the lock, plus the tools the base image ships.
DEV_ONLY = {"pytest", "pluggy", "iniconfig", "pygments", "pip", "setuptools", "wheel", "packaging"}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def _locked() -> dict:
    pins = {}
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        pins[_norm(name)] = version.strip()
    return pins


def _installed() -> dict:
    return {_norm(d.metadata["Name"]): d.version for d in metadata.distributions()
            if d.metadata["Name"]}


def test_the_lock_is_there():
    assert LOCK.is_file(), LOCK
    assert len(_locked()) > 40, len(_locked())


def test_every_pin_is_installed_at_that_version():
    installed = _installed()
    wrong = {name: (version, installed.get(name))
             for name, version in _locked().items() if installed.get(name) != version}
    assert not wrong, wrong


def test_nothing_is_installed_that_the_lock_does_not_name():
    extra = sorted(set(_installed()) - set(_locked()) - DEV_ONLY)
    assert not extra, extra
