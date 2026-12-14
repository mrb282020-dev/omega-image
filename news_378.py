# 3.5.376 (Main 17:40, item 1): three dated headlines from real publisher sources, and no
# refusal while those sources exist.
#
# Measured on live 3.5.370: «ايه اخبار مصر النهاردة» returned two dated cards (maspero.eg,
# youm7.com) and the answer text «عنوانين جداد» followed by «مفيش عندي المعلومة دي من مصدر
# موثوق...». The refusal was not the search failing - the search had worked. Three causes:
#   a. the date guard (_dg_guard) drops any sentence carrying a date when the question carries
#      none, and it never looked at whether the turn had a source. Every dated headline
#      sentence was deleted and _DG_LINE was appended under the two cards that remained.
#   b. 3.5.287 glues the day onto the headline ("2026-12-14 — <headline>") and _news_clean_title
#      reads a "— suffix" as the outlet name and cuts the headline away, leaving "2026-12-14",
#      which fails the four-word floor. Those rows are dropped before the reply is built.
#   c. _news_from_rows only looks at rows[:limit], and a general news question only queried the
#      search feed, which today is mostly gold and dollar rows the price rule refuses.
import io
import re

import os
p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()

# ---- a. the date guard leaves a date alone when the turn carries a source ------------------
anchor = '''_DG_LINE = ("معنديش المعلومة دي '''
assert s.count(anchor) == 1, "anchor DG_LINE"
s = s.replace(anchor, '''# 3.5.376: a full ISO date is a date copied from a feed, never one the model made up.
_DG_ISO = re.compile(r"\\d{4}-\\d{2}-\\d{2}")


''' + anchor, 1)

old = '''            if not q_has_date and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t):
                bad = True'''
assert s.count(old) == 1, "anchor dg date rule"
new = '''            # 3.5.376 (Main 17:40): this rule deleted every dated headline of a news reply that
            # had real dated sources, and the refusal line was appended under two working cards.
            # A date the turn can point at is not an invented date: with a source in the turn,
            # or a full ISO date copied from one, the sentence keeps its date.
            if (not has_source and not q_has_date and not _DG_ISO.search(sent)
                    and _dg_hit(_DG_DATE_PATS, t) and not _dg_today_ok(t)):
                bad = True'''
s = s.replace(old, new, 1)

# ---- b. the feed keeps the headline clean; the day stays in its own field -------------------
s, n_glue = re.subn(r'\n            if _pday:\n                title = \("%s \u2014 %s" % \(_pday, title\)\)\.strip\(\)',
                    '\n            # 3.5.376: the day used to be glued onto the title here and the title cleaner read\n'
                    '            # the glue as the outlet suffix and cut the headline away. The day travels in its\n'
                    '            # own field and the reply prints it beside each headline.', s)
assert n_glue == 1, "anchor title glue (%d)" % n_glue

# ---- c1. the reply walks the whole list ------------------------------------------------------
old = '''        out, cards = [], []
        for r in rows[:limit]:
            t = _news_clean_title(str(r.get("title") or ""))'''
assert s.count(old) == 1, "anchor rows loop"
new = '''        out, cards = [], []
        # 3.5.376: the walk stops when the block is full, not after the first `limit` rows, so a
        # refused row no longer leaves the block short with good rows further down. A service
        # page and a repeated headline never take a slot.
        _seen_titles = set()
        for r in rows:
            if len(cards) >= limit:
                break
            if _is_service_page(r):
                continue
            t = _news_clean_title(str(r.get("title") or ""))'''
s = s.replace(old, new, 1)

old = '''            _t3 = t.rstrip(" .\\u060c,\\u061b:")
            out.append(("%s [%d]" if _ends_q else "%s [%d].") % (_t3, len(cards) + 1))
            cards.append(r)'''
assert s.count(old) == 1, "anchor news append"
new = '''            _t3 = t.rstrip(" .\\u060c,\\u061b:")
            _dup = _re.sub(r"\\W+", " ", _t3.lower()).strip()
            if _dup and _dup in _seen_titles:
                continue
            if _dup:
                _seen_titles.add(_dup)
            # 3.5.376 (Main 17:40): each headline carries its own day, printed beside it, so a
            # block of three can never show one date for the whole thing.
            _day = str(r.get("published") or "")[:10]
            _lead = (_srm_stamp(_day) + " \\u2014 ") if _day else ""
            out.append(_lead + (("%s [%d]" if _ends_q else "%s [%d].") % (_t3, len(cards) + 1)))
            cards.append(r)'''
s = s.replace(old, new, 1)

# ---- c2. a general news question also reads the Egypt front page ----------------------------
old = '''    feeds = ("https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar",
             "https://www.bing.com/news/search?q=%s&format=rss&setlang=ar")'''
