"""3.5.320: an Arabic PDF reads in the right order, line by line.

Measured on 3.5.319 (the ToUnicode reader that made Arabic readable at all):
  * a Word-style export came back as "\u062c\u0646\u064a\u0647 \u0627\u0644\u0628\u0646\u062f \u0627\u0644\u062b\u0627\u0646\u064a :\u0623\u0643\u0644" - the currency word of the row above
    glued in front of the next label, and a space before the colon;
  * a LibreOffice invoice put every cell on its own line.

The cause: the reader kept the order the page draws runs in, not the order a person
reads them. A PDF draws right-to-left text in visual order, so runs on one baseline
must be read right to left. Now every run carries its (x, y); runs sharing a baseline
are one line, and each line is read from the rightmost run to the leftmost. Colon and
comma spacing is tidied only on Arabic lines.
"""
import os
import re

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.319"', 'VERSION = "3.5.320"', "version")

NEW = r'''def _tidy(line):
    if not AR.search(line):
        return line.strip()
    line = _re.sub(r'\s+', ' ', line).strip()
    line = _re.sub(r'\s+([:\u060c\u061b.\u061f!])', r'\1', line)
    line = _re.sub(r'([:\u060c\u061b])(?=\S)', r'\1 ', line)
    return line.strip()


def _pieces(raw):
    """(y, x, text) for every run drawn, in the order the page draws them."""
    objs = _objs(raw)
    fmaps = font_maps(objs)
    if not fmaps:
        return []
    out = []
    for num, body in objs.items():
        data = _stream(body)
        if not data or (b'Tj' not in data and b'TJ' not in data):
            continue
        cur = None
        buf = []
        x = 0.0
        y = 0.0
        text = data.decode('latin-1', 'ignore')
        pat = _re.compile(
            r'/(?P<font>[A-Za-z0-9]+)\s+[\d.]+\s+Tf'
            r'|\((?P<lit>(?:\\.|[^\\()])*)\)\s*Tj'
            r'|<(?P<hex>[0-9A-Fa-f\s]+)>\s*Tj'
            r'|\[(?P<arr>.*?)\]\s*TJ'
            r'|(?P<a>-?[\d.]+)\s+(?P<b>-?[\d.]+)\s+(?P<c>-?[\d.]+)\s+(?P<d>-?[\d.]+)\s+(?P<e>-?[\d.]+)\s+(?P<f>-?[\d.]+)\s+Tm'
            r'|(?P<tx>-?[\d.]+)\s+(?P<ty>-?[\d.]+)\s+(?P<tdop>Td|TD)'
            r'|(?P<op>T\*|ET)', _re.S)

        def flush():
            if buf:
                out.append((y, x, join_glyphs(buf)))
                del buf[:]

        for tok in pat.finditer(text):
            if tok.group('font'):
                cur = fmaps.get(tok.group('font'))
                continue
            if tok.group('op'):
                if tok.group('op') == 'ET':
                    flush()
                    x = 0.0
                    y = 0.0
                elif buf and (not buf[-1] or not buf[-1].endswith(' ')):
                    buf.append(' ')
                continue
            if tok.group('f') is not None:
                flush()
                x = float(tok.group('e'))
                y = float(tok.group('f'))
                continue
            if tok.group('tdop'):
                flush()
                x += float(tok.group('tx'))
                y += float(tok.group('ty'))
                continue
            if cur is None:
                continue
            cmap, width = cur
            if tok.group('hex') is not None:
                hx = _re.sub(r'\s+', '', tok.group('hex'))
                if len(hx) % 2:
                    hx += '0'
                buf.extend(decode_str(bytes.fromhex(hx), cmap, width))
            elif tok.group('arr') is not None:
                for piece in _re.finditer(r'<([0-9A-Fa-f\s]+)>|(-?[\d.]+)', tok.group('arr')):
                    if piece.group(1) is not None:
                        hx = _re.sub(r'\s+', '', piece.group(1))
                        if len(hx) % 2:
                            hx += '0'
                        buf.extend(decode_str(bytes.fromhex(hx), cmap, width))
                    else:
                        try:
                            if float(piece.group(2)) <= -100:
                                buf.append(' ')
                        except Exception:
                            pass
            else:
                lit = tok.group('lit') or ''
                lit = lit.replace('\\(', '(').replace('\\)', ')').replace('\\\\', '\\')
                buf.extend(decode_str(lit.encode('latin-1', 'ignore'), cmap, width))
        flush()
    return out


def extract(raw):
    """Group runs into visual lines by their y, then read each line right to left."""
    ps = _pieces(raw)
    if not ps:
        return ''
    rows = []
    for y, x, txt in ps:
        if not txt:
            continue
        if rows and abs(rows[-1][0] - y) <= 0.6:
            rows[-1][1].append((x, txt))
        else:
            rows.append((y, [(x, txt)]))
    lines = []
    for y, items in rows:
        items.sort(key=lambda t: -t[0])
        line = _tidy(' '.join(t for _, t in items))
        if line:
            lines.append(line)
    return '\n'.join(lines)
'''

start = s.find("def extract(raw):\n    objs = _objs(raw)")
if start < 0:
    raise SystemExit("anchor extract() not found")
tail = "    return '\\n'.join(l for l in lines if l.strip())\n"
end = s.find(tail, start)
if end < 0:
    raise SystemExit("anchor extract() end not found")
end += len(tail)
old = s[start:end]
if old.count("join_glyphs(buf)") < 2 or "_pieces" in old:
    raise SystemExit("extract() does not look like the 3.5.319 reader")

s = s[:start] + NEW + s[end:]
open(p, "w", encoding="utf-8").write(s)
print("patched:", p, "version 3.5.320, extract() replaced with", len(NEW), "bytes")
