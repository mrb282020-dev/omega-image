"""3.5.714: the two approved English sentences, built here, not translated."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def test_latin_entity_is_an_english_ask():
    assert api._is_en_ent("canada") is True
    assert api._is_en_ent("the alchemist") is True


def test_arabic_entity_is_not():
    assert api._is_en_ent("كندا") is False
    assert api._is_en_ent("") is False


def test_english_entity_is_a_plain_title():
    assert api._en_ent("canada") == "Canada"
    assert api._en_ent("the alchemist") == "Alchemist"
    assert api._en_ent("«the days»") == "Days"
