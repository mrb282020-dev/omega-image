#!/usr/bin/env python3
"""3.5.356 hotfix: restore the lost `async function ask(text)` declaration.

In 3.5.356 the body of `async function ask(text){` was spliced into the
`function errBubble(el, text, line){` declaration, which:
  - deleted errBubble's own body (all that was left was one stray line),
  - dropped the `async` keyword and `hideNotice();` from the ask flow,
  - left `await` inside a non-async function.
A classic <script> with a top-level await is a SyntaxError, so the WHOLE app
script block never runs: send, chips, tools menu, mic, everything is dead.

Usage: python3 fix_356_ask_splice.py path/to/overlay_api.py
Idempotent: exits 0 with "already fixed" if the broken splice is gone.
"""
import sys, re

BROKEN = (
    "  function errBubble(el, text, line){\n"
    "    if(filePending){ bubble('ai','\u0628\u0646\u0642\u0631\u0627 \u0627\u0644\u0645\u0644\u0641 \u0644\u0633\u0647\u2026 \u0627\u0633\u062a\u0646\u0649 \u062b\u0627\u0646\u064a\u0629 \u0648\u0627\u0628\u0639\u062a \u062a\u0627\u0646\u064a.'); return; }\n"
    "      el.classList.add('err');\n"
    "    if(welcome){ welcome.style.display='none'; }\n"
)

FIXED = (
    "  function errBubble(el, text, line){\n"
    "    try{\n"
    "      el.classList.add('err');\n"
    "      el.textContent = line;\n"
    "      var b=document.createElement('button');\n"
    "      b.type='button'; b.className='retry'; b.textContent='\u062c\u0631\u0651\u0628 \u062a\u0627\u0646\u064a';\n"
    "      b.onclick=function(){\n"
    "        try{\n"
    "          el.innerHTML=''; el.classList.remove('err');\n"
    "          q.value=text; q.dispatchEvent(new Event('input',{bubbles:true})); q.focus();\n"
    "        }catch(e){}\n"
    "      };\n"
    "      el.appendChild(b);\n"
    "    }catch(e){ el.textContent = line; }\n"
    "  }\n"
    "\n"
    "  async function ask(text){\n"
    "    if(filePending){ bubble('ai','\u0628\u0646\u0642\u0631\u0627 \u0627\u0644\u0645\u0644\u0641 \u0644\u0633\u0647\u2026 \u0627\u0633\u062a\u0646\u0649 \u062b\u0627\u0646\u064a\u0629 \u0648\u0627\u0628\u0639\u062a \u062a\u0627\u0646\u064a.'); return; }\n"
    "    hideNotice();\n"
    "    if(welcome){ welcome.style.display='none'; }\n"
)

def main(path):
    src = open(path, encoding='utf-8').read()
    if 'async function ask(text){' in src:
        print('already fixed: async function ask(text) is present')
        return 0
    n = src.count(BROKEN)
    if n != 1:
        print('ANCHOR FAIL: expected exactly 1 broken splice, found %d. Not touching the file.' % n)
        return 2
    src = src.replace(BROKEN, FIXED, 1)
    open(path, 'w', encoding='utf-8').write(src)
    print('patched: errBubble body restored, async function ask(text){ re-declared, hideNotice() restored')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