assert s.count(old) == 1, "anchor feeds"
new = '''    # 3.5.376 (measured 17:40): the query feed alone is mostly gold and dollar rows today, and
    # the price rule refuses them, so the block came back short. A question with no topic word
    # of its own also reads the Egypt front page - the same publisher feed without the query.
    _generic_q = not [w for w in _content_terms(_rel_norm(q))
                      if w not in _NEWS_FILLER and len(w) >= 3]
    feeds = (("https://news.google.com/rss?hl=ar&gl=EG&ceid=EG:ar",) if _generic_q else ()) + (
             "https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar",
             "https://www.bing.com/news/search?q=%s&format=rss&setlang=ar")'''
s = s.replace(old, new, 1)

old = '''            page = _http_text(tpl % urllib.parse.quote(q), timeout=12.0)'''
assert s.count(old) == 1, "anchor feed url"
new = '''            page = _http_text((tpl % urllib.parse.quote(q)) if "%s" in tpl else tpl,
                              timeout=12.0)'''
s = s.replace(old, new, 1)

# ---- version --------------------------------------------------------------------------------
s, nv = re.subn(r'(?m)^VERSION = "3\.5\.\d+"', 'VERSION = "3.5.376"', s, count=1)
assert nv == 1, "version line"
io.open(p, "w", encoding="utf-8").write(s)
print("news 3.5.376: three dated headlines, no refusal with sources")

import io
import re

import os
p = os.environ.get("OMEGA_API") or "/app/omega/api.py"
s = io.open(p, encoding="utf-8").read()

# ---- 1. the match line states the result and the day, and promises nothing ------------------
start = s.index("def _sports_feed_line(")
end = s.index("\ndef ", start + 10)
body = s[start:end]
before = body
body = re.sub(r'، والنتيجة %s-%s\.\s*"\s*\n\s*"المصدر في الكارت تحت\."',
              '، والنتيجة %s-%s."', body)
body = re.sub(r'، والنتيجة %s-%s\.\s*المصدر في الكارت تحت\."',
              '، والنتيجة %s-%s."', body)
assert body != before and body.count("الكارت تحت") == 0, "anchor match card promise"
body = body.replace('        _recency = _re.search(',
                    '        # 3.5.377 (Main 17:40): the sentence promised a card the reply did not carry.\n'
                    '        # It states the result and the day it is from, and promises nothing.\n'
                    '        _recency = _re.search(', 1)
s = s[:start] + body + s[end:]

# ---- 2. the net: a reply with no source keeps no promise of a source card -------------------
anchor = "def _no_source_net(answer, msg):"
assert s.count(anchor) == 1, "anchor no_source_net"
helper = '''# 3.5.377 (Main 17:40): a sentence that sends the client to a card is a promise about the
# page, not a fact about the world. When the reply carries no source there is no card, so the
# promise goes - a confident answer pointing at nothing is worse than a plain one.
_CARD_PROMISE = _re.compile(
    "\\u0627\\u0644\\u0643\\u0627\\u0631\\u062a|\\u0627\\u0644\\u0643\\u0627\\u0631\\u062f|"
    "\\u0627\\u0644\\u0643\\u0631\\u0648\\u062a|the card below|the source card", _re.I)


def _card_promise_guard(answer, srcs=None):
    """Drop the "the source is in the card below" sentence when no source came with the reply."""
    try:
        a = str(answer or "")
        if not a.strip() or srcs:
            return a
        parts = _re.split(r"(?<=[.!?\\u061f\\n])\\s+", a)
        keep = [p for p in parts if p.strip() and not _CARD_PROMISE.search(p)]
        out = " ".join(keep).strip()
        return out or a
    except Exception:  # noqa: BLE001 - a net never costs a reply
        return answer


'''
s = s.replace(anchor, helper + anchor, 1)

old = '''    except Exception:  # noqa: BLE001 - the guard never fails a turn
        _guard_err("webchat:date_guard")'''
assert s.count(old) == 1, "anchor date_guard call"
new = '''    except Exception:  # noqa: BLE001 - the guard never fails a turn
        _guard_err("webchat:date_guard")
    # 3.5.377 (Main 17:40): whatever path wrote the reply, it does not send the client to a
    # card that is not under it.
    try:
        if isinstance(res, dict) and isinstance(res.get("answer"), str) and not res.get("sources"):
            _cp = _card_promise_guard(res["answer"])
            if _cp != res["answer"]:
                res = dict(res)
                res["answer"] = _cp
    except Exception:  # noqa: BLE001 - a net never fails a turn
        _guard_err("webchat:card_promise")'''
s = s.replace(old, new, 1)

s, nv = re.subn(r'(?m)^VERSION = "3\.5\.\d+"', 'VERSION = "3.5.377"', s, count=1)
assert nv == 1, "version line"
io.open(p, "w", encoding="utf-8").write(s)
print("match 3.5.377: no card promise without a card")

# ---- final version for this build -----------------------------------------------------------
s = io.open(p, encoding="utf-8").read()
s, nv = re.subn(r'(?m)^VERSION = "3\.5\.\d+"', 'VERSION = "3.5.378"', s, count=1)
assert nv == 1, "final version line"
io.open(p, "w", encoding="utf-8").write(s)
print("news+match 3.5.378: dated headlines, no refusal with sources, no card promise without a card")
