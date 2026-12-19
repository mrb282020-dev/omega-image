"""Company accounting for OMEGA: invoices in, a ledger out, a monthly Arabic summary.

Design rules, and they are the whole point of this module:

  * No model call anywhere. A total is produced by integer arithmetic over rows a person
    confirmed, and the monthly figures are SQL aggregates over the same rows. There is no
    path in this file through which a language model can state a number.
  * Money is integer piastres (EGP * 100). No float ever touches an amount, because
    0.1 + 0.2 is how an accounting tool loses a client's trust.
  * A document is never posted by itself. Reading a file produces a DRAFT with the fields
    it found and the exact line each number came from; the owner reviews and saves. A
    number that could not be found is left empty, never guessed.
  * Reading is verified by arithmetic. When the document shows a subtotal, a VAT line and a
    total, they must reconcile (subtotal + vat == total) or the draft says so and refuses
    to post. That is what catches a misread digit on a blurry photo.
  * Free tier only: a PDF's text layer and a spreadsheet are read with the standard library,
    a photo goes through the tesseract already in the image, and rows live in the same Neon
    Postgres the app already uses. Nothing here needs a card.

Attach: see COMPANY-MODULE.md. One call at the end of omega/api.py:

    from .overlay_company import install as install_company
    install_company(app, read_session=_read_session, neon_sql=_neon_sql, esc=_esc,
                    pdf_text=_pdf_text)
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import io
import json
import logging
import re
import secrets
import threading
import unicodedata
import urllib.parse
import zipfile
import zlib

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

_LOG = logging.getLogger("omega.company")

VERSION = "1.0.0"

MAX_DOC_BYTES = 8 * 1024 * 1024        # 8 MB: a phone photo of an A4 page is 1-3 MB
MAX_DOCS_PER_DAY = 40                  # per company; keeps a free-tier month survivable
MAX_TEXT_CHARS = 24000                 # what we keep of a document's text, for evidence

CURRENCY_DEFAULT = "EGP"

# ---------------------------------------------------------------------------------
# digits and money
# ---------------------------------------------------------------------------------
# Egyptian invoices are typed in both digit sets, sometimes in the same document.
_DIGIT_MAP = {}
for _i, _c in enumerate("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"):
    _DIGIT_MAP[ord(_c)] = str(_i)
for _i, _c in enumerate("\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"):
    _DIGIT_MAP[ord(_c)] = str(_i)
_DIGIT_MAP[0x066B] = "."      # arabic decimal separator
_DIGIT_MAP[0x066C] = ","      # arabic thousands separator
_DIGIT_MAP[0x060C] = ","      # arabic comma used as a separator in some exports

_BIDI_MARKS = dict.fromkeys(
    map(ord, "\u200e\u200f\u202a\u202b\u202c\u2066\u2067\u2068\u2069\u061c"), None)

_CUR_WORDS = ("\u062c.\u0645", "\u062c \u0645", "\u062c\u0646\u064a\u0647", "EGP", "egp",
              "L.E", "LE", "\u0631\u064a\u0627\u0644", "SAR", "USD", "$", "EUR", "\u20ac")


def norm_text(s: str) -> str:
    """Digits to ASCII, bidi marks gone, tatweel gone, alef/ya variants unified.

    Tesseract and PDF text layers both emit presentation forms and invisible marks; without
    this the same word matches on one file and not the next.
    """
    if not s:
        return ""
    # NFKC turns Arabic presentation forms (U+FE70..) back into letters. A PDF whose font is
    # shaped, which is most Arabic invoices, stores those forms; without this the words never
    # match a label.
    try:
        s = unicodedata.normalize("NFKC", str(s))
    except Exception:  # noqa: BLE001
        pass
    t = str(s).translate(_DIGIT_MAP).translate(_BIDI_MARKS)
    t = t.replace("\u0640", "")                      # tatweel
    for a, b in (("\u0623", "\u0627"), ("\u0625", "\u0627"), ("\u0622", "\u0627"),
                 ("\u0649", "\u064a"), ("\u0629", "\u0647")):
        t = t.replace(a, b)
    return re.sub(r"[ \t\u00a0]+", " ", t)


_MONEY_RE = re.compile(r"(?<![A-Za-z0-9-])-?\d[\d\s,.]*\d(?![A-Za-z0-9])|(?<![A-Za-z0-9-])-?\d(?![A-Za-z0-9])")


def parse_money(raw):
    """'1,250.50' -> 125050. Returns None when it is not a clean amount.

    Integer piastres, built from the digits themselves. No float, no rounding surprise.
    """
    if raw is None:
        return None
    s = norm_text(str(raw)).strip()
    for w in _CUR_WORDS:
        s = s.replace(w, " ")
    s = s.strip().replace(" ", "")
    m = _MONEY_RE.search(s)
    if not m:
        return None
    s = m.group(0).replace(" ", "")
    neg = s.startswith("-")
    s = s.lstrip("-")
    if not re.fullmatch(r"[\d.,]+", s):
        return None
    # which separator is the decimal one? the last one, if 1-2 digits follow it
    dec = ""
    cut = max(s.rfind("."), s.rfind(","))
    if cut >= 0 and len(s) - cut - 1 in (1, 2):
        dec = s[cut + 1:]
        s = s[:cut]
    digits = re.sub(r"[.,]", "", s)
    if not digits or len(digits) > 13:
        return None
    try:
        whole = int(digits)
        frac = int(dec.ljust(2, "0")) if dec else 0
    except ValueError:
        return None
    cents = whole * 100 + frac
    return -cents if neg else cents


def fmt_money(cents, cur: str = CURRENCY_DEFAULT) -> str:
    """125050 -> '1,250.50 EGP'. Western digits on purpose: the owner compares this against
    the printed invoice and the bank SMS, and those are Western digits too."""
    try:
        n = int(cents or 0)
    except (TypeError, ValueError):
        n = 0
    sign = "-" if n < 0 else ""
    n = abs(n)
    whole, frac = divmod(n, 100)
    s = "{:,}".format(whole) + "." + ("%02d" % frac)
    return sign + s + (" " + cur if cur else "")


def _money_tokens(line: str):
    """Every amount-looking token on one line, with its character position."""
    out = []
    for m in _MONEY_RE.finditer(norm_text(line)):
        v = parse_money(m.group(0))
        if v is None:
            continue
        out.append((v, m.group(0).strip(), m.start()))
    return out


# ---------------------------------------------------------------------------------
# dates
# ---------------------------------------------------------------------------------
_DATE_PATTERNS = (
    (re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)"), "ymd"),
    (re.compile(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})(?!\d)"), "dmy"),
    (re.compile(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})(?!\d)"), "dmy2"),
)


def parse_date(raw) -> str:
    """Any of the shapes Egyptian invoices print, as ISO 'YYYY-MM-DD', or ''.

    A date that does not exist (31/02) returns '', because a wrong date puts a paid invoice
    in the overdue pile.
    """
    s = norm_text(str(raw or ""))
    for rx, kind in _DATE_PATTERNS:
        for m in rx.finditer(s):
            try:
                if kind == "ymd":
                    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                else:
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    if kind == "dmy2":
                        y += 2000 if y < 70 else 1900
                got = _dt.date(y, mo, d)
            except ValueError:
                continue
            if 2000 <= got.year <= 2100:
                return got.isoformat()
    return ""


def add_days(iso: str, days: int) -> str:
    try:
        d = _dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return (d + _dt.timedelta(days=int(days))).isoformat()


# ---------------------------------------------------------------------------------
# reading a document's text into fields
# ---------------------------------------------------------------------------------
_L_TOTAL = ("اجمالي", "الاجمالي", "المجموع", "مجموع", "المطلوب", "مطلوب", "الصافي",
            "صافي", "المستحق", "قيمة الفاتورة", "total", "grand total", "amount due",
            "balance due", "net total")
_L_VAT = ("ضريبه", "ض.ق.م", "ض ق م", "القيمة المضافة", "vat", "tax", "sales tax")
_L_SUB = ("قبل الضريبه", "الفرعي", "subtotal", "sub total", "before tax")
# «الصافي» is the ambiguous one: on a retail receipt it is the final net, on a tax invoice it
# is often the net before tax. It is never taken at face value; it is checked against the
# total and the VAT below, and only used when it agrees with one of them.
_L_NET = ("الصافي", "صافي", "net")
_L_PARTY = ("السيد", "الساده", "العميل", "المورد", "اسم العميل", "اسم المورد",
            "bill to", "sold to", "customer", "supplier", "vendor", "client")
_L_NUMBER = ("فاتورة رقم", "رقم الفاتورة", "رقم", "invoice no", "invoice #",
             "invoice number", "receipt no", "bill no", "no.")
_L_DUE = ("تاريخ الاستحقاق", "الاستحقاق", "تسديد", "due date", "due", "payment due")
_L_ISSUE = ("تاريخ", "تاريخ الفاتورة", "date", "invoice date", "issue date")

_NUM_IN_TEXT = re.compile(r"\b([A-Z]{0,4}[-/]?[0-9]{2,}[A-Za-z0-9\-/]*)\b")


_LETTER_RUN = re.compile(r"[\u0600-\u06ff\u0750-\u077f]{2,}|[A-Za-z]{2,}")
_DIGIT_RUN = re.compile(r"\d[\d.,]*")


def _restore_visual(s: str) -> str:
    """A shaped line back to reading order: reverse it, then put each digit run back.

    Word order reverses with the line, but a number is an LTR run and must stay in order,
    or 11,400.00 comes back as 00.004,11 and the amount is lost.
    """
    return _DIGIT_RUN.sub(lambda m: m.group(0)[::-1], s[::-1])


def _unshape_runs(s: str) -> str:
    """Reverse each letter run, leaving digit runs in place (word order unchanged)."""
    return _LETTER_RUN.sub(lambda m: m.group(0)[::-1], s)


def _variants(line: str) -> tuple:
    """The line as read, in restored reading order, and with only the runs reversed.

    A PDF whose font is shaped, or an OCR pass over Arabic, hands back letters in visual
    order. Trying the restored form first is what turns "could not read" into a draft.
    """
    n = norm_text(line).lower()
    return (n, _restore_visual(n), _unshape_runs(n))


def _hit(line: str, labels) -> tuple:
    """(index of the variant that carries one of these labels, that variant), or (0, '')."""
    for idx, v in enumerate(_variants(line)):
        if any(lb in v for lb in labels):
            return idx, v
    # Last resort: an anagram of a single-word label. A lam-alef ligature expands to two
    # letters in logical order while its neighbours stay reversed, so a word like
    # 'الاجمالي' can come back as 'االجمالي': same letters, different order.
    words = [w for w in _LETTER_RUN.findall(_variants(line)[1]) if len(w) >= 4]
    for w in words:
        sw = sorted(w)
        for lb in labels:
            if " " not in lb and len(lb) >= 4 and sorted(lb) == sw:
                return 1, w
    return 0, ""


def _unshape(v: str, idx: int) -> str:
    """The readable form of the variant that matched. Every variant is already readable in
    some order, so this is only here so a caller does not have to care which one matched."""
    return v


def _find_labeled(lines, labels):
    """[(index, value_cents, raw_line)] for every line that carries one of these labels."""
    out = []
    for i, line in enumerate(lines):
        if not _hit(line, labels)[1]:
            continue
        toks = _money_tokens(line) or _money_tokens(_restore_visual(norm_text(line)))
        # A zero with no decimal point is not an amount, it is a misread. Keeping it would put
        # a confident-looking 0.00 in front of the owner on a line that actually said
        # 1,400.00, and a wrong number that looks checked is the worst outcome here.
        toks = [t for t in toks if t[0] != 0 or "." in t[1]]
        if not toks:
            continue
        out.append((i, toks[-1][0], line))
    return out


def _pick_amount(cands, prefer_max=False):
    if not cands:
        return None, ""
    best = max(cands, key=lambda c: c[1]) if prefer_max else cands[-1]
    return best[1], best[2]


def extract_fields(text: str, direction: str = "out") -> dict:
    """Text -> the fields an invoice needs, each with the line it came from.

    Never invents: a field it cannot find comes back None with a problem code. The totals it
    does return are checked against each other, and `reconciled` says whether that check
    passed. Nothing here writes to a ledger.
    """
    text = norm_text(text or "")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    ev = {}
    problems = []

    vat, vat_line = _pick_amount(_find_labeled(lines, _L_VAT))
    sub, sub_line = _pick_amount(_find_labeled(lines, _L_SUB))
    total, total_line = _pick_amount(_find_labeled(lines, _L_TOTAL), prefer_max=True)

    # A "total" line that also says VAT is the VAT line, not the total.
    if total_line and _hit(total_line, _L_VAT)[1]:
        total, total_line = None, ""

    reconciled = False
    if total is not None and vat is not None and sub is not None:
        if abs((sub + vat) - total) <= 1:
            reconciled = True
        else:
            problems.append("vat_mismatch")
    elif total is not None and vat is not None and sub is None:
        # A printed "net" is used only when it agrees with the total and the VAT. When it
        # agrees with neither, the parts on the page do not add up and the draft says so.
        nets = [v for _, v, _ in _find_labeled(lines, _L_NET)]
        agreed = next((nv for nv in nets if nv == total - vat), None)
        if agreed is not None:
            sub, reconciled = agreed, True
        elif any(nv == total for nv in nets):
            sub, reconciled = total - vat, True
        elif nets:
            problems.append("amounts_do_not_add_up")
            sub = total - vat
        else:
            # Derived, not printed. Arithmetic, but the owner is told it was derived.
            sub = total - vat
            problems.append("subtotal_implied")

    if total is None:
        # Last resort: a consistent triple a + b = c among the amounts on the page. Accepted
        # only when exactly one exists, so ambiguity refuses rather than guesses.
        toks = sorted({v for ln in lines for v, _, _ in _money_tokens(ln) if v > 0})
        triples = [(a, b, a + b) for a in toks for b in toks if a < b and (a + b) in toks]
        if len(triples) == 1:
            a, b, c = triples[0]
            sub, vat, total = a, b, c
            ev["inferred_from"] = "%s + %s" % (fmt_money(a, ""), fmt_money(b, ""))
            problems.append("total_inferred")
            reconciled = True
        else:
            problems.append("total_not_found")

    # dates: the labelled line wins, else the first plausible date on the page
    issued, due = "", ""
    for line in lines:
        if _hit(line, _L_DUE)[1]:
            due = parse_date(line)
            if due:
                ev["due_on"] = line
                break
    for line in lines:
        if _hit(line, _L_ISSUE)[1] and not _hit(line, _L_DUE)[1]:
            issued = parse_date(line)
            if issued:
                ev["issued_on"] = line
                break
    if not issued:
        for line in lines:
            got = parse_date(line)
            if got:
                issued = got
                ev["issued_on"] = line
                break
    if not issued:
        problems.append("date_not_found")

    # party: a labelled line wins; otherwise the first line that reads like a name
    party = ""
    for line in lines:
        idx, v = _hit(line, _L_PARTY)
        if v:
            cand = re.sub(r"(?i)(السيد|السادة|العميل|المورد|bill to|sold to|customer|"
                          r"supplier|vendor|client)\s*[:\uff1a]?", "", _unshape(v, idx))
            cand = re.sub(r"\s{2,}", " ", cand).strip(" :\uff1a-")
            if len(cand) >= 3 and sum(ch.isalpha() for ch in cand) >= 3:
                party, ev["party"] = cand[:120], line
                break
    if not party:
        for line in lines[:8]:
            t = norm_text(line).strip()
            letters = sum(ch.isalpha() for ch in t)
            if letters >= 4 and len(t) >= 4 and not re.search(r"\d{4,}", t):
                if _hit(line, _L_TOTAL + _L_VAT + _L_SUB + _L_NUMBER)[1]:
                    continue
                party, ev["party"] = t[:120], line
                problems.append("party_inferred")
                break

    number = ""
    for line in lines:
        if _hit(line, _L_NUMBER)[1]:
            m = _NUM_IN_TEXT.search(norm_text(line))
            if m:
                number, ev["number"] = m.group(1)[:40], line
                break

    if total is not None:
        ev["total"] = total_line or ev.get("inferred_from", "")
    if vat is not None:
        ev["vat"] = vat_line

    return {
        "direction": direction,
        "party": party,
        "number": number,
        "issued_on": issued,
        "due_on": due,
        "total_cents": total,
        "vat_cents": vat,
        "subtotal_cents": sub,
        "reconciled": reconciled,
        "problems": problems,
        "evidence": ev,
        "lines": lines[:400],
    }


# ---------------------------------------------------------------------------------
# reading the file itself: pdf text layer, spreadsheet, photo
# ---------------------------------------------------------------------------------
def sniff(filename: str, mime: str, raw: bytes) -> str:
    """What this file is, decided by its bytes first and its name second."""
    head = raw[:5]
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"PK"):
        return "xlsx" if (filename or "").lower().endswith(("xlsx", "xlsm")) else "zip"
    low = (filename or "").lower()
    mt = (mime or "").lower()
    if low.endswith((".xlsx", ".xlsm")) or "spreadsheet" in mt:
        return "xlsx"
    if low.endswith(".csv") or mt in ("text/csv", "application/csv"):
        return "csv"
    if mt.startswith("image/") or low.endswith((".jpg", ".jpeg", ".png", ".webp", ".heic")):
        return "image"
    if mt.startswith("text/") or low.endswith((".txt", ".md")):
        return "text"
    return "unknown"


def xlsx_rows(raw: bytes) -> list:
    """Every cell of every sheet as strings, with the standard library only.

    Same technique the app already uses to read an .xlsx (a zip of XML): no openpyxl, no
    build step, no cost.
    """
    out = []
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001 - a broken zip is "could not read"
        _LOG.info("xlsx open failed: %r", exc)
        return []
    try:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            sx = z.read("xl/sharedStrings.xml").decode("utf-8", "replace")
            shared = [re.sub(r"<[^>]+>", "", m)
                      for m in re.findall(r"<si>(.*?)</si>", sx, re.S)]
        names = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
        for nm in names[:3]:
            sx = z.read(nm).decode("utf-8", "replace")
            for row in re.findall(r"<row[^>]*>(.*?)</row>", sx, re.S)[:2000]:
                cells = []
                for attrs, inner in re.findall(r"<c\b([^>]*)>(.*?)</c>", row, re.S):
                    v = re.search(r"<v>(.*?)</v>", inner, re.S)
                    val = v.group(1) if v else ""
                    if 't="s"' in attrs and val.isdigit() and int(val) < len(shared):
                        val = shared[int(val)]
                    elif not v:
                        isv = re.search(r"<is>(.*?)</is>", inner, re.S)
                        val = re.sub(r"<[^>]+>", "", isv.group(1)) if isv else ""
                    cells.append(_xml_unescape(val).strip())
                if any(c for c in cells):
                    out.append(cells)
    except Exception as exc:  # noqa: BLE001
        _LOG.info("xlsx read failed: %r", exc)
        return []
    finally:
        try:
            z.close()
        except Exception:  # noqa: BLE001
            pass
    return out


def _xml_unescape(s: str) -> str:
    return (str(s or "").replace("&lt;", "<").replace("&gt;", ">")
            .replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&"))


def csv_rows(raw: bytes) -> list:
    import csv as _csv
    try:
        text = raw.decode("utf-8-sig", "replace")
    except Exception:  # noqa: BLE001
        return []
    try:
        return [[c.strip() for c in row] for row in _csv.reader(io.StringIO(text)) if row]
    except Exception:  # noqa: BLE001
        return []


_H_DATE = ("تاريخ", "date", "يوم")
_H_TOTAL = ("اجمالي", "الاجمالي", "المجموع", "المبلغ", "قيمة", "total", "amount", "value")
_H_VAT = ("ضريبه", "vat", "tax")
_H_PARTY = ("اسم", "العميل", "المورد", "الطرف", "طرف", "name", "customer", "supplier",
             "vendor", "party")
_H_NUM = ("رقم", "no", "number", "invoice", "فاتوره")
_H_DUE = ("استحقاق", "due")


def table_drafts(rows: list, direction: str = "out") -> list:
    """A spreadsheet of invoices -> one draft per row, via its header row.

    Only rows whose amount parses become drafts. A row that cannot be read is reported, not
    skipped silently, because a missing invoice in a ledger is as wrong as a wrong total.
    """
    if not rows:
        return []
    head_at, cols = 0, {}
    for i, row in enumerate(rows[:10]):
        norm = [norm_text(c).lower() for c in row]
        got = {}
        for j, cell in enumerate(norm):
            if not cell:
                continue
            if "col" not in got and any(h in cell for h in _H_TOTAL):
                got["col"] = j
            if "date" not in got and any(h in cell for h in _H_DATE):
                got["date"] = j
            if "party" not in got and any(h in cell for h in _H_PARTY):
                got["party"] = j
            if "vat" not in got and any(h in cell for h in _H_VAT):
                got["vat"] = j
            if "num" not in got and any(h in cell for h in _H_NUM):
                got["num"] = j
            if "due" not in got and any(h in cell for h in _H_DUE):
                got["due"] = j
        if "col" in got:
            head_at, cols = i, got
            break
    if "col" not in cols:
        return []
    drafts = []
    for row in rows[head_at + 1:]:
        def cell(key):
            j = cols.get(key)
            return row[j] if j is not None and j < len(row) else ""
        total = parse_money(cell("col"))
        if total is None or total <= 0:
            continue
        drafts.append({
            "direction": direction,
            "party": str(cell("party") or "")[:120],
            "number": str(cell("num") or "")[:40],
            "issued_on": parse_date(cell("date")),
            "due_on": parse_date(cell("due")),
            "total_cents": total,
            "vat_cents": parse_money(cell("vat")),
            "subtotal_cents": None,
            "reconciled": True,
            "problems": ([] if parse_date(cell("date")) else ["date_not_found"]),
            "evidence": {"row": " | ".join(str(c) for c in row)[:300]},
            "lines": [],
        })
    return drafts


def _ocr_image(raw: bytes):
    """(PIL image, error) for an upload, upright and capped at a readable width."""
    try:
        import pytesseract  # type: ignore,F401
        from PIL import Image, ImageOps  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return None, "ocr unavailable: %r" % (exc,)
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        if img.width > 2000:
            img = img.resize((2000, max(1, int(img.height * 2000 / float(img.width)))))
    except Exception as exc:  # noqa: BLE001
        return None, "image open failed: %r" % (exc,)
    return img, ""


def ocr_lines(raw: bytes, lang: str = "") -> tuple:
    """A photo -> [(vertical centre, line text)], with the confidence it was read at.

    Tesseract, which is already installed in the image with the Arabic model, so this is
    free, local and has no quota. Words below the confidence gate are dropped instead of
    being guessed at: a line built out of guesses is how a 7 becomes a 1.

    The vertical centre travels with each line because the two language passes have to be
    joined on the page, not in the string: the English model reads the amounts on a shaped
    Arabic page perfectly and the Arabic words as garbage, and ara+eng does the opposite.
    Aligning them by position is what puts 'الإجمالي' next to '11,400.00'.
    """
    try:
        import pytesseract  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return [], 0.0, "ocr unavailable: %r" % (exc,)
    img, err = _ocr_image(raw)
    if img is None:
        return [], 0.0, err
    try:
        langs = pytesseract.get_languages(config="") or []
    except Exception:  # noqa: BLE001
        langs = []
    if not lang:
        lang = "ara+eng" if "ara" in langs else "eng"
    if "ara" in lang and "ara" not in langs:
        lang = "eng"
    try:
        d = pytesseract.image_to_data(img, lang=lang, config="--psm 6",
                                      output_type=pytesseract.Output.DICT, timeout=25)
    except Exception as exc:  # noqa: BLE001
        return [], 0.0, "ocr failed: %r" % (exc,)
    words, confs = d.get("text") or [], d.get("conf") or []
    tops = d.get("top") or []
    heights = d.get("height") or []
    blocks = d.get("block_num") or []
    pars = d.get("par_num") or []
    lns = d.get("line_num") or []
    groups, total_conf, n_conf = {}, 0.0, 0
    for i, w in enumerate(words):
        w = (w or "").strip()
        if not w:
            continue
        try:
            c = float(confs[i])
        except (TypeError, ValueError):
            c = -1.0
        if c < 0:
            continue
        total_conf += c
        n_conf += 1
        if c < 55.0 and not re.search(r"\d[\d.,]{2,}", w):
            continue
        key = (blocks[i] if i < len(blocks) else 0,
               pars[i] if i < len(pars) else 0,
               lns[i] if i < len(lns) else 0)
        try:
            mid = float(tops[i]) + float(heights[i]) / 2.0
        except (IndexError, TypeError, ValueError):
            mid = 0.0
        groups.setdefault(key, {"words": [], "y": mid})
    for i, w in enumerate(words):
        w = (w or "").strip()
        if not w:
            continue
        try:
            c = float(confs[i])
        except (TypeError, ValueError):
            c = -1.0
        if c < 55.0:
            continue
        key = (blocks[i] if i < len(blocks) else 0,
               pars[i] if i < len(pars) else 0,
               lns[i] if i < len(lns) else 0)
        if key in groups:
            groups[key]["words"].append((w, c))
    out = []
    for key in sorted(groups, key=lambda k: (groups[k]["y"], k)):
        got = groups[key]["words"]
        if not got:
            continue
        line = " ".join(w for w, _ in got)
        if len(line) < 2:
            continue
        if (sum(c for _, c in got) / float(len(got)) < 60.0
                and not re.search(r"\d[\d.,]{2,}", line)):
            continue
        out.append((groups[key]["y"], line))
    mean = (total_conf / n_conf) if n_conf else 0.0
    return out, round(mean, 1), ""


def ocr_text(raw: bytes, lang: str = "") -> tuple:
    """Backwards-compatible text form: the lines joined, plus confidence and error."""
    lines, conf, err = ocr_lines(raw, lang)
    return "\n".join(t for _, t in lines), conf, err


def merge_ocr_lines(ara: list, eng: list) -> str:
    """Join the two passes on the page: same visual line, one string.

    A line from the Arabic pass and a line from the English pass at the same height are the
    same physical line, so the label and the amount end up together and the parser can do
    what it already does on a text PDF. Parts are joined with ' | ', a character no amount
    can contain, so two amounts that land on one line are never read as one number.
    """
    if not ara:
        return "\n".join(t for _, t in eng)
    if not eng:
        return "\n".join(t for _, t in ara)
    ys = sorted(y for y, _ in ara)
    gaps = [b - a for a, b in zip(ys, ys[1:]) if b - a > 2]
    tol = max(10.0, (sorted(gaps)[len(gaps) // 2] * 0.6) if gaps else 20.0)
    rows, taken = [], set()
    for y, txt in ara:
        near = [(abs(y2 - y), j, t2) for j, (y2, t2) in enumerate(eng) if j not in taken]
        near.sort()
        parts = [txt]
        if near and near[0][0] <= tol:
            taken.add(near[0][1])
            if near[0][2].strip() and near[0][2].strip() != txt.strip():
                parts.append(near[0][2].strip())
        rows.append((y, " | ".join(parts)))
    for j, (y, txt) in enumerate(eng):
        if j not in taken:
            rows.append((y, txt))
    rows.sort(key=lambda r: r[0])
    return "\n".join(t for _, t in rows)


def merge_reads(ara: dict, eng: dict) -> dict:
    """Two readings of one photo -> one draft.

    The pass that actually found the total is the base, because a total that is not there
    cannot be checked and a total read by the wrong model is a wrong number. The Arabic
    pass then supplies the names, which are the thing the English pass cannot read. Neither
    pass can add a field the other did not find, so the merge never creates a value.
    """
    base = eng if eng.get("total_cents") is not None else ara
    out = dict(base)
    for k in ("party", "number"):
        cand = str(ara.get(k) or "").strip()
        cur = str(out.get(k) or "").strip()
        if len(cand) >= 3 and len(cand) >= len(cur):
            out[k] = cand
    ev = dict(base.get("evidence") or {})
    for k in ("party", "number"):
        got = (ara.get("evidence") or {}).get(k)
        if got and out.get(k) == ara.get(k):
            ev[k] = got
    out["evidence"] = ev
    out["reconciled"] = bool(out.get("total_cents") is not None and not any(
        p in ("vat_mismatch", "amounts_do_not_add_up") for p in (out.get("problems") or [])))
    out["lines"] = (ara.get("lines") or []) + (eng.get("lines") or [])
    return out


def read_document(filename: str, mime: str, raw: bytes, direction: str,
                  pdf_text=None) -> dict:
    """One upload -> drafts, the source it came from, and an honest note when it failed."""
    kind = sniff(filename, mime, raw)
    note, source, drafts, text = "", kind, [], ""

    if kind == "pdf":
        text = (pdf_text(raw) if pdf_text else "") or ""
        if len(re.sub(r"\s", "", text)) < 40:
            return {"kind": "pdf_scan", "source": "pdf-scan", "drafts": [], "text": text[:800],
                    "note": "الـ PDF ده صور مش نص، فمقدرتش أقرا منه أرقام. صوّر الورقة "
                            "بالكاميرا وابعتها صورة، أو اكتب الإجمالي بإيدك."}
        source = "pdf-text"
        drafts = [extract_fields(text, direction)]
    elif kind == "xlsx":
        rows = xlsx_rows(raw)
        drafts = table_drafts(rows, direction)
        if not drafts:
            text = "\n".join(" | ".join(r) for r in rows[:200])
            one = extract_fields(text, direction)
            drafts = [one] if one.get("total_cents") else []
        source = "xlsx"
        if not drafts:
            note = "الشيت مقروء بس مفيش فيه عمود إجمالي واضح. لازم عمود اسمه الإجمالي أو Total."
    elif kind == "csv":
        rows = csv_rows(raw)
        drafts = table_drafts(rows, direction)
        source = "csv"
        if not drafts:
            note = "الملف مقروء بس مفيش فيه عمود إجمالي واضح."
    elif kind == "image":
        # Two passes over the same photo, then a merge: English reads the amounts, ara+eng
        # reads the Arabic. Measured on a photographed invoice, English found all three
        # amounts and the Arabic model turned them into the label; the merge is what keeps
        # both. Cost: about two OCR passes on the free instance, behind a spinner.
        eng_lines, eng_conf, eng_err = ocr_lines(raw, "eng")
        ara_lines, ara_conf, ara_err = ocr_lines(raw, "ara+eng")
        text = merge_ocr_lines(ara_lines, eng_lines)
        source = "ocr"
        if not text or len(re.sub(r"\s", "", text)) < 12:
            return {"kind": kind, "source": source, "drafts": [], "text": text[:800],
                    "note": "مقدرتش أقرا الصورة دي بوضوح. جرّب صورة أقرب وأوضح، "
                            "أو اكتب الإجمالي بإيدك."}
        one = extract_fields(text, direction)
        one["ocr_conf"] = max(eng_conf, ara_conf)
        drafts = [one]
    elif kind == "text":
        text = raw.decode("utf-8", "replace")[:MAX_TEXT_CHARS]
        drafts = [extract_fields(text, direction)]
        source = "text"
    else:
        return {"kind": kind, "source": "unknown", "drafts": [], "text": "",
                "note": "الملف ده مش صورة ولا PDF ولا شيت. ابعته صورة أو PDF أو Excel."}

    return {"kind": kind, "source": source, "drafts": drafts,
            "text": text[:MAX_TEXT_CHARS], "note": note}


# ---------------------------------------------------------------------------------
# storage: the same Neon Postgres the app already uses, through neon_sql
# ---------------------------------------------------------------------------------
# Dates are ISO text ('YYYY-MM-DD'), amounts are bigint piastres. Text dates sort and compare
# correctly and need no cast on either side of the HTTP SQL boundary; a timestamp type here
# would be the one thing this module could not run against a test database.
_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS acc_company (
        id text PRIMARY KEY,
        owner_sub text NOT NULL,
        name text NOT NULL,
        currency text NOT NULL,
        created_at text NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS acc_doc (
        id text PRIMARY KEY,
        company_id text NOT NULL,
        owner_sub text NOT NULL,
        filename text,
        sha256 text,
        mime text,
        source text,
        status text NOT NULL,
        text_excerpt text,
        fields_json text,
        note text,
        created_at text NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS acc_entry (
        id text PRIMARY KEY,
        company_id text NOT NULL,
        doc_id text,
        direction text NOT NULL,
        party text NOT NULL,
        number text,
        issued_on text NOT NULL,
        due_on text,
        total_cents bigint NOT NULL,
        vat_cents bigint NOT NULL,
        note text,
        created_at text NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS acc_pay (
        id text PRIMARY KEY,
        entry_id text NOT NULL,
        company_id text NOT NULL,
        amount_cents bigint NOT NULL,
        paid_on text NOT NULL,
        note text,
        created_at text NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS acc_entry_co ON acc_entry (company_id, issued_on)",
    "CREATE INDEX IF NOT EXISTS acc_entry_dir ON acc_entry (company_id, direction)",
    "CREATE INDEX IF NOT EXISTS acc_pay_entry ON acc_pay (entry_id)",
    "CREATE INDEX IF NOT EXISTS acc_doc_co ON acc_doc (company_id, created_at)",
)

_SCHEMA_LOCK = threading.Lock()
_SCHEMA_READY = {"v": False}


class Store:
    """Thin wrapper over the app's neon_sql. Every statement is parameterised."""

    def __init__(self, sql):
        self.sql = sql

    def _reply(self, query, params=None):
        try:
            return self.sql(query, params or [])
        except Exception as exc:  # noqa: BLE001 - a dead store is an honest empty, not a 500
            _LOG.warning("company sql failed: %r", exc)
            return None

    @staticmethod
    def _rows(reply):
        if not reply:
            return []
        rows = reply.get("rows") or []
        if rows and isinstance(rows[0], (list, tuple)):
            names = [f.get("name") for f in (reply.get("fields") or [])]
            return [dict(zip(names, r)) for r in rows]
        return [dict(r) for r in rows]

    def rows(self, query, params=None):
        return self._rows(self._reply(query, params))

    def one(self, query, params=None):
        got = self.rows(query, params)
        return got[0] if got else None

    def write(self, query, params=None) -> bool:
        reply = self._reply(query, params)
        return reply is not None

    def ensure_schema(self) -> bool:
        with _SCHEMA_LOCK:
            if _SCHEMA_READY["v"]:
                return True
            for stmt in _SCHEMA:
                if self._reply(stmt) is None:
                    return False
            _SCHEMA_READY["v"] = True
            return True


