"""3.5.747: an open ask walks two legs in six seconds, not five legs in thirteen.

Main, 22 Dec 11:12 EET: «الموقع وقف» مش «الموقع بطيء». The normal paragraph turn is 1.5-2.7s and
does not change here. What changes is the tail: a first leg that times out or answers 429 used to
spend the walk's ten seconds, and the kilo leg could extend that to twelve more, so a visitor
waited up to thirteen seconds and the thread was cut with the answer still coming.

The legs below sleep for exactly the share they are given, so the elapsed time is the walk's own
arithmetic and not a number typed into a comment.
"""
import time

import omega.api as api


def _wire(monkeypatch, slept):
    legs = [("walkleg1", "http://example.invalid/1", 0, "k1", ["m1"]),
            ("walkleg2", "http://example.invalid/2", 0, "k2", ["m2"]),
            ("walkleg3", "http://example.invalid/3", 0, "k3", ["m3"])]
    monkeypatch.setattr(api, "_pool_entries", lambda: legs, raising=False)
    monkeypatch.setattr(api, "_model_charge", lambda *_a, **_k: True, raising=False)
    monkeypatch.setattr(api, "_pool_st",
                        lambda name, idx: {"down_until": 0, "dead_models": set(), "fail": 0}, raising=False)
    monkeypatch.setattr(api, "_pair_dead", lambda *_a, **_k: False, raising=False)
    monkeypatch.setattr(api, "_model_down", lambda *_a, **_k: 0, raising=False)
    monkeypatch.setattr(api, "_pair_note", lambda *_a, **_k: None, raising=False)
    monkeypatch.setattr(api, "_cool_model", lambda *_a, **_k: None, raising=False)
    monkeypatch.setattr(api, "_guard_err", lambda *_a, **_k: None, raising=False)
    monkeypatch.setattr(api, "_prov_note", lambda *_a, **_k: None, raising=False)
    monkeypatch.setattr(api, "_hstat_fail", lambda *_a, **_k: None, raising=False)

    def call(url, key, model, system, prompt, timeout, max_tokens, meta=None):
        slept.append((url.rsplit("/", 1)[-1], round(float(timeout), 2)))
        time.sleep(float(timeout))          # a leg that never answers
        raise TimeoutError("cut by our deadline")

    monkeypatch.setattr(api, "_pool_call", call, raising=False)


def _run(monkeypatch, open_ask):
    slept = []
    _wire(monkeypatch, slept)
    api._open_ask.set(open_ask)
    t0 = time.time()
    out = api._pool_answer("sys", "اكتب فقرة عن القاهرة", timeout=12.0, max_tokens=200)
    return time.time() - t0, slept, out


def test_an_open_ask_stops_after_two_legs_and_six_seconds(monkeypatch):
    elapsed, slept, out = _run(monkeypatch, True)
    assert out == ""
    assert len(slept) == 2, slept
    assert elapsed < 7.5, "the open walk took %.1fs" % elapsed


def test_a_fact_ask_still_walks_the_whole_pool(monkeypatch):
    elapsed, slept, out = _run(monkeypatch, False)
    assert out == ""
    assert len(slept) == 3, slept
    assert elapsed > 6.5, "the fact walk was cut early at %.1fs" % elapsed
