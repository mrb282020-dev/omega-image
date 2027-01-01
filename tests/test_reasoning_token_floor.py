"""A reasoning model gets room to think, from one table.

Measured 1 Jan 2027 (Main 12:08 EET): openai/gpt-oss-20b at a 320-token cap answered 200 with an
empty content; the same leg at 2048 answered 200 in 1.99s with 4169 characters. An empty 200 is a
failure that every counter reads as a working leg - the same shape as the browser read cap that
was smaller than the read it measured.
"""
import inspect

import conftest  # noqa: F401

import omega.api as api


def test_the_floor_is_a_table_not_a_number_in_two_places():
    assert api._REASONING_MIN_TOKENS["openai/gpt-oss-20b"] >= 2048


def test_a_reasoning_model_is_raised_to_its_floor():
    assert api._cap_for("openai/gpt-oss-20b", 320) == 2048
    assert api._cap_for("glm-4.5-flash", 320) == 2048


def test_a_model_without_a_floor_keeps_the_caller_budget():
    assert api._cap_for("openai/gpt-oss-120b", 320) == 320
    assert api._cap_for("qwen/qwen3.8-27b", 500) == 500


def test_the_floor_never_lowers_a_budget():
    assert api._cap_for("openai/gpt-oss-20b", 4096) == 4096


def test_both_call_sites_read_the_table():
    for fn in (api._groq_only, api._pool_call):
        src = inspect.getsource(fn)
        assert "_cap_for(" in src, fn.__name__
        assert '"max_tokens": max_tokens' not in src, fn.__name__


def test_the_reasoning_effort_is_still_sent_for_gpt_oss():
    assert api._reasoning_low("openai/gpt-oss-20b") == {"reasoning_effort": "low"}
    assert api._reasoning_low("openai/gpt-oss-120b") == {"reasoning_effort": "low"}
    assert api._reasoning_low("gemini-3.5-flash-lite") == {}