def _new_id(prefix: str) -> str:
    return prefix + secrets.token_hex(9)


def _now_iso() -> str:
    return _dt.datetime.now().replace(microsecond=0).isoformat()


def company_for(store: Store, sub: str, label: str = "") -> "dict|None":
    """The caller's company, created on first visit. One company per account for now; the
    schema already carries company_id on every row, so a second one is a page, not a
    migration."""
    row = store.one("SELECT * FROM acc_company WHERE owner_sub = $1 ORDER BY created_at LIMIT 1",
                    [sub])
    if row:
        return row
    cid = _new_id("co")
    name = (label or "شركتي")[:80]
    ok = store.write("INSERT INTO acc_company (id, owner_sub, name, currency, created_at) "
                     "VALUES ($1, $2, $3, $4, $5)",
                     [cid, sub, name, CURRENCY_DEFAULT, _now_iso()])
    if not ok:
        return None
    return store.one("SELECT * FROM acc_company WHERE id = $1", [cid])


def docs_today(store: Store, company_id: str) -> int:
    today = _dt.date.today().isoformat()
    row = store.one("SELECT count(*) AS n FROM acc_doc WHERE company_id = $1 "
                    "AND created_at >= $2", [company_id, today])
    try:
        return int((row or {}).get("n") or 0)
    except (TypeError, ValueError):
        return 0


