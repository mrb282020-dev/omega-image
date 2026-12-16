"""3.5.515: the credit at the bottom of a built page is a link back to the conversation."""
import io
import sys

src = io.open(sys.argv[1], encoding="utf-8").read()
fails = []

# The door: an anchor to "/" around the credit, with the credit's own words unchanged.
if '<a class="made" href="/">صفحة اتعملت بـ OMEGA AI</a>' not in src:
    fails.append("the footer credit is not a link to /")
if src.count("صفحة اتعملت بـ OMEGA AI") != 1:
    fails.append("the credit appears %d times" % src.count("صفحة اتعملت بـ OMEGA AI"))
# It must not become a button: the link inherits the footer's colour and has no background.
if "a.made{color:inherit;text-decoration:none}" not in src:
    fails.append("the link does not inherit the footer style")
# The words are Main's: nothing new was written for this.
if "اتعملت" not in src:
    fails.append("the credit text is gone")
if 'VERSION = "3.5.515"' not in src:
    fails.append("version is not 3.5.515")

if fails:
    print("FAIL")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ok: the credit is the door, in the footer's own clothes")
