"""3.5.719: the contact form the QE scan flagged (P15/P16), and the check behind it."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import omega.api as api


def test_every_input_has_a_type_and_a_name():
    html = api._SUPPORT_FORM
    assert html, "the contact page is not a string"
    for _id in ("supn", "supc", "supm"):
        assert 'id="%s"' % _id in html
    assert 'type="text"' in html
    assert 'name="contact"' in html and 'name="message"' in html


def test_every_field_has_a_label_or_an_aria_label():
    html = api._SUPPORT_FORM
    for label in ('for="supn"', 'for="supc"', 'for="supm"',
                  'aria-label="اسمك (اختياري)"', 'aria-label="رسالتك"'):
        assert label in html, label


def test_autocomplete_is_set():
    html = api._SUPPORT_FORM
    assert 'autocomplete="name"' in html and 'autocomplete="email"' in html


def test_the_message_is_required_in_the_markup_too():
    html = api._SUPPORT_FORM
    assert 'id="supm"' in html
    assert "required" in html.split('id="supm"')[1][:200]


def test_a_good_email_or_phone_passes():
    assert api._support_contact_ok("omar@example.com") is True
    assert api._support_contact_ok("+20 100 123 4567") is True


def test_an_empty_contact_passes_because_it_is_optional():
    assert api._support_contact_ok("") is True


def test_a_malformed_contact_is_refused_with_a_sentence():
    assert api._support_contact_ok("not an email") is False
    assert api._support_contact_ok("12345") is False
    assert "اكتب إيميل صحيح" in api._SUP_BAD_CONTACT