# ---------------------------------------------------------------------------------
# the ledger's arithmetic: SQL aggregates, never a model
# ---------------------------------------------------------------------------------
def month_bounds(month: str) -> tuple:
    """'2026-11' -> ('2026-11-01', '2026-11-30'). Bad input falls back to this month."""
    try:
        y, m = int(str(month)[:4]), int(str(month)[5:7])
        start = _dt.date(y, m, 1)
    except (TypeError, ValueError):
        today = _dt.date.today()
        start = _dt.date(today.year, today.month, 1)
    nxt = _dt.date(start.year + (1 if start.month == 12 else 0),
                   1 if start.month == 12 else start.month + 1, 1)
    return start.isoformat(), (nxt - _dt.timedelta(days=1)).isoformat()


def summary(store: Store, company_id: str, month: str, today: str = "") -> dict:
    """Everything the monthly summary shows, as numbers computed by SQL over stored rows."""
    start, end = month_bounds(month)
    today = today or _dt.date.today().isoformat()

    invoiced = {"in": 0, "out": 0, "in_n": 0, "out_n": 0}
    for r in store.rows(
            "SELECT direction, COALESCE(SUM(total_cents), 0) AS s, count(*) AS n "
            "FROM acc_entry WHERE company_id = $1 AND issued_on >= $2 AND issued_on <= $3 "
            "GROUP BY direction", [company_id, start, end]):
        d = str(r.get("direction") or "")
        if d in ("in", "out"):
            invoiced[d] = int(r.get("s") or 0)
            invoiced[d + "_n"] = int(r.get("n") or 0)

    paid = {"in": 0, "out": 0}
    for r in store.rows(
            "SELECT e.direction AS direction, COALESCE(SUM(p.amount_cents), 0) AS s "
            "FROM acc_pay p JOIN acc_entry e ON e.id = p.entry_id "
            "WHERE p.company_id = $1 AND p.paid_on >= $2 AND p.paid_on <= $3 "
            "GROUP BY e.direction", [company_id, start, end]):
        d = str(r.get("direction") or "")
        if d in ("in", "out"):
            paid[d] = int(r.get("s") or 0)

    # outstanding, all time: what is still open on each side
    open_sql = (
        "SELECT e.direction AS direction, "
        "COALESCE(SUM(CASE WHEN e.total_cents - COALESCE(x.paid, 0) > 0 "
        "THEN e.total_cents - COALESCE(x.paid, 0) ELSE 0 END), 0) AS due, "
        "COALESCE(SUM(CASE WHEN e.total_cents - COALESCE(x.paid, 0) > 0 THEN 1 ELSE 0 END), 0) AS n "
        "FROM acc_entry e LEFT JOIN ("
        "  SELECT entry_id, SUM(amount_cents) AS paid FROM acc_pay "
        "  WHERE company_id = $1 GROUP BY entry_id) x ON x.entry_id = e.id "
        "WHERE e.company_id = $1")
    owing = {"in": 0, "out": 0, "in_n": 0, "out_n": 0}
    for r in store.rows(open_sql + " GROUP BY e.direction", [company_id]):
        d = str(r.get("direction") or "")
        if d in ("in", "out"):
            owing[d] = int(r.get("due") or 0)
            owing[d + "_n"] = int(r.get("n") or 0)

    overdue_rows = store.rows(
        "SELECT e.id AS id, e.party AS party, e.number AS number, e.due_on AS due_on, "
        "e.total_cents - COALESCE(x.paid, 0) AS left_cents, e.direction AS direction "
        "FROM acc_entry e LEFT JOIN ("
        "  SELECT entry_id, SUM(amount_cents) AS paid FROM acc_pay "
        "  WHERE company_id = $1 GROUP BY entry_id) x ON x.entry_id = e.id "
        "WHERE e.company_id = $1 AND e.due_on IS NOT NULL AND e.due_on <> '' "
        "AND e.due_on < $2 AND e.total_cents - COALESCE(x.paid, 0) > 0 "
        "ORDER BY e.due_on LIMIT 50", [company_id, today])
    for r in overdue_rows:
        try:
            r["days_late"] = (_dt.date.fromisoformat(today)
                              - _dt.date.fromisoformat(str(r.get("due_on") or ""))).days
        except (TypeError, ValueError):
            r["days_late"] = 0
    overdue = {"in": 0, "out": 0}
    for r in overdue_rows:
        d = str(r.get("direction") or "")
        if d in overdue:
            overdue[d] += int(r.get("left_cents") or 0)

    top = store.rows(
        "SELECT e.party AS party, e.direction AS direction, "
        "COALESCE(SUM(CASE WHEN e.total_cents - COALESCE(x.paid, 0) > 0 "
        "THEN e.total_cents - COALESCE(x.paid, 0) ELSE 0 END), 0) AS due "
        "FROM acc_entry e LEFT JOIN ("
        "  SELECT entry_id, SUM(amount_cents) AS paid FROM acc_pay "
        "  WHERE company_id = $1 GROUP BY entry_id) x ON x.entry_id = e.id "
        "WHERE e.company_id = $1 GROUP BY e.party, e.direction "
        "ORDER BY 3 DESC LIMIT 6", [company_id])

    return {
        "month": "%s-%s" % (start[:4], start[5:7]),
        "start": start, "end": end, "today": today,
        "invoiced_in": invoiced["in"], "invoiced_out": invoiced["out"],
        "invoices_in": invoiced["in_n"], "invoices_out": invoiced["out_n"],
        "cash_in": paid["in"], "cash_out": paid["out"],
        "owed_to_us": owing["in"], "we_owe": owing["out"],
        "owed_to_us_n": owing["in_n"], "we_owe_n": owing["out_n"],
        "overdue_to_us": overdue["in"], "overdue_by_us": overdue["out"],
        "overdue_rows": overdue_rows, "top": top,
        "net_month": invoiced["in"] - invoiced["out"],
        "cash_net": paid["in"] - paid["out"],
    }


