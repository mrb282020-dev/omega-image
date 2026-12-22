"""3.5.716: two visitors never read the same history key.

The first of the two automated-test items Main asked for (22 Dec 08:03 EET): concurrent users,
does context leak between them. The key decides it, so the key is what is tested here; the live
suite checks the same thing through the real HTTP path with two cookie jars.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def test_two_visitors_get_two_keys():
    a = api._hist_key("v:aaa", "")
    b = api._hist_key("v:bbb", "")
    assert a != b


def test_a_returning_visitor_keeps_their_key():
    assert api._hist_key("v:aaa", "s1") == api._hist_key("v:aaa", "s2")


def test_no_identity_and_no_session_never_shares():
    one = api._hist_key("", "")
    two = api._hist_key("", "")
    assert one != two


def test_no_identity_with_a_session_is_scoped_to_it():
    assert api._hist_key("", "s1") != api._hist_key("", "s2")


def test_an_empty_identity_never_equals_a_named_one():
    assert api._hist_key("", "s1") != api._hist_key("v:aaa", "s1")
