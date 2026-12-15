#!/usr/bin/env python3
"""Pass 38 (recut 2): the gate stops floating in a frame, and this time the CSS lands.

v1 was measured on the real served pages and did not work. It inserted the mobile block just
before the base `.card{...border-radius:24px...}` rule in the same stylesheet, so that later rule
won on equal specificity and the gate kept its 24px radius, its 40px shadow and its base padding.
At 390 the card went full-bleed in size with its rounded corners sitting at the screen edge over
black wedges: worse than the panel it was meant to replace. The quoted-copy entry had a second
fault, no @media wrapper, so it would have flattened the desktop shell too.

Recut: the block is inserted after the sheet's own `.card` and `.card::before` rules (anchored on
the @keyframes line that follows them in all three gate sheets), the selectors are qualified as
`.stage .card` so a later equal-specificity rule cannot win either, and the quoted copy is wrapped
in the same max-width:560px query as the other two.

What it does on screens up to 560px: no stage padding, no radius, no shadow, no rim, the card
filling the viewport with its content centred. Internals do not move: same order, same padding
scale, same type. Desktop keeps the centred card exactly as it is.

Idempotent: a rerun prints skip for all three entries. Refuses a tree that still carries v1.

    python3 38-gate-full-bleed.py path/to/api.py
"""
import sys

KEY = '@keyframes fadeRise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}'

CSS = """.stage{padding:0}
.card,.stage .card{border-radius:0;box-shadow:none;min-height:100vh;min-height:100dvh;
  padding:34px 22px 26px;display:flex;flex-direction:column;justify-content:center}
.card::before,.stage .card::before{display:none}"""

RAW_BLOCK = ('@media (max-width:560px){/* 3.5.449-gate-full-bleed: a gate is the page, not a panel on one. */\n'
             + CSS + '}')

Q = '    "%s"\n'
QUOTED_BLOCK = (Q % '@media (max-width:560px){'
                + Q % '/* 3.5.449-gate-full-bleed: a gate is the page, not a panel on one. */'
                + Q % '.stage{padding:0}'
                + Q % '.card,.stage .card{border-radius:0;box-shadow:none;min-height:100vh;min-height:100dvh;'
                + Q % 'padding:34px 22px 26px;display:flex;flex-direction:column;justify-content:center}'
                + Q % '.card::before,.stage .card::before{display:none}'
                + Q % '}')

# raw sheets: newline before the keyframes line, so the quoted copy (which has a quote there) is excluded
E1_OLD = '\n' + KEY + '\n'
E1_NEW = '\n' + RAW_BLOCK + '\n' + KEY + '\n'

E2_OLD = '    "' + KEY + '"'
E2_NEW = QUOTED_BLOCK + E2_OLD

ENTRIES = [('gate full bleed', E1_OLD, E1_NEW, 2),
           ('gate full bleed (quoted)', E2_OLD, E2_NEW, 1)]

MARKER = '3.5.449-gate-full-bleed'
V1_MARKER = '3.5.440-gate-full-bleed'


def main(path):
    src = open(path, encoding='utf-8').read()
    if V1_MARKER in src:
        print('REFUSE this tree carries v1 of this pass; re-cut from the clean served file')
        return 2
    plan = []
    for name, old, new, expected in ENTRIES:
        if new in src:
            print('skip   %-26s already applied' % name)
            continue
        n = src.count(old)
        if n != expected:
            print('REFUSE %-26s anchor matched %d times, expected %d' % (name, n, expected))
            return 2
        plan.append((name, old, new, n))
    changed = 0
    for name, old, new, n in plan:
        src = src.replace(old, new)
        changed += n
        print('apply  %-26s %d anchor(s)' % (name, n))
    if not changed:
        print('nothing to do: every entry is already applied')
        return 0
    if src.count(MARKER) != 3:
        print('REFUSE marker count %d, expected 3' % src.count(MARKER))
        return 2
    open(path, 'w', encoding='utf-8').write(src)
    print('written: %s' % path)
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
