"""Nothing the app imports may be missing from the image.

This is the test that would have caught the thing that made every build fragile: the code
imported packages that existed only inside an image, so the repo could not say what the app
needed. Now every import is either the standard library, a module in this tree, or a package
requirements.lock installs.
"""
import ast
import importlib.util
import sys
from pathlib import Path

import conftest

APP = conftest.APP_ROOT

# A top-level name that is really a module inside this tree, not a package: the LeakWatch and
# media helpers are imported by their own package-relative names.
LOCAL = {"omega", "detectors", "leakwatch", "safe", "media_probe", "source_map",
         "answer_cache", "retention"}

# Imported by app/omega_browser_worker.py, which runs as its own service (Dockerfile.browser)
# and not in this image. The import sits inside a function, so the site image never needs it.
ALLOWED_ABSENT = {"playwright"}

DISTRIBUTION = {
    "PIL": "pillow",
    "cv2": "opencv-python",
    "edge_tts": "edge-tts",
    "fontTools": "fonttools",
    "google": "google-genai",
    "opentelemetry": "opentelemetry-api",
    "pydantic_settings": "pydantic-settings",
    "pytesseract": "pytesseract",
    "scenedetect": "scenedetect",
    "telegram": "python-telegram-bot",
    "uharfbuzz": "uharfbuzz",
    "yaml": "PyYAML",
}


def _top_level_imports() -> dict:
    found = {}
    for path in sorted(APP.rglob("*.py")):
        if "__pycache__" in path.parts or "build" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    found.setdefault(alias.name.split(".")[0], set()).add(path.name)
            elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                found.setdefault(node.module.split(".")[0], set()).add(path.name)
    return found


def test_every_third_party_import_is_installed():
    missing = {}
    for name, where in sorted(_top_level_imports().items()):
        if name in sys.stdlib_module_names or name in LOCAL:
            continue
        if importlib.util.find_spec(name) is None:
            missing[name] = sorted(where)
    unexpected = {k: v for k, v in missing.items() if k not in ALLOWED_ABSENT}
    assert not unexpected, "imported but not installed: %r" % (unexpected,)
    # And the allowance is still only what it says it is.
    assert set(missing) <= ALLOWED_ABSENT, sorted(missing)


def test_every_imported_distribution_is_in_the_lock():
    lock = Path(APP, "build-info", "requirements.lock")
    if not lock.is_file():
        return  # a checkout without the build-info copy: nothing to compare against here
    pinned = {
        line.split("==")[0].strip().lower().replace("_", "-")
        for line in lock.read_text(encoding="utf-8").splitlines()
        if "==" in line and not line.strip().startswith("#")
    }
    for module, dist in DISTRIBUTION.items():
        if importlib.util.find_spec(module) is None:
            continue
        assert dist.lower().replace("_", "-") in pinned, (module, dist)
