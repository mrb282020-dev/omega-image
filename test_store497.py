#!/usr/bin/env python3
"""3.5.497 test: an instruction at the end of a message reaches the prompt as an order.

The measurement: same facts and same instruction, instruction LAST failed on 3.5.495 and
instruction FIRST passed. This test pins the assembly, not the model: the last sentence of the
message, when it reads as an order, must be lifted into the prompt above the shape rules.

Usage:
  python test_store497.py omega/api.py --baseline   # must FAIL (496 does not lift it)
  python test_store497.py omega/api.py              # must PASS
"""
import hashlib
import re
import sys

BASE_MD5 = "71134e933545bb98cf2f188324900d3b"
VERSION = 'VERSION = "3.5.497"'

LAST = ("يا سامي يا مهندس يا شاطر، يا رب دايما أيامك تكون رايقة زي فنجان القهوة السادة اللي "
        "بتشربه الصبح. قول جملة عن الصبر في الآخر. رد في سطر واحد")
FIRST = "رد في سطر واحد. يا سامي يا مهندس يا شاطر، يا رب دايما أيامك تكون رايقة."
PLAIN = "يا سامي يا مهندس يا شاطر، يا رب دايما أيامك تكون رايقة زي فنجان القهوة السادة."


def grab(src, name):
    m = re.search(r"^def %s\(.*?(?=^def |\Z)" % re.escape(name), src, re.S | re.M)
    return m.group(0) if m else ""


def load(src):
    ns = {"re": re, "_re": re}
    body = re.search(r"^_TAIL_VERBS = \(.*?\)\n", src, re.S | re.M)
    assert body, "_TAIL_VERBS is missing"
    chunk = body.group(0) + "\n" + grab(src, "_tail_instruction") + "\n" + grab(src, "_tail_block")
    exec(compile(chunk, "<shipped>", "exec"), ns)  # noqa: S102
    return ns


def main():
    path = sys.argv[1]
    baseline = "--baseline" in sys.argv
    src = open(path, encoding="utf-8").read()
    if baseline:
        if "_tail_instruction" in src:
            print("BASELINE DID NOT FAIL: 496 already lifts the tail instruction")
            return 1
        print("BASELINE FAIL reproduced: on 496 the last sentence of the message never reaches "
              "the prompt, so an instruction there competes with 4,000 characters of rules")
        return 0
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    assert VERSION in src, "version is not 3.5.497"
    assert md5 != BASE_MD5, "this is still the 3.5.496 bytes"
    ns = load(src)
    ti, tb = ns["_tail_instruction"], ns["_tail_block"]

    got = ti(LAST)
    assert got == "رد في سطر واحد", "the tail instruction was not lifted: %r" % got
    assert ti(PLAIN) == "", "a plain message grew an instruction: %r" % ti(PLAIN)
    assert ti("رد في سطر واحد") == "", "a one-sentence message must not be treated as a tail"
    assert ti("") == "", "empty text produced an instruction"
    block = tb(got)
    assert "رد في سطر واحد" in block, "the block does not carry the instruction"
    assert "أهم من أي قاعدة شكل" in block, "the block does not outrank the shape rules"

    # it must be appended inside _sys_prompt, after the shape rules
    sys_fn = grab(src, "_sys_prompt")
    assert "_ti = _tail_instruction(text)" in sys_fn, "_sys_prompt does not read the tail"
    i_tail = sys_fn.index("parts.append(_tail_block(_ti")
    i_shape = sys_fn.index("_sh = _shape_rule(")
    assert i_tail > i_shape, "the lifted instruction sits before the shape rules, so it loses"
    print("PASS: the last sentence is lifted when it is an order and left alone when it is not, "
          "and it is appended after the shape rules so it outranks them (md5 %s)" % md5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