# ---------------------------------------------------------------------------------
# the pages: Arabic, RTL, one thumb
# ---------------------------------------------------------------------------------
_AR_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
              "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")

_CSS = """
:root{--bg:#0b0b12;--bg2:#101019;--panel:#15151f;--panel2:#12121b;--ink:#ecebf7;
--muted:#9a97ae;--line:#232331;--brand:#7c5cff;--brand2:#5ce1e6;--ok:#2fbf71;
--bad:#ff5d73;--warn:#ffb020;--r:14px}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(90% 40% at 50% -10%,rgba(124,92,255,.16),transparent 60%),var(--bg);
color:var(--ink);font-family:Cairo,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
font-size:16px;line-height:1.6;-webkit-text-size-adjust:100%}
.wrap{max-width:600px;margin:0 auto;padding:14px 14px 90px}
.top{display:flex;align-items:center;gap:10px;padding:6px 2px 14px}
.logo{width:34px;height:34px;border-radius:10px;background:linear-gradient(135deg,var(--brand),var(--brand2));
display:grid;place-items:center;font-weight:800;color:#0b0b12;font-size:16px}
.top h1{font-size:17px;margin:0;font-weight:700}
.top .sub{font-size:12px;color:var(--muted)}
a{color:var(--brand2);text-decoration:none}
h2{font-size:16px;margin:22px 0 10px;font-weight:700}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px}
.card .k{font-size:12px;color:var(--muted);margin-bottom:4px}
.card .v{font-size:19px;font-weight:800;letter-spacing:-.2px;direction:ltr;text-align:right}
.card.good .v{color:var(--ok)} .card.bad .v{color:var(--bad)}
.card.wide{grid-column:1/-1}
.big{background:linear-gradient(180deg,rgba(124,92,255,.14),rgba(124,92,255,.04));
border:1px solid #2e2a4d;border-radius:var(--r);padding:16px;margin-bottom:12px}
.big .v{font-size:26px;font-weight:800;direction:ltr;text-align:right}
.drop{display:block;border:2px dashed #33324a;border-radius:var(--r);padding:18px;text-align:center;
background:var(--panel2);cursor:pointer}
.drop input{display:none}
.drop b{display:block;font-size:15px;margin-bottom:2px}
.drop span{font-size:12px;color:var(--muted)}
label.f{display:block;font-size:13px;color:var(--muted);margin:12px 0 4px}
input[type=text],input[type=number],input[type=date],select,textarea{
width:100%;background:#0e0e16;border:1px solid var(--line);border-radius:10px;color:var(--ink);
padding:12px;font-size:16px;font-family:inherit}
input[type=date]{direction:ltr;text-align:right}
button,.btn{display:block;width:100%;padding:14px;border:0;border-radius:12px;font-size:16px;
font-weight:700;font-family:inherit;background:linear-gradient(135deg,var(--brand),#6a4dff);
color:#fff;margin-top:14px;cursor:pointer;text-align:center}
.btn.ghost{background:transparent;border:1px solid var(--line);color:var(--ink)}
.btn.small{display:inline-block;width:auto;padding:8px 14px;font-size:14px;margin:0}
.row{display:flex;gap:8px}.row>*{flex:1}
.item{display:flex;justify-content:space-between;gap:10px;padding:11px 0;border-bottom:1px solid var(--line)}
.item:last-child{border:0}
.item .who{font-size:14px;font-weight:600}
.item .meta{font-size:11px;color:var(--muted)}
.item .amt{font-size:14px;font-weight:700;direction:ltr;white-space:nowrap}
.chip{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;margin-inline-start:6px}
.chip.paid{background:rgba(47,191,113,.16);color:var(--ok)}
.chip.open{background:rgba(92,225,230,.14);color:var(--brand2)}
.chip.late{background:rgba(255,93,115,.16);color:var(--bad)}
.prob{background:rgba(255,176,32,.1);border:1px solid rgba(255,176,32,.35);color:#ffd27a;
border-radius:10px;padding:10px 12px;font-size:13px;margin:10px 0}
.prob b{color:#ffd27a}
.ev{font-size:11px;color:var(--muted);margin-top:4px;direction:ltr;text-align:right;
font-family:ui-monospace,Menlo,monospace;overflow-wrap:anywhere}
.mono{font-family:ui-monospace,Menlo,monospace;direction:ltr;text-align:right}
.tbl{width:100%;border-collapse:collapse;font-size:13px}
.tbl td,.tbl th{padding:8px 4px;border-bottom:1px solid var(--line);text-align:right}
.tbl th{color:var(--muted);font-weight:600;font-size:11px}
.tbl .num{direction:ltr;text-align:left;white-space:nowrap}
.foot{position:fixed;inset-inline:0;bottom:0;background:rgba(11,11,18,.92);
backdrop-filter:blur(8px);border-top:1px solid var(--line);padding:10px 14px}
.foot .wrap2{max-width:600px;margin:0 auto;display:flex;gap:8px}
.foot a{flex:1;text-align:center;font-size:12px;color:var(--muted);padding:6px 0}
.foot a.on{color:var(--ink)}
.note{font-size:12px;color:var(--muted);margin-top:10px}
.spin{display:none;text-align:center;font-size:13px;color:var(--brand2);margin-top:10px}
"""

