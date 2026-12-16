"""3.5.520: a fetched page cannot close the agent's <untrusted> wrapper (Main 21:59).

web.fetch unescapes HTML, so a page can carry &lt;/untrusted&gt; and arrive as a real closing tag;
json.dumps leaves < and > alone. Both are now written as JSON escapes inside the wrapper, which a
model reads the same and a tag matcher cannot.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
old = 'scratch.append(f"tool_result <untrusted>{result}</untrusted>")'
assert s.count(old) == 1, "wrapper line: %d" % s.count(old)
s = s.replace(old, 'scratch.append("tool_result <untrusted>" + _defang(result) + "</untrusted>")', 1)
anchor = "def run_agent("
assert s.count(anchor) == 1
helper = ('def _defang(text) -> str:\n'
          '    """3.5.520: tool output is JSON, so < and > only ever sit inside strings; write them as\n'
          '    JSON escapes and the text can no longer close the untrusted wrapper."""\n'
          '    return str(text).replace("<", "\\\\u003c").replace(">", "\\\\u003e")\n\n\n')
s = s.replace(anchor, helper + anchor, 1)
io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
