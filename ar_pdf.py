"""3.5.319: Arabic PDFs come out as Arabic.

Measured on the live 3.5.317 code, on two real Arabic PDFs:
  * a LibreOffice invoice: the reader returned "\u064a\u06440\u0645\u062c\u0625\u0644\u0627" for \u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a, plus a line of symbol noise;
  * a Word-style export: the company reader returned 68 control characters (\x01\x02\x03...)
    and, because that string is not empty, its garbage was returned and the other readers
    never ran.

Two changes:
  1. a ToUnicode reader that maps every glyph through its font's CMap and reverses the visual
     order of Arabic runs glyph by glyph (so a lam-alef ligature is not flipped inside);
  2. a quality gate: a reader's output counts only when at least 60% of its non-space
     characters are letters, digits or ordinary punctuation. Control-character soup is not text
     and no longer wins.
"""
import os

p = os.environ.get("OMEGA_API", "/app/omega/api.py")
s = open(p, encoding="utf-8").read()


def swap(old, new, tag):
    n = s.count(old)
    if n != 1:
        raise SystemExit("anchor %s matched %d times, expected 1" % (tag, n))
    return s.replace(old, new)


s = swap('VERSION = "3.5.317"', 'VERSION = "3.5.319"', "version")

READER = 'OBJ = _re.compile(rb\'(\\d+)\\s+0\\s+obj(.*?)endobj\', _re.S)\n\ndef _objs(raw):\n    return {int(m.group(1)): m.group(2) for m in OBJ.finditer(raw)}\n\ndef _stream(body):\n    m = _re.search(rb\'stream\\r?\\n(.*?)endstream\', body, _re.S)\n    if not m:\n        return None\n    data = m.group(1)\n    if b\'/FlateDecode\' in body:\n        try:\n            data = zlib.decompress(data)\n        except Exception:\n            try:\n                data = zlib.decompressobj().decompress(data)\n            except Exception:\n                return None\n    return data\n\ndef _hexint(b):\n    return int(b, 16)\n\ndef _utf16(hexstr):\n    b = bytes.fromhex(hexstr)\n    try:\n        return b.decode(\'utf-16-be\')\n    except Exception:\n        return \'\'\n\ndef parse_cmap(data):\n    """code(int) -> str, plus the code width in bytes."""\n    m = {}\n    width = 1\n    text = data.decode(\'latin-1\', \'ignore\')\n    for blk in _re.findall(r\'beginbfchar(.*?)endbfchar\', text, _re.S):\n        for src, dst in _re.findall(r\'<([0-9A-Fa-f]+)>\\s*<([0-9A-Fa-f]+)>\', blk):\n            width = max(width, len(src)//2)\n            m[_hexint(src)] = _utf16(dst)\n    for blk in _re.findall(r\'beginbfrange(.*?)endbfrange\', text, _re.S):\n        for lo, hi, dst in _re.findall(r\'<([0-9A-Fa-f]+)>\\s*<([0-9A-Fa-f]+)>\\s*<([0-9A-Fa-f]+)>\', blk):\n            width = max(width, len(lo)//2)\n            a, b = _hexint(lo), _hexint(hi)\n            base = _utf16(dst)\n            if not base:\n                continue\n            start = ord(base[0])\n            for k in range(b - a + 1):\n                m[a + k] = chr(start + k) + base[1:]\n        for lo, hi, arr in _re.findall(r\'<([0-9A-Fa-f]+)>\\s*<([0-9A-Fa-f]+)>\\s*\\[(.*?)\\]\', blk, _re.S):\n            width = max(width, len(lo)//2)\n            a = _hexint(lo)\n            items = _re.findall(r\'<([0-9A-Fa-f]+)>\', arr)\n            for k, it in enumerate(items):\n                m[a + k] = _utf16(it)\n    return m, width\n\ndef font_maps(objs):\n    """resource name (e.g. \'F1\') -> (cmap, width)"""\n    out = {}\n    blocks = []\n    for num, body in objs.items():\n        # inline resource dict: /Font << /F1 12 0 R ... >>\n        for blk in _re.findall(rb\'/Font\\s*<<(.*?)>>\', body, _re.S):\n            blocks.append(blk)\n        # indirect resource dict: /Font 15 0 R\n        for ref in _re.findall(rb\'/Font\\s+(\\d+)\\s+0\\s+R\', body):\n            sub = objs.get(int(ref))\n            if sub:\n                blocks.append(sub)\n    if True:\n        for blk in blocks:\n            for name, ref in _re.findall(rb\'/([A-Za-z0-9]+)\\s+(\\d+)\\s+0\\s+R\', blk):\n                fobj = objs.get(int(ref))\n                if not fobj:\n                    continue\n                tu = _re.search(rb\'/ToUnicode\\s+(\\d+)\\s+0\\s+R\', fobj)\n                if not tu:\n                    continue\n                sdata = _stream(objs.get(int(tu.group(1)), b\'\'))\n                if not sdata:\n                    continue\n                cm, w = parse_cmap(sdata)\n                if cm:\n                    out[name.decode()] = (cm, w)\n    return out\n\ndef decode_str(raw_bytes, cmap, width):\n    """One entry per glyph: a glyph may map to more than one character (a ligature)."""\n    out = []\n    step = width\n    for i in range(0, len(raw_bytes) - step + 1, step):\n        code = int.from_bytes(raw_bytes[i:i+step], \'big\')\n        out.append(cmap.get(code, \'\'))\n    return out\n\ndef join_glyphs(glyphs):\n    """Glyph order is visual: reverse Arabic runs whole, never inside a glyph."""\n    if not any(AR.match(g[0]) for g in glyphs if g):\n        return \'\'.join(glyphs)\n    runs = []\n    cur, cur_ar = [], None\n    for g in glyphs:\n        is_ar = bool(g) and bool(AR.match(g[0]))\n        if cur_ar is None or is_ar == cur_ar:\n            cur.append(g)\n        else:\n            runs.append((cur_ar, cur)); cur = [g]\n        cur_ar = is_ar\n    if cur:\n        runs.append((cur_ar, cur))\n    out = []\n    for is_ar, gs in reversed(runs):\n        out.append(\'\'.join(reversed(gs)) if is_ar else \'\'.join(gs))\n    return \'\'.join(out)\n\n\ndef extract(raw):\n    objs = _objs(raw)\n    fmaps = font_maps(objs)\n    if not fmaps:\n        return \'\'\n    lines = []\n    for num, body in objs.items():\n        data = _stream(body)\n        if not data or (b\'Tj\' not in data and b\'TJ\' not in data):\n            continue\n        cur = None\n        buf = []  # list of glyph strings\n        text = data.decode(\'latin-1\', \'ignore\')\n        pat = _re.compile(\n            r\'/(?P<font>[A-Za-z0-9]+)\\s+[\\d.]+\\s+Tf\'\n            r\'|\\((?P<lit>(?:\\\\.|[^\\\\()])*)\\)\\s*Tj\'\n            r\'|<(?P<hex>[0-9A-Fa-f\\s]+)>\\s*Tj\'\n            r\'|\\[(?P<arr>.*?)\\]\\s*TJ\'\n            r\'|(?P<op>T\\*|Td|TD|ET)\', _re.S)\n        for tok in pat.finditer(text):\n            if tok.group(\'font\'):\n                cur = fmaps.get(tok.group(\'font\'))\n                continue\n            if tok.group(\'op\'):\n                if tok.group(\'op\') == \'ET\':\n                    if buf:\n                        lines.append(join_glyphs(buf)); buf = []\n                elif buf and (not buf[-1] or not buf[-1].endswith(\' \')):\n                    buf.append(\' \')   # a new text run on the same line\n                continue\n            if cur is None:\n                continue\n            cmap, width = cur\n            if tok.group(\'hex\') is not None:\n                hx = _re.sub(r\'\\s+\', \'\', tok.group(\'hex\'))\n                if len(hx) % 2:\n                    hx += \'0\'\n                buf.extend(decode_str(bytes.fromhex(hx), cmap, width))\n            elif tok.group(\'arr\') is not None:\n                # a big negative offset between two strings is the word gap\n                for piece in _re.finditer(r\'<([0-9A-Fa-f\\s]+)>|(-?[\\d.]+)\', tok.group(\'arr\')):\n                    if piece.group(1) is not None:\n                        hx = _re.sub(r\'\\s+\', \'\', piece.group(1))\n                        if len(hx) % 2:\n                            hx += \'0\'\n                        buf.extend(decode_str(bytes.fromhex(hx), cmap, width))\n                    else:\n                        try:\n                            if float(piece.group(2)) <= -100:\n                                buf.append(\' \')\n                        except Exception:\n                            pass\n            else:\n                lit = tok.group(\'lit\') or \'\'\n                lit = lit.replace(\'\\\\(\', \'(\').replace(\'\\\\)\', \')\').replace(\'\\\\\\\\\', \'\\\\\')\n                buf.extend(decode_str(lit.encode(\'latin-1\', \'ignore\'), cmap, width))\n        if buf:\n            lines.append(join_glyphs(buf))\n    return \'\\n\'.join(l for l in lines if l.strip())\n\n\nAR = _re.compile(r\'[\\u0600-\\u06FF\\u0750-\\u077F\\uFB50-\\uFDFF\\uFE70-\\uFEFF]\')\n\n\ndef rtl_line(line):\n    """A PDF draws right-to-left text in visual order: reverse it back, keeping runs."""\n    if not AR.search(line):\n        return line\n    runs = []\n    cur, cur_ar = [], None\n    for ch in line:\n        is_ar = bool(AR.match(ch))\n        if cur_ar is None or is_ar == cur_ar:\n            cur.append(ch)\n        else:\n            runs.append((cur_ar, \'\'.join(cur)))\n            cur = [ch]\n        cur_ar = is_ar\n    if cur:\n        runs.append((cur_ar, \'\'.join(cur)))\n    out = []\n    for is_ar, txt in reversed(runs):\n        out.append(txt[::-1] if is_ar else txt)\n    return \'\'.join(out)\n\n\ndef _pdf_text_tu(raw):\n    """3.5.319: text through each font\'s ToUnicode CMap, glyph by glyph.\n\n    Measured before this: an Arabic invoice came back reversed and shredded ("يل0مجإلا"\n    for الإجمالي), because the glyph codes were read without their CMap. This maps each\n    glyph and reverses the visual order of Arabic runs whole, so a lam-alef ligature stays one\n    glyph and is not flipped.\n    """\n    try:\n        return extract(raw) or ""\n    except Exception:  # noqa: BLE001 - the next reader gets its turn\n        return ""\n\n\ndef _pdf_quality(text) -> float:\n    """How much of this looks like text a person wrote, 0.0 to 1.0."""\n    t = str(text or "")\n    if not t.strip():\n        return 0.0\n    good = 0\n    total = 0\n    for ch in t:\n        if ch.isspace():\n            continue\n        total += 1\n        if ch.isalnum() or ch in ".,:;%\\-/()[]«»؟!?":\n            good += 1\n    return (good / total) if total else 0.0\n'

