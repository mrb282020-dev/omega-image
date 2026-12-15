#!/usr/bin/env python3
"""Pass 37: two Arabic lines that render below 12px.

Measured on live 3.5.402 at 390 wide, scanning every visible text node under 12px on /, /plans,
/services, /contact, /privacy, /terms, /tools, /login, /signup and /company: exactly two, plus
the ordinal numerals on the /plans cards.

  * «خروج» in the home header: 11.84px, because the mobile rule shrinks the chip from the base
    .8rem to .74rem. Main spotted this one as a wrong word on screen, and he was right about the
    cause: at that size the Arabic letterforms stop resolving. Raised to the base .8rem (12.8px)
    with 1px more padding. Measured after: the chip grows 44 to 47px, the header stays 63px tall
    and the document still does not scroll sideways.
  * the price footnote on /plans (class .fine): 11.84px, a full Arabic sentence at the smallest
    size on the site. Raised to .8rem.

The .step numerals on /plans stay at .68rem (10.9px). They are digits in a circle, not Arabic
words, and the shape is part of the card. Said out loud so the omission is a decision.

Idempotent: a rerun prints skip for both entries.

    python3 37-small-type.py path/to/api.py
"""
import sys

ENTRIES = [
    ('home header chip',
     '.top .sgn{padding:5px 9px;font-size:.74rem}',
     '.top .sgn{padding:5px 10px;font-size:.8rem}'),
    ('plans price footnote',
     '.fine{font-size:.74rem;color:var(--muted);margin:var(--s4) auto 0;max-width:720px;line-height:1.8}',
     '.fine{font-size:.8rem;color:var(--muted);margin:var(--s4) auto 0;max-width:720px;line-height:1.8}'),
]


def main(path):
    src = open(path, encoding='utf-8').read()
    changed = 0
    for name, old, new in ENTRIES:
        if new in src:
            print('skip   %-22s already applied' % name)
            continue
        n = src.count(old)
        if n != 1:
            print('REFUSE %-22s anchor matched %d times' % (name, n))
            return 2
        src = src.replace(old, new)
        changed += 1
        print('apply  %-22s 1 anchor' % name)
    if not changed:
        print('nothing to do: every entry is already applied')
        return 0
    open(path, 'w', encoding='utf-8').write(src)
    print('written: %s' % path)
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
