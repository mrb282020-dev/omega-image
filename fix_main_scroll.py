#!/usr/bin/env python3
"""3.5.360 fix: the chat column lost its height containment.

On the live build `main.main` has no layout rules, so it is a plain block: its height is
the sum of header + thread + composer (846px on a 600px viewport). Consequences:
  - .thread never scrolls (clientHeight == scrollHeight), because nothing constrains it;
  - .app is height:100dvh with overflow:hidden, so it clips the overflow;
  - the app's own "scroll to newest" code scrolls .app instead (scrollTop 246), so the top
    of the conversation is cut off and a user cannot scroll back to it;
  - at 390x600 the composer and the "خدمات أوميجا" disclosure fall below the fold on first
    paint (form 532..668, disclosure 614..658, viewport 600).

Fix: re-assert the column and make the thread the scroll container. Selectors use
`main.main` so they win on specificity wherever this block lands in the stylesheet.

Usage: python3 fix_main_scroll.py path/to/overlay_api.py
Idempotent: exits 0 with "already applied" when the marker is present.
"""
import sys

MARKER = "/* 3.5.361: chat column height containment */"

BLOCK = MARKER + """
.main{background:transparent}
main.main{display:flex;flex-direction:column;min-height:0;overflow:hidden}
main.main>.top{flex:0 0 auto}
main.main>.thread{flex:1 1 auto;min-height:0;overflow-y:auto}
main.main>form.composer{flex:0 0 auto}
"""

ANCHOR = ".main{background:transparent}"


def main(path):
    src = open(path, encoding='utf-8').read()
    if MARKER in src:
        print('already applied: %s' % MARKER)
        return 0
    n = src.count(ANCHOR)
    if n == 1:
        src = src.replace(ANCHOR, BLOCK.strip(), 1)
    else:
        # fallback anchor: the base .thread rule, insert the block just above it
        FALLBACK = ".thread{flex:1 1 auto;overflow-y:auto;min-height:0"
        m = src.count(FALLBACK)
        if m != 1:
            print('ANCHOR FAIL: %r found %d times and fallback %r found %d times. Not touching the file.'
                  % (ANCHOR, n, FALLBACK, m))
            return 2
        src = src.replace(FALLBACK, BLOCK.strip() + "\n" + FALLBACK, 1)
    open(path, 'w', encoding='utf-8').write(src)
    print('patched: main.main is a flex column, thread is the scroll container')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