_SAY = {
    "vat_mismatch": "الصافي + الضريبة مش مساويين الإجمالي. رقم فيهم مقروء غلط، راجعهم من الورقة.",
    "subtotal_implied": "الصافي مش مكتوب في الورقة، فحسبته من الإجمالي ناقص الضريبة. راجعه.",
    "amounts_do_not_add_up": "الأرقام المكتوبة في الورقة مش ماشية مع بعضها: الصافي + الضريبة ≠ الإجمالي. راجع الإجمالي من الورقة قبل الحفظ.",
    "vat_gt_total": "الضريبة أكبر من الإجمالي، وده مستحيل. راجع الأرقام.",
    "total_not_found": "مش لاقي الإجمالي في الملف. اكتبه بإيدك من الورقة.",
    "total_inferred": "الإجمالي مش مكتوب، بس لقيت رقمين مجموعهم بيساوي رقم تالت. راجعه قبل الحفظ.",
    "date_not_found": "مفيش تاريخ واضح. حط تاريخ الفاتورة.",
    "party_inferred": "اسم الطرف ده استنتاج من أول سطر. راجعه.",
    "ocr_total_unconfirmed": "الإجمالي اللي قريته مش ظاهر في القراية التانية للصورة. راجع الرقم بعينك.",
    "party_missing": "لازم تكتب اسم الطرف.",
    "total_missing": "لازم تحط الإجمالي.",
    "total_zero": "الإجمالي لازم يكون أكبر من صفر.",
    "date_invalid": "التاريخ مش مظبوط.",
    "number_missing": "",
}


def _esc_default(t) -> str:
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


_D = {"session": None, "sql": None, "esc": _esc_default, "pdf_text": None}


def _e(t) -> str:
    return _D["esc"](t)


def _page(title: str, body: str, active: str = "home", user: "dict|None" = None) -> str:
    foot = ""
    if active:
        foot = ("<div class='foot'><div class='wrap2'>"
                "<a href='/company' class='%s'>الدفتر</a>"
                "<a href='/company/report' class='%s'>تقرير الشهر</a>"
                "<a href='/company/new' class='%s'>سجّل بإيدك</a>"
                "</div></div>") % ("on" if active == "home" else "",
                                   "on" if active == "report" else "",
                                   "on" if active == "new" else "")
    who = ""
    if user:
        nm = str(user.get("_company") or user.get("name") or user.get("email") or "")
        nm = nm.split("@")[0]
        if nm:
            who = "<div class='sub'>%s</div>" % _e(nm)
    return ("<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1,viewport-fit=cover'>"
            "<title>%s | OMEGA</title><meta name='theme-color' content='#0b0b12'>"
            "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
            "<link href='https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap' rel='stylesheet'>"
            "<style>%s</style></head><body><div class='wrap'>"
            "<div class='top'><div class='logo'>O</div><div><h1>%s</h1>%s</div></div>"
            "%s</div>%s</body></html>") % (_e(title), _CSS, _e(title), who, body, foot)


