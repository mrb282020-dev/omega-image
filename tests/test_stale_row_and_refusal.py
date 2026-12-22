"""3.5.713: the figure has to belong to now, and a give-up has to read as a refusal."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def test_old_year_title_is_stale():
    assert api._row_year_is_stale("أسعار الغاز الطبيعي في مصر 2006", "", 2026) == "old_year_title"


def test_old_year_lead_is_stale():
    lead = "شهدت أسعار الطاقة في مصر عام 2006 تغيرا كبيرا، حيث بلغ سعر الغاز 0.45 جنيه."
    assert api._row_year_is_stale("الطاقة في مصر", lead, 2026) == "old_year_lead"


def test_current_year_row_passes():
    assert api._row_year_is_stale("أسعار البنزين في مصر اليوم 2026", "سعر بنزين 92 اليوم 17.75 جنيه", 2026) == ""


def test_yearless_row_passes():
    assert api._row_year_is_stale("أسعار البنزين في مصر", "سعر بنزين 92 اليوم 17.75 جنيه", 2026) == ""


def test_row_carrying_this_year_and_an_old_one_passes():
    # a history page that also states the current price is not stale
    assert api._row_year_is_stale("أسعار البنزين 2026", "قارن بـ2006 ثم سعر اليوم 17.75", 2026) == ""


def test_gave_up_line_is_a_whole_refusal():
    line = api._GAVE_UP_LINE.strip()
    assert "مش هخمّن" in line
    assert line.endswith((".", "؟", "!"))
    assert line != api._UNSOURCED_REFUSAL  # the two must stay tellable apart


def test_fact_answer_is_recognised_as_sourced():
    assert api._fact_sourced_answer("عاصمة كندا هي أوتاوا، حسب ويكي بيانات.") is True
    assert api._fact_sourced_answer("أوتاوا. من معرفتي") is False
