"""3.5.740 (Main 03:53): two things December could not answer.

Where the outbound bytes went, and what happens to a conversation when the process dies in the
middle of it. The counter must attribute a call to a class without any call site changing, and
the memory window must write on five messages, on fifteen seconds, and on shutdown - while the
stored format stays exactly what it was, so nothing is migrated and nothing is lost.
"""
import json

import pytest

from omega import api


def test_counter_attributes_a_call_by_address():
    assert api._net_guess("https://api.github.com/repos/mreb/omega-jobs/contents/a.py") == "anim"
    assert api._net_guess("https://api.github.com/repos/x/y/contents/index.html") == "publish"
    # 3.5.746 (Main 05:15): inference is not publishing - same base URL, different spending.
    assert api._net_guess("https://api.cloudflare.com/client/v4/accounts/1/ai/run/x") == "infer"
    assert api._net_guess("https://ep-1.us-west-2.aws.neon.tech/sql") == "store"
    assert api._net_guess("https://generativelanguage.googleapis.com/v1/models") == "other"


def test_counter_adds_bytes_to_the_class_in_force():
    api._NET["minute"] = {}
    api._NET["total"] = {}
    with api._net_cls("uploads"):
        api._net_add(1000)
    api._net_add(50, "memory")
    minute, total = api._net_report()
    assert minute.get("uploads") == 1000
    assert minute.get("memory") == 50
    assert total.get("uploads") == 1000


def test_counter_resets_the_minute_and_keeps_the_total():
    api._NET["minute"] = {}
    api._NET["total"] = {}
    api._net_add(10, "publish")
    api._net_report()
    minute, total = api._net_report()          # nothing new in this minute
    assert minute == {}
    assert total.get("publish") == 10


def _fake_store(monkeypatch):
    writes = []

    def _fake_kv_set(key, value):
        writes.append((key, value))
        return True

    monkeypatch.setattr(api, "_kv_set", _fake_kv_set)
    monkeypatch.setattr(api, "_am_blob", lambda uid: json.dumps({"m": [[str(uid), "x", 1]], "n": []}))
    api._AM["pending"] = {}
    api._AM["last"] = {}
    api._AM["loaded"] = set()
    return writes


def test_five_messages_write_immediately(monkeypatch):
    writes = _fake_store(monkeypatch)
    api._AM["loaded"].add("u1")
    for _ in range(4):
        api._am_note_pending("u1")
    assert api._am_flush_due() == []          # under the threshold, inside the window
    api._am_note_pending("u1")
    assert api._am_flush_due() == ["u1"]      # the fifth message closes the window
    assert len(writes) == 1


def test_fifteen_seconds_write_without_a_fifth_message(monkeypatch):
    writes = _fake_store(monkeypatch)
    api._AM["loaded"].add("u2")
    rec = api._am_note_pending("u2")
    assert api._am_flush_due(now=rec["first"] + 5) == []
    assert api._am_flush_due(now=rec["first"] + 16) == ["u2"]
    assert len(writes) == 1


def test_shutdown_writes_every_pending_user(monkeypatch):
    writes = _fake_store(monkeypatch)
    api._AM["loaded"].update({"u3", "u4"})
    api._am_note_pending("u3")
    api._am_note_pending("u4")
    assert api._am_flush_all() == 2
    assert len(writes) == 2
    assert api._am_flush_all() == 0           # nothing pending, nothing written again


def test_the_stored_shape_is_unchanged(monkeypatch):
    """The reason this fix is safe: the blob is the same JSON it always was."""
    monkeypatch.setattr(api, "_am_local", lambda uid: ([[ "user", "hi", 5], ["assistant", "hello", 6]],
                                                     [["note", 7]]))
    blob = api._am_blob("u5")
    data = json.loads(blob)
    assert set(data) == {"m", "n"}
    assert data["m"] == [["user", "hi", 5], ["assistant", "hello", 6]]
    assert data["n"] == [["note", 7]]


def test_upload_caps_are_the_ones_main_set():
    assert api.FILE_MAX_BYTES == 5 * 1024 * 1024
    assert api.VOICE_MAX_BYTES == 3_670_016
    assert api._VISION_SEND_MAX == 1_500_000