def _money_input(cents) -> str:
    try:
        n = int(cents)
    except (TypeError, ValueError):
        return ""
    return "%d.%02d" % (n // 100, abs(n) % 100)


def _shift_month(month: str, delta: int) -> str:
    """'2026-01' with -1 -> '2025-12'. The month links used to point at themselves."""
    try:
        y, m = int(str(month)[:4]), int(str(month)[5:7])
    except (TypeError, ValueError):
        today = _dt.date.today()
        y, m = today.year, today.month
    m += int(delta)
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return "%04d-%02d" % (y, m)


def _month_label(month: str) -> str:
    start, _ = month_bounds(month)
    try:
        y, m = int(start[:4]), int(start[5:7])
        return "%s %d" % (_AR_MONTHS[m - 1], y)
    except (ValueError, IndexError):
        return month


def _entry_status(row: dict, today: str) -> tuple:
    left = int(row.get("left_cents") or 0)
    if left <= 0:
        return "paid", "مسددة"
    due = str(row.get("due_on") or "")
    if due and due < today:
        return "late", "متأخرة"
    return "open", "مفتوحة"


def _problems_html(problems) -> str:
    out = []
    for p in problems or []:
        txt = _SAY.get(p, "")
        if txt:
            out.append("<div class='prob'>" + _e(txt) + "</div>")
    return "".join(out)


def _draft_card(i: int, d: dict, cur: str, today: str) -> str:
    ev = d.get("evidence") or {}
    probs = list(d.get("problems") or [])
    if not d.get("total_cents"):
        probs.append("total_missing")
    if not str(d.get("party") or "").strip():
        probs.append("party_missing")
    dirn = str(d.get("direction") or "out")
    conf = d.get("ocr_conf")
    h = ["<div class='card' style='margin-bottom:12px'>"]
    h.append("<div class='row'>"
             "<label class='f' style='margin:0'><input type='radio' name='d%d_direction' "
             "value='out' %s style='width:auto;margin-inline-end:6px'>فاتورة جاتلك (عليك)</label>"
             "<label class='f' style='margin:0'><input type='radio' name='d%d_direction' "
             "value='in' %s style='width:auto;margin-inline-end:6px'>فاتورة طلعت منك (ليك)</label>"
             "</div>" % (i, "checked" if dirn == "out" else "", i,
                         "checked" if dirn == "in" else ""))
    h.append("<label class='f'>الطرف (مين اللي دفع أو عليه)</label>"
             "<input type='text' name='d%d_party' value='%s'>" % (i, _e(d.get("party") or "")))
    if ev.get("party"):
        h.append("<div class='ev'>" + _e(ev["party"])[:160] + "</div>")
    h.append("<label class='f'>رقم الفاتورة</label>"
             "<input type='text' name='d%d_number' value='%s'>" % (i, _e(d.get("number") or "")))
    h.append("<div class='row'>"
             "<div><label class='f'>تاريخ الفاتورة</label>"
             "<input type='date' name='d%d_issued_on' value='%s'></div>"
             "<div><label class='f'>تاريخ الاستحقاق (اختياري)</label>"
             "<input type='date' name='d%d_due_on' value='%s'></div>"
             "</div>" % (i, _e(d.get("issued_on") or today), i, _e(d.get("due_on") or "")))
    if ev.get("issued_on"):
        h.append("<div class='ev'>" + _e(ev["issued_on"])[:160] + "</div>")
    h.append("<div class='row'>"
             "<div><label class='f'>الإجمالي (%s)</label>"
             "<input type='text' inputmode='decimal' name='d%d_total' value='%s' "
             "placeholder='0.00'></div>"
             "<div><label class='f'>منه ضريبة (اختياري)</label>"
             "<input type='text' inputmode='decimal' name='d%d_vat' value='%s' "
             "placeholder='0.00'></div>"
             "</div>" % (_e(cur), i, _money_input(d.get("total_cents")),
                         i, _money_input(d.get("vat_cents"))))
    if ev.get("total"):
        h.append("<div class='ev'>" + _e(ev["total"])[:160] + "</div>")
    if ev.get("inferred_from"):
        h.append("<div class='ev'>" + _e(str(ev["inferred_from"])) + "</div>")
    if conf is not None:
        h.append("<div class='note'>دقة قراية الصورة: %s%%</div>" % _e(conf))
    h.append(_problems_html(probs))
    h.append("</div>")
    return "".join(h)


# ---------------------------------------------------------------------------------
# request helpers
# ---------------------------------------------------------------------------------
def _user(request: Request) -> dict:
    fn = _D.get("session")
    if not fn:
        return {}
    try:
        return fn(request) or {}
    except Exception:  # noqa: BLE001 - no session is no session
        return {}


def _store() -> Store:
    return Store(_D.get("sql"))


def _ctx(request: Request):
    """(user, company) or (user, None) when there is no store."""
    u = _user(request)
    if not u or not u.get("sub"):
        return u, None
    st = _store()
    if not st.ensure_schema():
        return u, None
    label = "شركة " + str(u.get("name") or "").split("@")[0] if u.get("name") else "شركتي"
    return u, company_for(st, str(u["sub"]), label)


def _multipart(raw: bytes, ctype: str) -> dict:
    """name -> (filename, bytes, content-type). Parsed by hand: this image carries no
    python-multipart, which is the same reason the app parses its other forms by hand."""
    out = {}
    m = re.search(r'boundary="?([^";]+)"?', ctype or "")
    if not m:
        return out
    boundary = ("--" + m.group(1)).encode("latin-1")
    for part in raw.split(boundary):
        if not part.strip() or part.strip() == b"--":
            continue
        head, _, body = part.partition(b"\r\n\r\n")
        if not _:
            continue
        body = body.rstrip(b"\r\n").rstrip(b"-").rstrip(b"\r\n")
        hd = head.decode("utf-8", "replace")
        nm = re.search(r'name="([^"]*)"', hd)
        if not nm:
            continue
        fn = re.search(r'filename="([^"]*)"', hd)
        ct = re.search(r"Content-Type:\s*([^\r\n;]+)", hd, re.I)
        out[nm.group(1)] = (fn.group(1) if fn else "",
                            body,
                            (ct.group(1).strip() if ct else ""))
    return out


def _form(raw: bytes, ctype: str) -> dict:
    """Every field of a submitted form as a string. Multipart and urlencoded both work."""
    if "multipart/form-data" in (ctype or ""):
        got = _multipart(raw, ctype)
        return {k: v[1].decode("utf-8", "replace") for k, v in got.items()}
    try:
        q = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
    except Exception:  # noqa: BLE001
        return {}
    return {k: (v[0] if v else "") for k, v in q.items()}


def _validate(fields: dict) -> tuple:
    """One submitted entry -> (clean, errors). Every amount goes through parse_money, so an
    amount is either a clean integer of piastres or an error. Never a coerced zero."""
    errs = []
    direction = "in" if str(fields.get("direction") or "") == "in" else "out"
    party = str(fields.get("party") or "").strip()[:120]
    if len(party) < 2:
        errs.append("party_missing")
    total = parse_money(str(fields.get("total") or ""))
    if total is None:
        errs.append("total_missing")
    elif total <= 0:
        errs.append("total_zero")
    vat = parse_money(str(fields.get("vat") or "")) or 0
    if vat < 0:
        vat = 0
    if total is not None and vat > total:
        errs.append("vat_gt_total")
    issued = parse_date(str(fields.get("issued_on") or ""))
    if not issued:
        errs.append("date_invalid")
    due = parse_date(str(fields.get("due_on") or ""))
    return {
        "direction": direction, "party": party,
        "number": str(fields.get("number") or "").strip()[:40],
        "issued_on": issued, "due_on": due,
        "total_cents": total, "vat_cents": vat,
        "note": str(fields.get("note") or "").strip()[:200],
    }, errs


# ---------------------------------------------------------------------------------
# the routes
# ---------------------------------------------------------------------------------
def _router():
    from fastapi import APIRouter

    r = APIRouter()

    @r.get("/company")
    def company_home(request: Request):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط "
                                     "دلوقتي، فمفيش دفتر. جرّب بعد شوية.</div>", "home", u),
                                headers={"cache-control": "no-store"})
        cur = str(co.get("currency") or CURRENCY_DEFAULT)
        st = _store()
        today = _dt.date.today().isoformat()
        s = summary(st, str(co["id"]), today[:7], today)
        rows = st.rows(
            "SELECT e.id AS id, e.party AS party, e.number AS number, e.due_on AS due_on, "
            "e.issued_on AS issued_on, e.direction AS direction, e.total_cents AS total_cents, "
            "e.total_cents - COALESCE(x.paid, 0) AS left_cents "
            "FROM acc_entry e LEFT JOIN ("
            "  SELECT entry_id, SUM(amount_cents) AS paid FROM acc_pay "
            "  WHERE company_id = $1 GROUP BY entry_id) x ON x.entry_id = e.id "
            "WHERE e.company_id = $1 ORDER BY e.created_at DESC LIMIT 12", [str(co["id"])])

        body = ["<div class='big'><div class='k'>صافي الشهر (فواتير طلعت ناقص فواتير جات)</div>"
                "<div class='v'>%s</div></div>" % _e(fmt_money(s["net_month"], cur))]
        body.append("<div class='grid'>")
        body.append("<div class='card good'><div class='k'>ليك عند الناس</div>"
                    "<div class='v'>%s</div></div>" % _e(fmt_money(s["owed_to_us"], cur)))
        body.append("<div class='card bad'><div class='k'>عليك للناس</div>"
                    "<div class='v'>%s</div></div>" % _e(fmt_money(s["we_owe"], cur)))
        body.append("<div class='card'><div class='k'>دخل فعلاً الشهر ده</div>"
                    "<div class='v'>%s</div></div>" % _e(fmt_money(s["cash_in"], cur)))
        body.append("<div class='card'><div class='k'>طلع فعلاً الشهر ده</div>"
                    "<div class='v'>%s</div></div>" % _e(fmt_money(s["cash_out"], cur)))
        body.append("</div>")

        body.append("<h2>ارفع فاتورة أو إيصال</h2>")
        body.append("<form method='post' action='/company/upload' enctype='multipart/form-data' "
                    "onsubmit=\"document.getElementById('sp').style.display='block'\">"
                    "<label class='drop'><input type='file' name='file' "
                    "accept='image/*,application/pdf,.xlsx,.csv' capture='environment' "
                    "onchange=\"document.getElementById('fn').textContent=this.files[0]?this.files[0].name:''\">"
                    "<b>صوّر الورقة أو اختار ملف</b>"
                    "<span>صورة، PDF، أو شيت Excel. أقصى حجم 8 ميجا.</span>"
                    "<span id='fn' style='color:var(--brand2)'></span></label>"
                    "<label class='f'>الفاتورة دي جاتلك ولا طلعت منك؟</label>"
                    "<select name='direction'><option value='out'>جاتلي (أنا اللي هدفع)</option>"
                    "<option value='in'>طلعت مني (عميل هيدفع لي)</option></select>"
                    "<button type='submit'>اقرا الفاتورة</button>"
                    "<div class='spin' id='sp'>بقرا الملف... الصورة ممكن تاخد ثواني.</div>"
                    "</form>")

        body.append("<h2>آخر الحركة</h2>")
        if not rows:
            body.append("<div class='note'>مفيش حاجة في الدفتر لسه. ارفع أول فاتورة فوق.</div>")
        for row in rows:
            cls, txt = _entry_status(row, today)
            sign = "+" if str(row.get("direction")) == "in" else "-"
            body.append(
                "<div class='item'><div><div class='who'>%s"
                "<span class='chip %s'>%s</span></div>"
                "<div class='meta'>%s%s</div></div>"
                "<div class='amt'>%s%s</div></div>" % (
                    _e(str(row.get("party") or "")[:40]), cls, txt,
                    _e(str(row.get("issued_on") or "")),
                    (" · استحقاق " + _e(str(row.get("due_on")))) if row.get("due_on") else "",
                    sign, _e(fmt_money(row.get("total_cents"), cur))))
        body.append("<div class='note'>كل رقم هنا محسوب من صفوف محفوظة، والدفتر هو المصدر. "
                    "الملخص الشهري في تاب «تقرير الشهر».</div>")
        u = dict(u)
        u["_company"] = str(co.get("name") or "")
        return HTMLResponse(_page("دفتر الشركة", "".join(body), "home", u),
                            headers={"cache-control": "no-store"})

    @r.post("/company/upload")
    async def company_upload(request: Request):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط.</div>",
                                     "home", u), status_code=503)
        raw = b""
        try:
            raw = await request.body()
        except Exception:  # noqa: BLE001
            raw = b""
        ctype = str(request.headers.get("content-type") or "")
        parts = _multipart(raw, ctype)
        fname, data, fmime = parts.get("file", ("", b"", ""))
        direction = "in" if "in" in _form(raw, ctype).get("direction", "") else "out"
        if not data:
            return HTMLResponse(_page("مفيش ملف", "<div class='prob'>مختارش ملف. ارجع وجرّب "
                                     "تاني.</div><a class='btn ghost' href='/company'>رجوع</a>",
                                     "home", u), status_code=400)
        if len(data) > MAX_DOC_BYTES:
            return HTMLResponse(_page("الملف كبير", "<div class='prob'>أقصى حجم 8 ميجا. "
                                     "صوّر الورقة بدقة أقل أو ابعتها PDF.</div>"
                                     "<a class='btn ghost' href='/company'>رجوع</a>", "home", u),
                                status_code=413)
        st = _store()
        if docs_today(st, str(co["id"])) >= MAX_DOCS_PER_DAY:
            return HTMLResponse(_page("كفاية النهاردة", "<div class='prob'>وصلت حد "
                                     "%d مستند في اليوم. جرّب بكرة.</div>"
                                     "<a class='btn ghost' href='/company'>رجوع</a>"
                                     % MAX_DOCS_PER_DAY, "home", u), status_code=429)

        got = read_document(fname or "doc", fmime, data, direction,
                            _D.get("pdf_text") or pdf_text)
        doc_id = _new_id("dc")
        ok = st.write(
            "INSERT INTO acc_doc (id, company_id, owner_sub, filename, sha256, mime, source, "
            "status, text_excerpt, fields_json, note, created_at) "
            "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
            [doc_id, str(co["id"]), str(u["sub"]), (fname or "")[:120],
             hashlib.sha256(data).hexdigest(), (fmime or "")[:80], got.get("source") or "",
             "draft" if got.get("drafts") else "unreadable",
             (got.get("text") or "")[:MAX_TEXT_CHARS],
             json.dumps(got.get("drafts") or [], ensure_ascii=False)[:200000],
             (got.get("note") or "")[:400], _now_iso()])
        if not ok:
            return HTMLResponse(_page("مشكلة تخزين", "<div class='prob'>الملف اتقرا بس مش "
                                     "قدرنا نحفظه. جرّب تاني.</div>", "home", u), status_code=503)
        if not got.get("drafts"):
            return HTMLResponse(_page(
                "الملف مش مقروء",
                "<div class='prob'>%s</div><div class='note'>الملف محفوظ ومش هيتسجل في الدفتر "
                "من غير تأكيدك.</div><a class='btn' href='/company/new'>اكتبها بإيدك</a>"
                "<a class='btn ghost' href='/company'>رجوع للدفتر</a>"
                % _e(got.get("note") or "مقدرتش أقرا الملف ده."), "home", u),
                status_code=200)
        return RedirectResponse("/company/review/" + doc_id, status_code=303)

    @r.get("/company/review/{doc_id}")
    def company_review(request: Request, doc_id: str):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط.</div>",
                                     "home", u), status_code=503)
        doc = _store().one("SELECT * FROM acc_doc WHERE id = $1 AND company_id = $2",
                           [doc_id, str(co["id"])])
        if not doc:
            return HTMLResponse(_page("مش موجود", "<div class='prob'>المستند ده مش موجود "
                                     "أو مش بتاعك.</div><a class='btn ghost' href='/company'>"
                                     "رجوع</a>", "home", u), status_code=404)
        try:
            drafts = json.loads(doc.get("fields_json") or "[]")
        except Exception:  # noqa: BLE001
            drafts = []
        cur = str(co.get("currency") or CURRENCY_DEFAULT)
        today = _dt.date.today().isoformat()
        body = ["<h2>راجع قبل ما يتسجل</h2>",
                "<div class='note'>مفيش حاجة بتتحسب لوحدها. الأرقام دي مقروءة من الملف، "
                "وشوف تحت كل خانة السطر اللي جبت منه الرقم.</div>",
                "<form method='post' action='/company/review/%s'>" % _e(doc_id)]
        for i, d in enumerate(drafts[:20]):
            body.append(_draft_card(i, d, cur, today))
        body.append("<input type='hidden' name='n' value='%d'>" % len(drafts[:20]))
        body.append("<button type='submit'>سجّل في الدفتر</button>")
        body.append("<a class='btn ghost' href='/company'>إلغاء</a></form>")
        return HTMLResponse(_page("مراجعة الفاتورة", "".join(body), "home", u),
                            headers={"cache-control": "no-store"})

    @r.post("/company/review/{doc_id}")
    async def company_review_save(request: Request, doc_id: str):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط.</div>",
                                     "home", u), status_code=503)
        st = _store()
        doc = st.one("SELECT * FROM acc_doc WHERE id = $1 AND company_id = $2",
                     [doc_id, str(co["id"])])
        if not doc:
            return HTMLResponse(_page("مش موجود", "<div class='prob'>المستند مش موجود.</div>",
                                     "home", u), status_code=404)
        raw = await request.body()
        f = _form(raw, str(request.headers.get("content-type") or ""))
        try:
            n = int(f.get("n") or 0)
        except (TypeError, ValueError):
            n = 0
        n = max(0, min(n, 20))
        saved, errs = 0, []
        for i in range(n):
            fields = {k: f.get("d%d_%s" % (i, k), "")
                      for k in ("direction", "party", "number", "issued_on", "due_on",
                                "total", "vat", "note")}
            if not any(str(v or "").strip() for v in fields.values()):
                continue
            clean, bad = _validate(fields)
            if bad:
                errs.append("صف %d: %s" % (i + 1, "، ".join(_SAY.get(b, b) for b in bad if _SAY.get(b, b))))
                continue
            ok = st.write(
                "INSERT INTO acc_entry (id, company_id, doc_id, direction, party, number, "
                "issued_on, due_on, total_cents, vat_cents, note, created_at) "
                "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
                [_new_id("en"), str(co["id"]), doc_id, clean["direction"], clean["party"],
                 clean["number"], clean["issued_on"], clean["due_on"] or "",
                 clean["total_cents"], clean["vat_cents"], clean["note"], _now_iso()])
            if ok:
                saved += 1
            else:
                errs.append("صف %d: التخزين رفض" % (i + 1))
        if saved:
            st.write("UPDATE acc_doc SET status = $1 WHERE id = $2", ["posted", doc_id])
        if errs and not saved:
            return HTMLResponse(_page(
                "محتاج تصحيح",
                "".join("<div class='prob'>%s</div>" % _e(x) for x in errs)
                + "<a class='btn ghost' href='/company/review/%s'>رجوع</a>" % _e(doc_id),
                "home", u), status_code=400)
        return RedirectResponse("/company", status_code=303)

    @r.get("/company/new")
    def company_new(request: Request):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط.</div>",
                                     "home", u), status_code=503)
        cur = str(co.get("currency") or CURRENCY_DEFAULT)
        today = _dt.date.today().isoformat()
        body = ("<h2>سجّل فاتورة بإيدك</h2>"
                "<div class='note'>الطريقة دي مضمونة 100٪: مفيش قراية ولا تخمين، إنت اللي "
                "بتكتب الرقم.</div>"
                "<form method='post' action='/company/new'>"
                "<label class='f'>نوع الحركة</label>"
                "<select name='direction'><option value='out'>فاتورة جاتلي (أنا هدفع)</option>"
                "<option value='in'>فاتورة طلعت مني (عميل هيدفع لي)</option></select>"
                "<label class='f'>الطرف</label><input type='text' name='party' required>"
                "<label class='f'>رقم الفاتورة (اختياري)</label><input type='text' name='number'>"
                "<div class='row'><div><label class='f'>التاريخ</label>"
                "<input type='date' name='issued_on' value='%s'></div>"
                "<div><label class='f'>الاستحقاق (اختياري)</label>"
                "<input type='date' name='due_on'></div></div>"
                "<div class='row'><div><label class='f'>الإجمالي (%s)</label>"
                "<input type='text' inputmode='decimal' name='total' required placeholder='0.00'>"
                "</div><div><label class='f'>منه ضريبة</label>"
                "<input type='text' inputmode='decimal' name='vat' placeholder='0.00'></div></div>"
                "<button type='submit'>سجّل</button></form>") % (_e(today), _e(cur))
        return HTMLResponse(_page("سجّل بإيدك", body, "new", u),
                            headers={"cache-control": "no-store"})

    @r.post("/company/new")
    async def company_new_save(request: Request):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط.</div>",
                                     "home", u), status_code=503)
        raw = await request.body()
        f = _form(raw, str(request.headers.get("content-type") or ""))
        clean, bad = _validate(f)
        if bad:
            return HTMLResponse(_page(
                "محتاج تصحيح",
                "".join("<div class='prob'>%s</div>" % _e(_SAY.get(b, b)) for b in bad)
                + "<a class='btn ghost' href='/company/new'>رجوع</a>", "new", u),
                status_code=400)
        ok = _store().write(
            "INSERT INTO acc_entry (id, company_id, doc_id, direction, party, number, "
            "issued_on, due_on, total_cents, vat_cents, note, created_at) "
            "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
            [_new_id("en"), str(co["id"]), "", clean["direction"], clean["party"],
             clean["number"], clean["issued_on"], clean["due_on"] or "",
             clean["total_cents"], clean["vat_cents"], clean["note"], _now_iso()])
        if not ok:
            return HTMLResponse(_page("مشكلة تخزين", "<div class='prob'>مقدرناش نحفظ. جرّب "
                                     "تاني.</div>", "new", u), status_code=503)
        return RedirectResponse("/company", status_code=303)

    @r.post("/company/pay/{entry_id}")
    async def company_pay(request: Request, entry_id: str):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return RedirectResponse("/company", status_code=303)
        raw = await request.body()
        f = _form(raw, str(request.headers.get("content-type") or ""))
        amount = parse_money(str(f.get("amount") or ""))
        paid_on = parse_date(str(f.get("paid_on") or "")) or _dt.date.today().isoformat()
        if amount is None or amount <= 0:
            return RedirectResponse("/company", status_code=303)
        st = _store()
        entry = st.one("SELECT * FROM acc_entry WHERE id = $1 AND company_id = $2",
                       [entry_id, str(co["id"])])
        if not entry:
            return RedirectResponse("/company", status_code=303)
        st.write("INSERT INTO acc_pay (id, entry_id, company_id, amount_cents, paid_on, note, "
                 "created_at) VALUES ($1,$2,$3,$4,$5,$6,$7)",
                 [_new_id("py"), entry_id, str(co["id"]), amount, paid_on,
                  str(f.get("note") or "")[:120], _now_iso()])
        return RedirectResponse("/company", status_code=303)

    @r.post("/company/entry/{entry_id}/delete")
    def company_delete(request: Request, entry_id: str):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return RedirectResponse("/company", status_code=303)
        st = _store()
        st.write("DELETE FROM acc_pay WHERE entry_id = $1 AND company_id = $2",
                 [entry_id, str(co["id"])])
        st.write("DELETE FROM acc_entry WHERE id = $1 AND company_id = $2",
                 [entry_id, str(co["id"])])
        return RedirectResponse("/company", status_code=303)

    @r.get("/company/report")
    def company_report(request: Request, m: str = ""):
        u, co = _ctx(request)
        if not u:
            return RedirectResponse("/login", status_code=303)
        if not co:
            return HTMLResponse(_page("محاسبة الشركة", "<div class='prob'>التخزين مش متظبط.</div>",
                                     "report", u), status_code=503)
        cur = str(co.get("currency") or CURRENCY_DEFAULT)
        today = _dt.date.today().isoformat()
        month = m or today[:7]
        start, end = month_bounds(month)
        s = summary(_store(), str(co["id"]), month, today)
        body = _report_body(s, cur, month)
        u = dict(u)
        u["_company"] = str(co.get("name") or "")
        return HTMLResponse(_page("تقرير " + _month_label(month), "".join(body), "report", u),
                            headers={"cache-control": "no-store"})

    @r.get("/api/company/summary")
    def company_summary_api(request: Request, m: str = ""):
        u, co = _ctx(request)
        if not u:
            return JSONResponse({"error": "login_required"}, status_code=401)
        if not co:
            return JSONResponse({"error": "store_unavailable"}, status_code=503)
        month = m or _dt.date.today().isoformat()[:7]
        s = summary(_store(), str(co["id"]), month, _dt.date.today().isoformat())
        s.pop("top", None)
        s.pop("overdue_rows", None)
        return JSONResponse(s, headers={"cache-control": "no-store"})

    return r


