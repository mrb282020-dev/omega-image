"""3.5.746 (Main 05:15): the outbound counter has to name the right spender.

Cloudflare AI runs on the same /client/v4 base as the publishing API, so inference was counted as
"publish" - the publishing number inflated, the inference number invisible. And nothing counted the
bytes we SERVE, which is the half that stopped the workspace in December.
"""
import conftest  # noqa: F401 - puts the app tree on sys.path
from omega import api


def test_inference_is_not_publishing():
    assert api._net_guess("https://api.cloudflare.com/client/v4/accounts/abc/ai/run/@cf/meta/llama") == "infer"
    assert api._net_guess("https://api.cloudflare.com/client/v4/accounts/abc/ai/models/search") == "infer"


def test_publishing_is_still_publishing():
    assert api._net_guess("https://api.cloudflare.com/client/v4/accounts/abc/workers/scripts") == "publish"
    assert api._net_guess("https://api.github.com/repos/o/r/contents/site/index.html") == "publish"


def test_the_other_classes_hold():
    assert api._net_guess("https://ep-x-pooler.c-4.us-west-2.aws.neon.tech/sql") == "store"
    assert api._net_guess("https://omega-jobs.onrender.com/run") == "anim"
    assert api._net_guess("https://api.openai.com/v1/chat/completions") == "other"


def test_serving_has_its_own_class():
    assert "serve" in api._NET_CLASSES
    assert "infer" in api._NET_CLASSES


def test_the_serve_meter_counts_a_real_response():
    """Not "is the middleware registered" but "does a served byte land in the serve class"."""
    from starlette.testclient import TestClient
    api._NET["minute"] = {}
    api._NET["total"] = {}
    r = TestClient(api.app).get("/robots.txt")
    assert r.status_code == 200
    assert api._NET["total"].get("serve", 0) >= len(r.content) > 0
