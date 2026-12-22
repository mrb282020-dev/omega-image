"""3.5.723: a multi-valued property answers with the value that is true now."""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def _claims(*items):
    out = []
    for _id, rank, start, end in items:
        c = {"rank": rank, "mainsnak": {"datavalue": {"value": {"id": _id}}}, "qualifiers": {}}
        if start:
            c["qualifiers"]["P580"] = [{"datavalue": {"value": {"time": start}}}]
        if end:
            c["qualifiers"]["P582"] = [{"datavalue": {"value": {"time": end}}}]
        out.append(c)
    return {"claims": {"P36": out}}


def test_a_historical_capital_is_not_the_answer(monkeypatch):
    # Japan's shape: a palace that ended, then Tokyo which has not
    payload = _claims(("Q1129409", "normal", "+0740-01-01T00:00:00Z", "+0740-12-31T00:00:00Z"),
                      ("Q1490", "normal", "", ""))
    monkeypatch.setattr(api, "_http_text", lambda *a, **k: json.dumps(payload))
    assert api._wikidata_current("Q17", "P36") == ["Q1490"]


def test_the_latest_start_wins_when_nothing_ended(monkeypatch):
    payload = _claims(("Q1", "normal", "+1800-01-01T00:00:00Z", ""),
                      ("Q2", "normal", "+1900-01-01T00:00:00Z", ""))
    monkeypatch.setattr(api, "_http_text", lambda *a, **k: json.dumps(payload))
    assert api._wikidata_current("Q9", "P36")[0] == "Q2"


def test_a_preferred_rank_beats_a_later_start(monkeypatch):
    payload = _claims(("Q1", "normal", "+2000-01-01T00:00:00Z", ""),
                      ("Q2", "preferred", "+1900-01-01T00:00:00Z", ""))
    monkeypatch.setattr(api, "_http_text", lambda *a, **k: json.dumps(payload))
    assert api._wikidata_current("Q9", "P36")[0] == "Q2"


def test_everything_ended_means_no_answer(monkeypatch):
    payload = _claims(("Q1", "normal", "+1800-01-01T00:00:00Z", "+1850-01-01T00:00:00Z"))
    monkeypatch.setattr(api, "_http_text", lambda *a, **k: json.dumps(payload))
    assert api._wikidata_current("Q9", "P36") == []


def test_the_contact_form_carries_no_double_percent():
    # 22 Dec: the page rendered 195px wide because the CSS said width:100%%
    assert "%%" not in api._SUPPORT_FORM
    assert "width:100%" in api._SUPPORT_FORM