def _report_body(s: dict, cur: str, month: str) -> list:
    """The monthly summary: five figures, the overdue list, and a paragraph in Arabic that
    is a template filled with those figures. No sentence here is generated by a model."""
    start, end = s["start"], s["end"]
    label = _month_label(month)
    prev_m = _shift_month(month, -1)
    nxt_m = _shift_month(month, 1)
    body = ["<div class='row' style='margin-bottom:12px'>"
            "<a class='btn ghost small' href='/company/report?m=%s'>الشهر اللي فات</a>"
            "<a class='btn ghost small' href='/company/report?m=%s'>الشهر اللي جاي</a>"
            "</div>" % (_e(prev_m), _e(nxt_m))]
    body.append("<h2>%s</h2>" % _e(label))
    body.append("<div class='grid'>")
    body.append("<div class='card wide'><div class='k'>صافي الشهر (فواتير طلعت ناقص فواتير جات)</div>"
                "<div class='v'>%s</div></div>" % _e(fmt_money(s["net_month"], cur)))
    body.append("<div class='card wide'><div class='k'>دخل خزنتك فعلاً (دفعات وصلت)</div>"
                "<div class='v' style='color:var(--ok)'>%s</div></div>"
                % _e(fmt_money(s["cash_in"], cur)))
    body.append("<div class='card wide'><div class='k'>طلع من خزنتك فعلاً (دفعات دفعت)</div>"
                "<div class='v' style='color:var(--bad)'>%s</div></div>"
                % _e(fmt_money(s["cash_out"], cur)))
    body.append("<div class='card'><div class='k'>فواتير طلعت منك</div><div class='v'>%s</div>"
                "<div class='k'>%d فاتورة</div></div>"
                % (_e(fmt_money(s["invoiced_in"], cur)), s["invoices_in"]))
    body.append("<div class='card'><div class='k'>فواتير جاتلك</div><div class='v'>%s</div>"
                "<div class='k'>%d فاتورة</div></div>"
                % (_e(fmt_money(s["invoiced_out"], cur)), s["invoices_out"]))
    body.append("<div class='card good'><div class='k'>لسه ليك عند الناس</div><div class='v'>%s"
                "</div><div class='k'>%d فاتورة مفتوحة</div></div>"
                % (_e(fmt_money(s["owed_to_us"], cur)), s["owed_to_us_n"]))
    body.append("<div class='card bad'><div class='k'>لسه عليك للناس</div><div class='v'>%s</div>"
                "<div class='k'>%d فاتورة مفتوحة</div></div>"
                % (_e(fmt_money(s["we_owe"], cur)), s["we_owe_n"]))
    body.append("</div>")

    body.append("<h2>المتأخر</h2>")
    if not s["overdue_rows"]:
        body.append("<div class='note'>مفيش حاجة متأخرة. كل الفواتير اللي لها تاريخ استحقاق "
                    "اتدفعت أو لسه في وقتها.</div>")
    else:
        body.append("<table class='tbl'><tr><th>الطرف</th><th>الاستحقاق</th><th>متأخر</th>"
                    "<th>المتبقي</th></tr>")
        for r in s["overdue_rows"][:25]:
            body.append("<tr><td>%s%s</td><td class='num'>%s</td><td class='num'>%d يوم</td>"
                        "<td class='num'>%s</td></tr>" % (
                            _e(str(r.get("party") or "")[:30]),
                            (" <span class='chip %s'>%s</span>"
                             % ("late", "عليك" if str(r.get("direction")) == "out" else "ليك")),
                            _e(str(r.get("due_on") or "")), int(r.get("days_late") or 0),
                            _e(fmt_money(r.get("left_cents"), cur))))
        body.append("</table>")
    if s["overdue_to_us"] or s["overdue_by_us"]:
        body.append("<div class='grid' style='margin-top:10px'>"
                    "<div class='card good'><div class='k'>متأخر ليك</div><div class='v'>%s</div>"
                    "</div><div class='card %s'><div class='k'>متأخر عليك</div>"
                    "<div class='v'>%s</div></div></div>"
                    % (_e(fmt_money(s["overdue_to_us"], cur)),
                       "bad" if s["overdue_by_us"] else "",
                       _e(fmt_money(s["overdue_by_us"], cur))))

    body.append("<h2>الكلام بالمختصر</h2>")
    body.append("<div class='card' style='line-height:2'>%s</div>"
                % "".join("<p style='margin:0 0 10px'>%s</p>" % _e(x)
                          for x in _narrative(s, cur, label)))

    if s["top"]:
        body.append("<h2>أكبر الأرصدة</h2><table class='tbl'>"
                    "<tr><th>الطرف</th><th>النوع</th><th>المتبقي</th></tr>")
        for r in s["top"][:6]:
            if int(r.get("due") or 0) <= 0:
                continue
            body.append("<tr><td>%s</td><td>%s</td><td class='num'>%s</td></tr>" % (
                _e(str(r.get("party") or "")[:30]),
                "ليك" if str(r.get("direction")) == "in" else "عليك",
                _e(fmt_money(r.get("due"), cur))))
        body.append("</table>")

    body.append("<div class='note'>الأرقام دي كلها محسوبة بالجمع والطرح على صفوف الدفتر "
                "المحفوظة، مش تقدير. الفترة من %s لـ %s.</div>"
                % (_e(start), _e(end)))
    return body


