"""3.5.753: the product never tells a customer that a priced service is free.

Measured live 1 Jan 10:02 EET on 3.5.752, 4 of 8 replies carried «مجانًا على أي خطة» about
services that are priced or sit inside a paid plan: «تصميم اللوجوهات ... متاحة مجانًا على أي خط
خطة» while the logo is a 300 EGP row, and «وصف المنتجات ... متاحة مجانًا» while a product
description is inside Pro/Business. A wrong number with a confident sentence is worse than the
internal report we removed an hour earlier: it is a price, and the customer acts on it.

The pricing model itself is undecided (open queue item 11: four models in the product at once), so
the safe move in all four is the same - **stop confirming free**. Nothing here changes a price or a
description; it removes a claim.

Two rules, both binary:
1. A service name never appears beside a free claim.
2. The Free plan may be named as «المجاني» (definite, a tier). The indefinite «مجاني/مجانية/مجانًا»
   beside a service word is a claim about the service, and that is what fails.
"""
import ast
import pathlib

import conftest  # noqa: F401 - puts the app tree on sys.path

import omega.api as api

SERVICES = ("لوجو", "غلاف", "مقال", "سيرة ذاتية", "CV", "بوست", "ترجمة", "وصف منتج",
            "مراجعة لغوية", "فيديو", "باكج", "موقع", "بوت")
FREE_CLAIM = ("مجاني", "مجانية", "مجانًا", "مجانا", "free")
# The Free plan, named as a tier. Its presence in a string is what makes a free word legitimate.
TIER = ("المجاني", "الخطة المجانية", "the Free plan", "Free plan")
# 3.5.761 (Omar 9 Dec, confirmed by Main 1 Jan 12:00 EET): these four ARE free. The test keeps
# catching a free claim on anything else, which is the defect it was written for.
FREE_OK = ("غلاف", "مقال", "سيرة ذاتية", "cv", "بوست")


def _strings():
    root = pathlib.Path(api.__file__).resolve().parent
    for path in sorted(root.glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - an unparsable file is another test's problem
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield path.name, node.lineno, node.value


def test_no_service_is_described_as_free():
    """Line by line, because a claim is a sentence. A 40 KB page that names a plan «مجاني» in one
    place and a service in another is not a claim about that service, and testing the whole page as
    one string turns the rule into noise."""
    offenders = []
    for name, line, text in _strings():
        for part in str(text).splitlines() or [""]:
            low = part.lower()
            if not any(s.lower() in low for s in SERVICES):
                continue
            if not any(f.lower() in low for f in FREE_CLAIM):
                continue
            if any(t.lower() in low for t in TIER):
                continue          # a tier mention, not a claim about a service
            _named = [s for s in SERVICES if s.lower() in low]
            if _named and all(s.lower() in FREE_OK for s in _named):
                continue          # one of the four the owner made free
            if "عينة" in part:
                continue          # the free sample is a promise, not a claim about a service
            if "ممنوع" in part:
                continue          # a rule forbidding the claim is not the claim
            offenders.append((name, line, part.strip()[:140]))
    assert not offenders, offenders


def test_the_catalogue_makes_no_free_claim_outside_the_four():
    for row in api.SERVICE_CATALOG:
        text = " ".join(str(row.get(k) or "") for k in ("name", "price_text", "line"))
        low = text.lower()
        if any(f.lower() in low for f in FREE_CLAIM):
            # 3.5.761: the four the owner made free are allowed to say so.
            if str(row.get("name") or "").lower() in FREE_OK:
                continue
            assert any(t.lower() in low for t in TIER), text
