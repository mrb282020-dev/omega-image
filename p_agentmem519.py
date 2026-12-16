"""3.5.519: the legacy agent's chat history and notes survive a restart (Main 20:46).

./data/omega.db is on the free instance's disk, so WhatsApp, Telegram and /v1/chat memory reset
at every boot. This mirrors each user's rows to Neon omega_kv (key agentmem:<user>), restores
them lazily the first time a user is seen in a process, and leaves SQLite as the read path.
"""
import io
import os
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
block = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "block519.py"),
                encoding="utf-8").read()

anchor = '@app.get("/api/dbcheck")'
assert s.count(anchor) == 1, "dbcheck anchor: %d" % s.count(anchor)
assert "3.5.519 agent memory" not in s
s = s.replace(anchor, block + anchor, 1)

assert s.count('VERSION = "3.5.518"') == 1
s = s.replace('VERSION = "3.5.518"', 'VERSION = "3.5.519"', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