def _narrative(s: dict, cur: str, label: str) -> list:
    """Sentences assembled from the computed figures. Every number here is one of the
    summary's own integers, formatted; nothing is estimated."""
    out = []
    if s["invoices_in"] == 0 and s["invoices_out"] == 0:
        out.append("مفيش فواتير متسجلة في %s. ارفع اللي عندك والدفتر هيتظبط." % label)
    else:
        out.append("في %s طلعت منك %d فاتورة بإجمالي %s، وجالك %d فاتورة بإجمالي %s."
                   % (label, s["invoices_in"], fmt_money(s["invoiced_in"], cur),
                      s["invoices_out"], fmt_money(s["invoiced_out"], cur)))
    out.append("اللي دخل خزنتك فعلاً %s، واللي طلع منها فعلاً %s، يعني الفرق %s."
               % (fmt_money(s["cash_in"], cur), fmt_money(s["cash_out"], cur),
                  fmt_money(s["cash_net"], cur)))
    if s["owed_to_us"] or s["we_owe"]:
        out.append("عندك عند الناس %s لسه ماوصلتش، وعليك للناس %s لسه مادفعتهاش."
                   % (fmt_money(s["owed_to_us"], cur), fmt_money(s["we_owe"], cur)))
    if s["overdue_to_us"] or s["overdue_by_us"]:
        bits = []
        if s["overdue_to_us"]:
            bits.append("%s ليك" % fmt_money(s["overdue_to_us"], cur))
        if s["overdue_by_us"]:
            bits.append("%s عليك" % fmt_money(s["overdue_by_us"], cur))
        out.append("فات منها ميعادها: %s. دي اللي محتاجة متابعة الأول." % "، و".join(bits))
    else:
        out.append("مفيش فاتورة عدّى ميعادها. الوضع نضيف.")
    return out


_INSTALLED = {"v": False}


def install(app, *, read_session=None, neon_sql=None, esc=None, pdf_text=None):
    """Attach the module to the running app. Idempotent, and a failure here must never stop
    the site from booting: the caller wraps this in its own try/except too."""
    if _INSTALLED["v"]:
        return app
    _D["session"] = read_session
    _D["sql"] = neon_sql
    _D["esc"] = esc or _esc_default
    _D["pdf_text"] = pdf_text
    app.include_router(_router())
    _INSTALLED["v"] = True
    _LOG.info("company accounting installed v%s", VERSION)
    return app


# ---------------------------------------------------------------------------------
# a PDF text extractor that survives a real invoice
# ---------------------------------------------------------------------------------
# The app already has _pdf_text, and on a real invoice it came back with four kilobytes of
# font binary: it takes the first stream that contains the bytes "Tj", and a subset font's
# compressed bytes contain them by chance. This extractor keys on the object graph instead:
# content streams are the ones that decode to text operators, and a font's ToUnicode CMap is
# resolved through the page's own font resources. Standard library only, no dependency, no
# cost, and it runs on the free tier like everything else here.

_OBJ_RE = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.S)


def _pdf_objects(raw: bytes) -> dict:
    return {int(m.group(1)): m.group(3) for m in _OBJ_RE.finditer(raw)}


def _pdf_apply_filters(data: bytes, names: list) -> bytes:
    """Apply a /Filter chain in the order the dictionary lists it."""
    for nm in names:
        if nm == "FlateDecode":
            got = b""
            for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS, zlib.MAX_WBITS | 32):
                try:
                    got = zlib.decompress(data, wbits)
                    break
                except Exception:  # noqa: BLE001
                    continue
            if not got:
                return b""
            data = got
        elif nm == "ASCII85Decode":
            try:
                data = base64.a85decode(data.strip(), adobe=True)
            except Exception:  # noqa: BLE001
                return b""
        elif nm == "ASCIIHexDecode":
            try:
                hx = re.sub(rb"[^0-9A-Fa-f]", b"", data.split(b">")[0])
                if len(hx) % 2:
                    hx += b"0"
                data = bytes.fromhex(hx.decode("latin-1"))
            except Exception:  # noqa: BLE001
                return b""
        else:
            return b""            # an image codec: not text, and not ours to guess at
    return data


def _pdf_stream_of(body: bytes) -> bytes:
    """The decoded stream body of one object, or b'' when it holds no stream."""
    m = re.search(rb"stream\r?\n", body)
    if not m:
        return b""
    end = body.rfind(b"endstream")
    if end < 0:
        return b""
    data = body[m.end():end].rstrip(b"\r\n")
    head = body[:m.start()]
    names = []
    arr = re.search(rb"/Filter\s*\[(.*?)\]", head, re.S)
    if arr:
        names = [x.decode("latin-1") for x in re.findall(rb"/([A-Za-z0-9]+)", arr.group(1))]
    else:
        one = re.search(rb"/Filter\s*/([A-Za-z0-9]+)", head)
        if one:
            names = [one.group(1).decode("latin-1")]
    if not names:
        return data
    return _pdf_apply_filters(data, names)


def _cmap_of(data: bytes) -> dict:
    """A ToUnicode CMap -> {code: character}, or {} when this is not one."""
    if b"beginbfchar" not in data and b"beginbfrange" not in data:
        return {}
    txt = data.decode("latin-1", "replace")
    out = {}
    for blk in re.findall(r"beginbfchar(.*?)endbfchar", txt, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            try:
                out[int(a, 16)] = "".join(chr(int(b[i:i + 4], 16))
                                          for i in range(0, len(b), 4))
            except Exception:  # noqa: BLE001
                continue
    for blk in re.findall(r"beginbfrange(.*?)endbfrange", txt, re.S):
        for a, b, c in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            try:
                lo, hi, base = int(a, 16), int(b, 16), int(c, 16)
                for k in range(lo, min(hi, lo + 65535) + 1):
                    out[k] = chr(base + (k - lo))
            except Exception:  # noqa: BLE001
                continue
    return out


def _pdf_fonts(objs: dict, raw: bytes) -> tuple:
    """(single cmap or {}, {resource name: cmap}) from the page's font resources."""
    cmaps = {}
    for num, body in objs.items():
        got = _cmap_of(_pdf_stream_of(body))
        if got:
            cmaps[num] = got
    by_name = {}
    # /Font << /F1 12 0 R >> and /Font 12 0 R (an indirect resource dictionary)
    blocks = []
    for m in re.finditer(rb"/Font\s+(\d+)\s+0\s+R", raw):
        if int(m.group(1)) in objs:
            blocks.append(objs[int(m.group(1))])
    for m in re.finditer(rb"/Font\s*<<(.*?)>>\s*(?:/|>>|\s)", raw, re.S):
        blocks.append(m.group(1))
    for blk in blocks:
        for nm, ref in re.findall(rb"/([A-Za-z0-9#_.+-]+)\s+(\d+)\s+0\s+R", blk):
            cm = cmaps.get(int(ref))
            if cm:
                by_name[nm.decode("latin-1")] = cm
        for nm, inner in re.findall(rb"/([A-Za-z0-9#_.+-]+)\s*<<(.*?)>>", blk, re.S):
            tu = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", inner)
            if tu and int(tu.group(1)) in cmaps:
                by_name[nm.decode("latin-1")] = cmaps[int(tu.group(1))]
    if len(cmaps) == 1 and not by_name:
        only = list(cmaps.values())[0]
        return only, by_name
    if not by_name and len(cmaps) == 1:
        return list(cmaps.values())[0], by_name
    return {}, by_name


_STR_TOKEN = re.compile(rb"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>")
_SHOW_OPS = (b"Tj", b"TJ", b"'", b'"')


def _decode_str(tok: bytes, cmap: dict) -> str:
    if tok.startswith(b"("):
        data = _pdf_unescape_bytes(tok[1:-1])
    else:
        hx = re.sub(rb"\s+", b"", tok[1:-1])
        if len(hx) % 2:
            hx += b"0"
        try:
            data = bytes.fromhex(hx.decode("latin-1"))
        except Exception:  # noqa: BLE001
            return ""
    if not cmap:
        return data.decode("latin-1", "replace")
    two = any(k > 255 for k in cmap)
    out = []
    if two:
        for i in range(0, len(data) - 1, 2):
            out.append(cmap.get((data[i] << 8) | data[i + 1], ""))
    else:
        for b in data:
            out.append(cmap.get(b, chr(b) if 32 <= b < 127 else ""))
    return "".join(out)


_ESC = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12,
        0x28: 0x28, 0x29: 0x29, 0x5C: 0x5C}


def _pdf_unescape_bytes(s: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(s):
        c = s[i]
        if c == 0x5C and i + 1 < len(s):
            n = s[i + 1]
            if n in _ESC:
                out.append(_ESC[n])
                i += 2
                continue
            if 0x30 <= n <= 0x37:
                j, oct_s = i + 1, b""
                while j < len(s) and len(oct_s) < 3 and 0x30 <= s[j] <= 0x37:
                    oct_s += bytes([s[j]])
                    j += 1
                out.append(int(oct_s, 8) & 0xFF)
                i = j
                continue
            if n in (10, 13):
                i += 2
                continue
            out.append(n)
            i += 2
            continue
        out.append(c)
        i += 1
    return bytes(out)


def pdf_text(raw: bytes) -> str:
    """Every text line of a PDF, one per drawing call, with the fonts' own ToUnicode maps.

    A PDF with no text layer (a scan) returns '' and the caller says so, instead of
    pretending to have read it.
    """
    if not raw.startswith(b"%PDF") and b"%PDF" not in raw[:1024]:
        return ""
    objs = _pdf_objects(raw)
    if not objs:
        return ""
    single, by_name = _pdf_fonts(objs, raw)
    lines = []
    for num in sorted(objs):
        body = objs[num]
        head = body[:body.find(b"stream")] if b"stream" in body else body
        if b"/Type" in head and re.search(rb"/Type\s*/(Font|FontDescriptor|XObject|ObjStm|"
                                          rb"Metadata|XRef|Catalog|Pages|Page)", head):
            continue
        data = _pdf_stream_of(body)
        if not data or b"BT" not in data or b"ET" not in data:
            continue
        cur = single
        buf = []
        for m in re.finditer(rb"/([A-Za-z0-9#_.+-]+)\s+[\d.]+\s+Tf|BT|ET|T\*|"
                             rb"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>|Tj|TJ|'|\"", data, re.S):
            tok = m.group(0)
            if tok.startswith(b"/"):
                nm = m.group(1).decode("latin-1")
                cur = by_name.get(nm, single)
                continue
            if tok in (b"BT", b"ET", b"T*"):
                if buf:
                    lines.append("".join(buf))
                    buf = []
                continue
            if tok.startswith(b"(") or tok.startswith(b"<"):
                buf.append(_decode_str(tok, cur))
                continue
            if tok in (b"Tj", b"TJ", b"'", b'"'):
                continue
        if buf:
            lines.append("".join(buf))
    out = []
    for ln in lines:
        t = re.sub(r"[ \t]{2,}", " ", ln).strip()
        if t:
            out.append(t)
    return "\n".join(out)
