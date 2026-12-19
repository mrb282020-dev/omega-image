"""The app has to import, and it has to agree with itself about which version it is."""
import re

import conftest  # noqa: F401 - puts the app tree on sys.path
import omega.api as api


def test_version_is_a_three_part_version():
    assert re.fullmatch(r"3\.\d+\.\d+", api.VERSION), api.VERSION


def test_the_module_exposes_a_servable_app():
    assert api.app is not None
    # 276 routes declared at 3.5.557. A floor rather than an equality, so adding a route does
    # not need this line edited, but a table that collapses to nothing does fail here.
    assert len(api._ROUTE_DECL) >= 250, len(api._ROUTE_DECL)


def test_health_reports_the_version_this_module_carries():
    from starlette.testclient import TestClient

    body = TestClient(api.app).get("/health").json()
    assert body["version"] == api.VERSION, body.get("version")
    # "starting" is the honest answer for the first seconds after boot, and it is what this
    # test sees: the process has imported and is serving before its warmup has finished.
    assert body["status"] in ("ok", "degraded", "starting"), body.get("status")
