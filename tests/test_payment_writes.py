"""3.5.747: a request to WRITE about money is not a request to pay.

Measured on live 3.5.746, 1 Jan 05:50 EET: «اكتب رسالة قصيرة لعميل يتأخر في الدفع» came back
«السعر لسه ما اتفقناش عليه...» in 0.22s. The keyword gate saw «الدفع» and treated a drafting
request as a payment question. The product already knows the difference.
"""
import pytest

import omega.api as api

WRITING = [
    "اكتب رسالة قصيرة لعميل يتأخر في الدفع",
    "اكتب ايميل مطالبة بالدفع",
    "صيغلي بوست عن طريقة الدفع",
    "اكتبلي مقال عن التحويل البنكي",
]

PAYING = [
    "طريقة الدفع إيه؟",
    "رقم التحويل كام؟",
    "فودافون كاش؟",
]

# The keyword gate and the route pattern are two doors. «أبعت الفلوس فين؟» carries no keyword
# («دفع»/«تحويل») so the keyword gate does not apply, and the route pattern answers it. Both
# behaviours are correct; the test says which door answers which question.
ROUTE_ONLY = ["أبعت الفلوس فين؟", "فين أحول؟"]


@pytest.mark.parametrize("q", WRITING)
def test_a_writing_request_is_not_a_payment_question(q):
    assert api._is_write_request(q) is True, q
    assert api._payment_gate_applies(q) is False, q
    assert api._pay_route_answer(q, []) == "", q


@pytest.mark.parametrize("q", PAYING)
def test_a_payment_question_still_is_one(q):
    assert api._payment_gate_applies(q) is True, q
    assert api._pay_route_answer(q, []) == api._PAY_NOT_AGREED_LINE, q


@pytest.mark.parametrize("q", ROUTE_ONLY)
def test_the_route_pattern_answers_what_the_keyword_gate_does_not(q):
    assert api._pay_route_answer(q, []) == api._PAY_NOT_AGREED_LINE, q
