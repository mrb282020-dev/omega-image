"""3.5.515: a built page has a door - the credit at the bottom is a link to the conversation.

Main 19:31: a page that states a price and offers nowhere to go is a shop with no door. The
credit was already there («صفحة اتعملت بـ OMEGA AI»), but it was two plain spans, so a visitor who
read the page had no way back to OMEGA. The words do not change; the credit becomes a link.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

OLD = "'<span>صفحة اتعملت بـ OMEGA AI</span></div></div></footer>'"
NEW = ("'<span><a class=\"made\" href=\"/\">صفحة اتعملت بـ OMEGA AI</a></span>'\n"
       "                 '</div></div></footer>'")
assert s.count(OLD) == 1, "the footer credit: %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

# The link must look like the credit it replaced, not like a button on the client's page.
CSS_OLD = ".site-foot .foot-bar{color:var(--muted)}"
CSS_NEW = (".site-foot .foot-bar{color:var(--muted)}\n"
           "/* 3.5.515: the credit is the way back to the conversation. It keeps the footer's own\n"
           "   colour and weight - it is the client's page, not our shopfront. */\n"
           ".site-foot .foot-bar a.made{color:inherit;text-decoration:none}"
           ".site-foot .foot-bar a.made:hover{text-decoration:underline}")
assert s.count(CSS_OLD) == 1, "the footer css: %d" % s.count(CSS_OLD)
s = s.replace(CSS_OLD, CSS_NEW, 1)

assert s.count('VERSION = "3.5.514"') == 1
s = s.replace('VERSION = "3.5.514"', 'VERSION = "3.5.515"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