s = swap('def _pdf_text(raw):', READER + 'def _pdf_text(raw):', "reader")

old_body = (
    '    try:\n'
    '        from .overlay_company import pdf_text as _company_pdf_text\n'
    '        good = _company_pdf_text(raw) or ""\n'
    '        if good.strip():\n'
    '            return good\n'
    '    except Exception:  # noqa: BLE001 - the module is optional and never blocks this path\n'
    '        pass\n'
    '    return _pdf_text_legacy(raw)\n'
)
new_body = (
    '    _tu = _pdf_text_tu(raw)\n'
    '    if _pdf_quality(_tu) >= 0.6 and _tu.strip():\n'
    '        return _tu\n'
    '    try:\n'
    '        from .overlay_company import pdf_text as _company_pdf_text\n'
    '        good = _company_pdf_text(raw) or ""\n'
    '        if _pdf_quality(good) >= 0.6 and good.strip():\n'
    '            return good\n'
    '    except Exception:  # noqa: BLE001 - the module is optional and never blocks this path\n'
    '        pass\n'
    '    _leg = _pdf_text_legacy(raw) or ""\n'
    '    _best = _tu if _pdf_quality(_tu) >= _pdf_quality(_leg) else _leg\n'
    '    return _best if _pdf_quality(_best) >= 0.6 else ""\n'
)
s = swap(old_body, new_body, "pdf-text-order")

open(p, "w", encoding="utf-8").write(s)
print("patched", p)
