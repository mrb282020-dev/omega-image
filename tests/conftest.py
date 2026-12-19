"""Locate the application tree and put it on sys.path.

The suite runs in two places and has to work in both without a setting:
  - inside the image, where the app is /app and the tests are /app/tests;
  - in a checkout, where the app is app/ next to tests/.
"""
import sys
from pathlib import Path


def _app_root() -> Path:
    here = Path(__file__).resolve()
    for cand in (here.parent.parent, here.parent.parent / "app"):
        if (cand / "omega" / "api.py").is_file():
            return cand
    raise RuntimeError("no omega/api.py next to the tests; cannot find the app tree")


APP_ROOT = _app_root()
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))
