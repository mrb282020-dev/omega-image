#!/usr/bin/env python3
"""leakwatch - locate exposed credentials in public git repositories and report
the location only.

Never stores, prints, logs or transmits the value of a key. Never contacts a
provider with a found key. See safe.py for how that is enforced structurally.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import safe
from detectors import DETECTORS, LOW_CONFIDENCE, UNION_PATTERN

VERSION = "1.6.0"
COMPILED = [(d, re.compile(d.regex)) for d in DETECTORS]

AR_LABELS = {
    "aws_access_key_id": "مفتاح AWS",
    "aws_secret_key": "المفتاح السري لـ AWS",
    "github_token": "توكن GitHub",
    "github_fine_grained": "توكن GitHub",
    "openai_key": "مفتاح OpenAI",
    "anthropic_key": "مفتاح Anthropic",
    "google_api_key": "مفتاح Google API",
    "stripe_live_key": "مفتاح Stripe الحقيقي",
    "sendgrid_key": "مفتاح SendGrid",
    "twilio_key": "مفتاح Twilio",
    "mailgun_key": "مفتاح Mailgun",
    "slack_token": "توكن Slack",
    "slack_webhook": "رابط webhook لـ Slack",
    "huggingface_token": "توكن Hugging Face",
    "telegram_bot_token": "توكن بوت Telegram",
    "private_key_block": "مفتاح خاص",
    "db_connection_string": "رابط قاعدة بيانات فيه كلمة مرور",
    "generic_assignment": "بيانات دخول مكتوبة في الكود",
}

MSG_EN_LIVE = ("Hi — {path} still has a hardcoded {label} in the code. "
               "Worth revoking and rotating it, then purging it from git history.")
MSG_EN_HIST = ("Hi — {path} had a hardcoded {label} committed to it in {date}. "
               "It is gone from the current code but still sits in the history, "
               "so revoking it and purging that commit is worth doing.")

PLACEHOLDERS = ("example", "sample", "dummy", "placeholder", "changeme", "change_me",
                "your_", "your-", "yourkey", "xxx", "redacted", "fake", "insert",
                "<", ">", "{{", "}}", "${", "%s", "...", "foobar", "lorem",
                "1234567890", "aaaaaa", "000000", "abcdef0123456789", "todo",
                "test", "invalid", "notreal", "not_real", "abcdefghijklmnop",
                "qwerty", "secret123", "password123")
EXAMPLE_PATH_PARTS = ("example", "sample", "fixture", "/test", "test/", "tests/",
                      "test_", "_test.", "spec/", "_spec.", "demo/", "docs/", "doc/",
                      "tutorial", "sandbox", "mock", "stub", "playground", "/fake",
                      "dummy", "template", "skeleton", "evals/", "/evals", "eval/",
                      "benchmark", "conftest", "_tests.", ".test.", ".spec.",
                      "testdata", "/mock", "/stub")

# A directory of captured results is a scanner's output, not somebody's leak.
CAPTURE_DIRS = ("responses/", "captured/", "capture/", "dumps/", "dump/",
                "scraped/", "scrape/", "crawled/", "crawl_output/", "api_keys_json/",
                "found_keys/", "leaked_keys/", "scan_results/", "scan_output/")
CAPTURE_FILE = re.compile(
    r"(^|/)(api[_-]?keys?|keys|secrets|leaks|found[_-]?keys?|key[_-]?dump)"
    r"[^/]*\.(json|jsonl|csv|txt|log|ndjson)$", re.I)

SOURCE_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rb", ".go",
              ".rs", ".php", ".java", ".kt", ".cs", ".swift", ".c", ".h", ".cpp",
              ".hpp", ".sh", ".bash", ".zsh", ".pl", ".lua", ".scala", ".ex", ".exs")
DOC_EXT = (".md", ".markdown", ".rst", ".txt", ".adoc", ".org")
CONFIG_EXAMPLE_MARKERS = (".example", ".sample", ".template", ".dist", ".exp",
                          ".defaults", ".bak", "example.")


CLIENT_PUBLIC_MARKERS = ("client/", "frontend/", "public/", "/web/", "/www/",
                         ".jsx", ".tsx", ".html", ".htm", "firebase",
                         ".js", ".mjs", ".vue", ".svelte")
# ...unless the file is plainly server code, where the same key is a real secret.
SERVER_PATH_MARKERS = ("server/", "backend/", "api/", "functions/", "lambda/",
                       "workers/", "serverless/", "services/")


def is_client_public(f) -> bool:
    """A Google API key shipped in browser code is restricted by referrer, not
    secret: it is how every Firebase web app works. Only a server-side key is a
    leak."""
    if f["kind"] != "google_api_key":
        return False
    low = f["path"].lower()
    if any(t in low for t in SERVER_PATH_MARKERS):
        return False
    return any(t in low for t in CLIENT_PUBLIC_MARKERS)


def is_capture(path: str) -> bool:
    """A file whose job is to hold captured or scraped results."""
    low = path.lower()
    if any(d in low for d in CAPTURE_DIRS):
        return True
    return bool(CAPTURE_FILE.search(low))


def file_role(path: str) -> str:
    """What the file is for: does a person run it, or is it a page of prose?"""
    low = path.lower()
    name = low.rsplit("/", 1)[-1]
    if any(m in name for m in CONFIG_EXAMPLE_MARKERS):
        return "config-example"
    if low.endswith(DOC_EXT):
        return "doc"
    if low.endswith(".ipynb"):
        return "notebook"
    if name in (".env", "env") or name.startswith(".env."):
        return "source" if not any(m in name for m in CONFIG_EXAMPLE_MARKERS) else "config-example"
    if low.endswith(SOURCE_EXT):
        return "source"
    if low.endswith((".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".json", ".properties")):
        return "config"
    return "other"
VENDOR_PATH_PARTS = ("node_modules/", "/vendor/", "/dist/", "/build/",
                     ".min.js", "package-lock.json", "yarn.lock", "poetry.lock",
                     "venv/", ".venv/", "site-packages/", "third_party/",
                     "bower_components/", "/lib/python", ".tox/", "__pycache__/")

# Defaults that mean "a local dev database", not a leaked production password.
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "db", "database", "postgres",
               "postgresql", "mysql", "mariadb", "redis", "mongo", "mongodb",
               "host", "hostname", "example.com", "example.org", "yourserver"}
WEAK_USERS = {"postgres", "root", "admin", "user", "username", "mysql", "mongo",
              "redis", "test", "guest", "db", "database", "sa"}
WEAK_PASSWORDS = {"postgres", "root", "admin", "password", "pass", "secret",
                  "test", "changeme", "123456", "1234", "example", "mypassword",
                  "yourpassword", "dbpassword", "passw0rd"}


def is_local_dev_conn(value: str) -> bool:
    """postgres://postgres:postgres@db:5432 is a compose file, not a leak."""
    m = re.match(r"^[a-z+]+://([^:@/ ]{1,40}):([^@/ ]{4,80})@([A-Za-z0-9.-]+)", value)
    if not m:
        return False
    user, password, host = m.group(1).lower(), m.group(2).lower(), m.group(3).lower()
    if host in LOCAL_HOSTS or "." not in host:
        return True
    if user in WEAK_USERS and password in WEAK_PASSWORDS:
        return True
    return False


# Things that are not worth a message to a stranger, however the score adds up.
BUILD_ARTIFACT_PARTS = (".js.map", ".css.map", "/static/chunks/", ".min.js",
                        "/dist/", "/build/", "/bundle.", "-bundle.js")
EXAMPLE_FILE_MARKERS = (".example", ".sample", ".template", ".dist", ".ejemplo",
                        ".env.example", ".env.sample", ".env.template")


def drop_reason(f):
    """Why this finding should not reach the report at all, or None.

    Low confidence is for a real credential in a weaker place. These are not
    weaker: an example the repository publishes on purpose, a build artifact,
    a test fixture and a browser key are all things the owner is right about.
    """
    low = f["path"].lower()
    name = low.rsplit("/", 1)[-1]
    if any(t in low for t in BUILD_ARTIFACT_PARTS):
        return "build artifact"
    if any(m in name for m in EXAMPLE_FILE_MARKERS):
        return "published example"
    if f["kind"] == "google_api_key" and is_client_public(f):
        return "browser key, public by design"
    if any(t in low for t in ("/tests/", "tests/", "/test/", "/fixtures/", "testdata/",
                              "/evals/", "/benchmark/", "conftest", "_spec.", ".spec.",
                              "_test.", ".test.", "/mock/", "/stub/")):
        return "test fixture"
    return None


# ---------------------------------------------------------------- detection

def shannon(s: str) -> float:
    if not s:
        return 0.0
    counts = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    n = float(len(s))
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def detect_line(redactor, text: str, path: str):
    """Return [(kind, fingerprint, value_len)]. The value stays in this frame."""
    hits = []
    low_path = path.lower()
    if is_capture(path):
        return []
    example_path = any(p in low_path for p in EXAMPLE_PATH_PARTS)
    for det, rx in COMPILED:
        for m in rx.finditer(text):
            value = m.group(0)                      # <- local only
            probe = value
            if det.kind == "db_connection_string":
                mm = re.match(r"^[a-z+]+://([^@]+)@", value)
                if mm:
                    probe = mm.group(1)             # only the user:pass part
            low = probe.lower()
            if any(p in low for p in PLACEHOLDERS):
                continue
            if det.kind in LOW_CONFIDENCE:
                if example_path or len(value) < 24 or shannon(value) < 3.5:
                    continue
            elif shannon(value) < (3.0 if det.tier == "paid" else 3.5):
                continue
            if det.kind == "db_connection_string" and is_local_dev_conn(value):
                continue
            hits.append((det.kind, redactor.fingerprint(det.kind, value), len(value)))
            del value
    return hits


# ---------------------------------------------------------------------- git

# 3.5.467 (Main 06:13): the child gets a small fixed environment, never the service's. ffmpeg,
# ffprobe, tesseract and git have no reason to see a single secret this process holds.
_SAFE_ENV = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
             "HOME": "/tmp", "TMPDIR": "/tmp", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
             "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}


def run(cmd, cwd=None, timeout=600):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          errors="replace", timeout=timeout, env=_SAFE_ENV)


def repo_identity(slug: str):
    """(display name, web url) for either owner/name or a full git url."""
    if "://" in slug:
        web = slug[:-4] if slug.endswith(".git") else slug
        parts = web.rstrip("/").split("/")
        return "/".join(parts[-2:]), web
    return slug, "https://github.com/%s" % slug


def clone(slug: str, dest: str, timeout: int = 600):
    url = slug if "://" in slug else "https://github.com/%s.git" % slug
    r = run(["git", "clone", "--bare", "--quiet", "--no-tags", url, dest], timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "").strip().splitlines()[-1:] or ["clone failed"])[0]


def head_sha(repo_dir: str) -> str:
    r = run(["git", "-C", repo_dir, "rev-parse", "HEAD"])
    return r.stdout.strip()


def head_hits(redactor, repo_dir: str, sha: str):
    """{(path, kind, fp): line} for the tree at HEAD."""
    out = {}
    patfile = os.path.join(repo_dir, "..", "leakwatch-patterns.txt")
    with open(patfile, "w") as fh:
        fh.write(UNION_PATTERN + "\n")
    r = run(["git", "-C", repo_dir, "grep", "-n", "-I", "-E", "-f", patfile, sha])
    for line in (r.stdout or "").splitlines():
        m = re.match(r"^[0-9a-f]{7,40}:(.+?):(\d+):(.*)$", line)
        if not m:
            continue
        path, lineno, content = m.group(1).strip(), int(m.group(2)), m.group(3)
        if any(v in "/" + path.lower() for v in VENDOR_PATH_PARTS):
            continue
        for kind, fp, vlen in detect_line(redactor, content, path):
            out.setdefault((path, kind, fp), lineno)
    return out


def history_hits(redactor, repo_dir: str, max_commits: int, max_bytes: int = 200_000_000):
    """{(path, kind, fp): {first_commit, first_date, last_commit, last_date, value_len}}

    Streams the log through a pipe and stops at max_bytes, so a repository with a
    huge history cannot exhaust memory the way reading it whole would.
    """
    cmd = ["git", "-C", repo_dir, "log", "--all", "--no-merges", "-p",
           "--no-color", "--no-ext-diff", "--unified=0",
           "--max-count=%d" % max_commits,
           "--format=%x01%H%x01%aI%x01%s"]
    found = {}
    sha = date = None
    path = None
    lineno = 0
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, errors="replace", bufsize=1, env=_SAFE_ENV)
    consumed = 0
    for line in iter(proc.stdout.readline, ""):
        consumed += len(line)
        if consumed > max_bytes:
            proc.kill()
            break
        if line.startswith("\x01"):
            parts = line[1:].split("\x01")
            sha = parts[0]
            date = (parts[1] or "")[:10]
            continue
        if line.startswith("+++ b/"):
            path = line[6:].strip()
            continue
        if line.startswith("+++ "):
            path = None
            continue
        if line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            lineno = int(m.group(1)) if m else 0
            continue
        if line.startswith("+") and path:
            content = line[1:]
            lineno += 1
            if any(v in "/" + path.lower() for v in VENDOR_PATH_PARTS):
                continue
            for kind, fp, vlen in detect_line(redactor, content, path):
                key = (path, kind, fp)
                rec = found.get(key)
                if rec is None:
                    found[key] = {"first_commit": sha, "first_date": date,
                                  "last_commit": sha, "last_date": date,
                                  "value_len": vlen, "line": lineno}
                else:
                    rec["last_commit"] = sha
                    rec["last_date"] = date
    try:
        proc.stdout.close()
    except Exception:
        pass
    proc.wait(timeout=30)
    return found


# ----------------------------------------------------------------- metadata

def repo_meta(slug: str, token: str = "", cache_path: str = ""):
    cache = {}
    if cache_path and os.path.exists(cache_path):
        try:
            cache = json.load(open(cache_path))
        except Exception:
            cache = {}
    if "://" in slug:
        return {"full_name": repo_identity(slug)[0]}
    if slug in cache:
        return cache[slug]
    req = urllib.request.Request("https://api.github.com/repos/" + slug)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "leakwatch/%s" % VERSION)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    meta = {"full_name": slug}
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            d = json.load(resp)
        meta.update({
            "full_name": d.get("full_name", slug),
            "size_kb": d.get("size", 0),
            "stars": d.get("stargazers_count", 0),
            "forks": d.get("forks_count", 0),
            "pushed_at": d.get("pushed_at") or "",
            "created_at": d.get("created_at") or "",
            "archived": bool(d.get("archived")),
            "language": d.get("language") or "",
            "description": d.get("description") or "",
            "owner_type": (d.get("owner") or {}).get("type", ""),
        })
    except urllib.error.HTTPError as e:
        meta["error"] = "HTTP %s" % e.code
    except Exception as e:
        meta["error"] = str(e)[:80]
    if cache_path:
        cache[slug] = meta
        try:
            json.dump(cache, open(cache_path, "w"))
        except Exception:
            pass
    return meta


# ------------------------------------------------------------------ ranking

def days_since(iso: str):
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0
    except Exception:
        return None


def score(f, meta: dict) -> int:
    s = 0
    s += 40 if f["live_at_head"] else 0
    s += int(next((d.weight for d in DETECTORS if d.kind == f["kind"]), 2) * 1.5)

    pushed = days_since(meta.get("pushed_at", ""))
    if pushed is not None:
        s += 25 if pushed <= 90 else 12 if pushed <= 365 else 5 if pushed <= 730 else 0
    stars = meta.get("stars", 0) or 0
    s += 15 if stars >= 1000 else 10 if stars >= 100 else 6 if stars >= 10 else 3 if stars >= 1 else 0
    if (meta.get("forks", 0) or 0) >= 10:
        s += 5
    if meta.get("archived"):
        s -= 15
    matches = f.get("repo_matches") or 0
    if matches >= 20:
        s -= 12
    elif matches >= 8:
        s -= 6

    committed = days_since(f.get("commit_date", ""))
    if committed is not None:
        s += 10 if committed <= 30 else 5 if committed <= 180 else 1 if committed <= 730 else 0

    low = f["path"].lower()
    if any(p in low for p in EXAMPLE_PATH_PARTS):
        s -= 18
    if low.endswith((".md", ".txt", ".rst")):
        s -= 10
    if "docker-compose" in low or (low.endswith((".yml", ".yaml")) and ".env" not in low):
        s -= 12
    if ".env.example" in low or ".env.exp" in low or ".env.sample" in low or ".env.template" in low:
        s -= 20
    repeats = f.get("value_repeats", 1)
    example = any(p in low for p in EXAMPLE_PATH_PARTS)
    if repeats >= 4:
        s -= 20
    elif example and repeats >= 3:
        s -= 22
    elif example and repeats == 2:
        s -= 8
    if f.get("line_kinds", 1) >= 2:
        s -= 18
    if any(w in low for w in ("detector", "scanner", "/scan", "secrets_", "leakwatch")):
        s -= 15
    desc = ((meta.get("description") or "") + " " + (meta.get("full_name") or "")).lower()
    if any(w in desc for w in ("secret scan", "secrets scan", "scan for secrets",
                               "credential scan", "detect secret", "secret detect",
                               "leak detect", "api key scan", "apikey scan",
                               "gitleaks", "trufflehog", "secret hunting")):
        s -= 25
    if f["kind"] in LOW_CONFIDENCE:
        s -= 12
    if is_client_public(f):
        s -= 25
    role = file_role(f["path"])
    if role == "doc":
        s -= 25
    elif role == "config-example":
        s -= 30
    elif role == "notebook":
        s -= 10
    elif role == "other":
        s -= 8
    return s


def confidence(f) -> str:
    low = f["path"].lower()
    example = any(p in low for p in EXAMPLE_PATH_PARTS)
    tier = next((d.tier for d in DETECTORS if d.kind == f["kind"]), "standard")
    role = file_role(f["path"])
    if is_client_public(f):
        return "low"
    # a doc or a config example never counts, however the score adds up
    if role in ("doc", "config-example"):
        return "low"
    # anything sitting in tests, fixtures, evals or examples is low, full stop
    if example:
        return "low"
    if (tier == "paid" and f["live_at_head"] and role == "source"
            and f["value_len"] >= 30 and f.get("line_kinds", 1) == 1):
        return "high"
    if tier == "paid" and role in ("source", "config", "notebook"):
        return "medium"
    return "low"


# ------------------------------------------------------------------ scanning

def scan_repo(redactor, slug: str, workdir: str, history: bool, max_commits: int):
    dest = os.path.join(workdir, slug.replace("/", "__") + ".git")
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    clone(slug, dest)
    sha = head_sha(dest)
    head = head_hits(redactor, dest, sha)
    hist = history_hits(redactor, dest, max_commits) if history else {}

    findings = []
    keys = set(head) | set(hist)
    for key in keys:
        path, kind, fp = key
        rec = hist.get(key, {})
        live = key in head
        label = next((d.label for d in DETECTORS if d.kind == kind), kind)
        findings.append({
            "repo": slug,
            "path": path,
            "line": head.get(key, 0) if live else rec.get("line", 0),
            "kind": kind,
            "label": label,
            "fingerprint": fp,
            "value_len": rec.get("value_len", 0),
            "live_at_head": live,
            "commit": rec.get("first_commit", sha),
            "commit_date": rec.get("first_date", ""),
            "last_commit": rec.get("last_commit", sha),
            "last_commit_date": rec.get("last_date", ""),
            "head_sha": sha,
        })
    deduped, seen_loc = [], set()
    for f in findings:
        loc = (f["path"], f["kind"], f["line"] if f["live_at_head"] else f["commit"])
        if loc in seen_loc:
            continue
        seen_loc.add(loc)
        deduped.append(f)
    findings = deduped
    counts = {}
    for f in findings:
        counts[f["fingerprint"]] = counts.get(f["fingerprint"], 0) + 1
    line_kinds = {}
    for f in findings:
        if f["live_at_head"] and f["kind"] not in LOW_CONFIDENCE:
            k = (f["path"], f["line"])
            line_kinds.setdefault(k, set()).add(f["kind"])
    for f in findings:
        f["value_repeats"] = counts[f["fingerprint"]]
        f["line_kinds"] = len(line_kinds.get((f["path"], f["line"]), {f["kind"]}))
    shutil.rmtree(dest, ignore_errors=True)
    return findings


def scan(redactor, repos, history=True, max_commits=2000, per_repo_cap=6,
         token="", cache_path="", max_mb=150, provenance=None, log=print):
    workdir = tempfile.mkdtemp(prefix="leakwatch-")
    all_findings = []
    try:
        for slug in repos:
            try:
                meta = repo_meta(slug, token, cache_path)
                size_mb = (meta.get("size_kb") or 0) / 1024.0
                if max_mb and size_mb > max_mb:
                    log("  skipped %s: %.0f MB, over the %d MB cap" % (slug, size_mb, max_mb))
                    continue
                log("scanning %s ..." % slug)
                fs = scan_repo(redactor, slug, workdir, history, max_commits)
            except Exception as e:
                log("  skipped %s: %s" % (slug, str(e)[:120]))
                continue
            prov = (provenance or {}).get(slug, {})
            for f in fs:
                f["queries"] = prov.get("queries", [])
                f["repo_matches"] = prov.get("matches", 0)
                f["meta"] = {k: meta.get(k) for k in
                             ("full_name", "stars", "forks", "pushed_at", "archived", "language")}
                f["score"] = score(f, meta)
            fs.sort(key=lambda f: -f["score"])
            if len(fs) > per_repo_cap:
                log("  %s: %d findings, keeping top %d" % (slug, len(fs), per_repo_cap))
                fs = fs[:per_repo_cap]
            else:
                log("  %s: %d findings" % (slug, len(fs)))
            all_findings.extend(fs)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    all_findings.sort(key=lambda f: -f["score"])
    return all_findings


# ------------------------------------------------------------------ messages

def messages(f):
    """Return (english, arabic_parts). Arabic is split so Latin runs can be
    wrapped in <bdi> and keep their order inside a right-to-left paragraph."""
    ar = AR_LABELS.get(f["kind"], f["label"])
    date = pretty_date(f["commit_date"]) or "the last commit"
    if f["live_at_head"]:
        en = MSG_EN_LIVE.format(path=f["path"], label=f["label"])
        parts = [("t", "مرحبًا، الملف "), ("l", f["path"]),
                 ("t", " لا يزال يحتوي على "), ("t", ar),
                 ("t", " داخل الكود. يُفضّل إبطال المفتاح واستبداله، ثم حذفه من تاريخ "),
                 ("l", "git"), ("t", ".")]
    else:
        en = MSG_EN_HIST.format(path=f["path"], label=f["label"], date=date)
        parts = [("t", "مرحبًا، الملف "), ("l", f["path"]),
                 ("t", " كان يحتوي على "), ("t", ar),
                 ("t", " في كوميت بتاريخ "), ("l", date),
                 ("t", ". أُزيل من الكود الحالي لكنه ما زال في السجل، فيُفضّل إبطاله وحذف الكوميت من السجل.")]
    return en, [{"t": t, "v": v} for t, v in parts]


AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
             "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def pretty_date_ar(iso):
    if not iso:
        return ""
    try:
        d = datetime.strptime(iso[:10], "%Y-%m-%d")
        return "%d %s %d" % (d.day, AR_MONTHS[d.month - 1], d.year)
    except Exception:
        return iso[:10]


def pretty_date(iso):
    if not iso:
        return ""
    try:
        return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%-d %b %Y")
    except Exception:
        return iso[:10]


def blob_url(f):
    display, web = repo_identity(f["repo"])
    if "://" in f["repo"]:
        sep = "/-/blob/" if "gitlab" in web else "/blob/"
        sha = f["head_sha"] if f["live_at_head"] else f["commit"]
        return "%s%s%s/%s#L%d" % (web, sep, sha, f["path"], f["line"])
    if f["live_at_head"]:
        return "https://github.com/%s/blob/%s/%s#L%d" % (f["repo"], f["head_sha"], f["path"], f["line"])
    return "https://github.com/%s/blob/%s/%s#L%d" % (f["repo"], f["commit"], f["path"], f["line"])


def commit_url(f):
    display, web = repo_identity(f["repo"])
    if "://" in f["repo"]:
        return "%s%s%s" % (web, "/-/commit/" if "gitlab" in web else "/commit/", f["commit"])
    return "https://github.com/%s/commit/%s" % (f["repo"], f["commit"])


# Kinds whose value genuinely spans several lines: one connection string over
# three lines is one secret, while three keys on three lines of a .env are three.
MULTILINE_KINDS = {"db_connection_string", "private_key_block"}


def _better(a, b):
    """Which of two sightings of one secret speaks for the group: a live one
    beats a history-only one, then the higher score."""
    return (a["live_at_head"], a["score"]) >= (b["live_at_head"], b["score"])


def collapse(findings):
    """One credential is one block. A connection string split over three lines,
    or the same webhook copied into two files, is still one thing to fix."""
    clusters = []
    for f in sorted(findings, key=lambda f: (f["repo"], f["path"], f["kind"], f["line"])):
        prev = clusters[-1] if clusters else None
        if prev:
            same_place = (f["repo"], f["path"], f["kind"]) == (prev["repo"], prev["path"], prev["kind"])
            close = abs(f["line"] - prev["line"]) <= 5
            # only kinds whose value really spans lines are merged by adjacency;
            # three keys on three lines of a .env are three secrets
            if same_place and close and f["kind"] in MULTILINE_KINDS:
                prev.setdefault("near_lines", []).append(f["line"])
                if _better(f, prev):
                    f.setdefault("near_lines", []).extend(prev.get("near_lines", []))
                    clusters[-1] = f
                continue
        clusters.append(f)
    by_secret = {}
    for f in clusters:
        k = (f["repo"], f["fingerprint"])
        keep = by_secret.get(k)
        if keep is None:
            by_secret[k] = f
            continue
        if _better(f, keep):
            f["also_in"] = keep.get("also_in", 0) + 1
            f.setdefault("near_lines", []).extend(keep.get("near_lines", []))
            by_secret[k] = f
        else:
            keep["also_in"] = keep.get("also_in", 0) + 1
            keep.setdefault("near_lines", []).extend(f.get("near_lines", []))
    return list(by_secret.values())


def enrich(findings):
    findings = collapse(findings)
    kept, dropped = [], {}
    for f in findings:
        why = drop_reason(f)
        if why:
            dropped[why] = dropped.get(why, 0) + 1
            continue
        kept.append(f)
    findings = kept
    order = {"high": 0, "medium": 1, "low": 2}
    findings = sorted(findings, key=lambda f: (order.get(confidence(f), 3), -f.get("score", 0)))
    out = []
    for i, f in enumerate(findings, 1):
        f = dict(f)
        f["rank"] = i
        f["label"] = next((d.label for d in DETECTORS if d.kind == f["kind"]), f["label"])
        f["blob_url"] = blob_url(f)
        f["commit_url"] = commit_url(f)
        f["repo_url"] = repo_identity(f["repo"])[1]
        f["msg_en"], f["msg_ar"] = messages(f)
        f["confidence"] = confidence(f)
        out.append(f)
    enrich.dropped = dropped
    return out


enrich.dropped = {}


# ------------------------------------------------------------------- output

def write_json(findings, path):
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "count": len(findings), "findings": findings}
    with open(path, "w") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    return path


def write_ts(findings, path, shown, total, extra=None):
    extra = extra or {}
    rows = []
    for f in findings:
        m = f.get("meta") or {}
        rows.append({
            "rank": f["rank"],
            "repo": f["repo"],
            "repoUrl": f["repo_url"],
            "kind": f["kind"],
            "label": f["label"],
            "labelAr": AR_LABELS.get(f["kind"], f["label"]),
            "path": f["path"],
            "line": f["line"],
            "blobUrl": f["blob_url"],
            "commitUrl": f["commit_url"],
            "commit": f["commit"][:7],
            "commitDate": pretty_date(f["commit_date"]),
            "commitDateAr": pretty_date_ar(f["commit_date"]),
            "liveAtHead": f["live_at_head"],
            "confidence": f["confidence"],
            "stars": m.get("stars") or 0,
            "forks": m.get("forks") or 0,
            "pushedAt": pretty_date((m.get("pushed_at") or "")[:10]),
            "pushedAtAr": pretty_date_ar((m.get("pushed_at") or "")[:10]),
            "queries": f.get("queries", []),
            "queryAr": "، ".join(query_label_ar(q) for q in f.get("queries", [])),
            "alsoIn": f.get("also_in", 0),
            "msgEn": f["msg_en"],
            "msgAr": f["msg_ar"],
        })
    head = ["export type Finding = {",
            "  rank: number; repo: string; repoUrl: string; kind: string; label: string; labelAr: string;",
            "  path: string; line: number; blobUrl: string; commitUrl: string; commit: string;",
            "  commitDate: string; commitDateAr: string; liveAtHead: boolean; confidence: string;",
            "  stars: number; forks: number; pushedAt: string; pushedAtAr: string; queries: string[]; queryAr: string; alsoIn: number; msgEn: string;",
            "  msgAr: { t: string; v: string }[];",
            "};", ""]
    with open(path, "w") as fh:
        fh.write("// generated by leakwatch %s - locations only, no key values\n" % VERSION)
        fh.write("\n".join(head) + "\n")
        fh.write("export const meta = %s;\n\n" % json.dumps(
            {"shown": shown, "total": total, **extra}, ensure_ascii=False, indent=2))
        fh.write("export const findings: Finding[] = %s;\n" % json.dumps(rows, indent=2, ensure_ascii=False))
    return path


# ---------------------------------------------------------------- discovery

# Populations, not strings: each query asks for the place a real key lives.
CONTEXT_QUERIES = [
    "filename:.env",
    "filename:.env language:Python",
    "filename:service-account.json",
    "filename:serviceAccountKey.json",
    "filename:config.py OPENAI_API_KEY",
    "filename:settings.py STRIPE_SECRET_KEY",
    "filename:docker-compose.yml MONGODB_URI",
]

# Secondary sweep: credential shapes, kept only to compare populations.
PREFIX_QUERIES = [
    "AKIA filename:.env",
    "AKIA language:Python -filename:*.md -path:tests",
    "ghp_ filename:.env",
    "ghp_ language:JavaScript -filename:*.md",
    "sk-proj- language:Python -filename:*.md",
    "sk-ant- language:Python -filename:*.md",
    "AIza filename:config.py",
    "xoxb- filename:.env",
    "-----BEGIN RSA PRIVATE KEY----- language:Python -filename:*.md",
    "postgres:// language:Python -filename:*.md -path:tests",
]

# What each query means, in Egyptian Arabic, for the small print on the report.
QUERY_LABELS_AR = {
    "filename:.env": "ملف .env مرفوع بالغلط",
    "filename:.env language:Python": "ملف .env في مشروع بايثون",
    "filename:service-account.json": "ملف service-account.json",
    "filename:serviceAccountKey.json": "ملف serviceAccountKey.json",
    "filename:config.py OPENAI_API_KEY": "ملف config.py فيه مفتاح OpenAI",
    "filename:settings.py STRIPE_SECRET_KEY": "ملف settings.py فيه مفتاح Stripe",
    "filename:docker-compose.yml MONGODB_URI": "docker-compose فيه رابط MongoDB",
    "AKIA filename:.env": "مفتاح AWS جوه .env",
    "AKIA language:Python -filename:*.md -path:tests": "مفتاح AWS في كود بايثون",
    "ghp_ filename:.env": "توكن GitHub جوه .env",
    "ghp_ language:JavaScript -filename:*.md": "توكن GitHub في كود جافاسكريبت",
    "sk-proj- language:Python -filename:*.md": "مفتاح OpenAI في كود بايثون",
    "sk-ant- language:Python -filename:*.md": "مفتاح Anthropic في كود بايثون",
    "AIza filename:config.py": "مفتاح Google في config.py",
    "xoxb- filename:.env": "توكن Slack جوه .env",
    "-----BEGIN RSA PRIVATE KEY----- language:Python -filename:*.md": "مفتاح RSA خاص في كود بايثون",
    "postgres:// language:Python -filename:*.md -path:tests": "رابط قاعدة بيانات postgres في كود",
}


def query_label_ar(q):
    return QUERY_LABELS_AR.get(q, q)


DISCOVERY_QUERIES = CONTEXT_QUERIES + PREFIX_QUERIES


def gh_get(url, token, timeout=25):
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "leakwatch/%s" % VERSION)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def discover(token, queries, per_query=20, max_repos=40, skip_repos=None, log=print):
    """Repositories worth scanning, from bounded code search over high-signal
    patterns. Needs a token: unauthenticated code search is not available."""
    if not token:
        raise SystemExit("discover needs a token: --token or GITHUB_TOKEN")
    skip = set(skip_repos or ())
    out, seen = [], set()
    hits = {}
    for q in queries:
        if len(out) >= max_repos:
            break
        try:
            data = gh_get("https://api.github.com/search/code?per_page=%d&q=%s"
                          % (per_query, urllib.parse.quote(q)), token)
        except Exception as e:
            log("  query failed (%s): %s" % (q, str(e)[:90]))
            continue
        added = 0
        for item in data.get("items", []):
            full = (item.get("repository") or {}).get("full_name")
            if not full:
                continue
            hits.setdefault(full, {}).setdefault(q, 0)
            hits[full][q] += 1
            if full in seen or full in skip:
                continue
            seen.add(full)
            out.append(full)
            added += 1
        log("  %-58s +%d  (total %d)" % (q, added, len(out)))
        time.sleep(6)          # code search allows 10 requests a minute

    # GitHub's own order is relevance for GitHub's purposes. A repository with
    # fifty matching files is usually a scanner or a dump; five repositories with
    # one matching file each are worth more of the scan budget.
    def files(r):
        return sum(hits.get(r, {}).values())

    out.sort(key=lambda r: (files(r), r))
    out = out[:max_repos]
    return out, {r: {"queries": sorted(hits.get(r, {})), "matches": files(r)} for r in out}


# ------------------------------------------------------------------- ledger

def load_json(path, default):
    if path and os.path.exists(path):
        try:
            return json.load(open(path))
        except Exception:
            return default
    return default


def save_json(path, obj):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1)


def finding_key(f):
    return "%s|%s|%s|%s" % (f["repo"], f["path"], f["kind"], f["fingerprint"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Locate exposed credentials in public repos. Reports location only.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--repos", help="comma separated owner/name list")
        p.add_argument("--repos-file", help="file with one owner/name per line")
        p.add_argument("--no-history", action="store_true", help="HEAD only, skip git history")
        p.add_argument("--max-commits", type=int, default=2000)
        p.add_argument("--per-repo-cap", type=int, default=6)
        p.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
        p.add_argument("--cache", default=os.path.expanduser("~/.leakwatch-meta.json"))
        p.add_argument("--max-mb", type=int, default=150, help="skip repositories bigger than this")
        p.add_argument("--provenance", default="", help="JSON from discover: which query found each repo")

    s = sub.add_parser("scan", help="scan repositories and write findings JSON")
    common(s)
    s.add_argument("--out", default="findings.json")
    s.add_argument("--salt-file", default=os.path.expanduser("~/.leakwatch-salt"))

    r = sub.add_parser("report", help="turn findings JSON into a report")
    r.add_argument("--findings", default="findings.json")
    r.add_argument("--max", type=int, default=8, help="findings shown per report (reading cap)")
    r.add_argument("--ts", default="")
    r.add_argument("--repos-scanned", type=int, default=0)
    r.add_argument("--only-new", action="store_true", help="drop findings already reported before")
    r.add_argument("--min-confidence", default="medium",
                   choices=["high", "medium", "low"],
                   help="lowest confidence shown as a block; weaker ones are counted, not shown")

    d = sub.add_parser("discover", help="find repositories worth scanning, via bounded code search")
    d.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    d.add_argument("--per-query", type=int, default=20)
    d.add_argument("--max-repos", type=int, default=40)
    d.add_argument("--queries-file", default="")
    d.add_argument("--skip-repos", default="", help="JSON list of repositories already scanned")
    d.add_argument("--out", default="repos.txt")
    d.add_argument("--provenance", default="", help="JSON: which query found each repository")

    cq = sub.add_parser("check-queries", help="run every discovery query once and print its count")
    cq.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))

    m = sub.add_parser("merge", help="combine several findings files into one ranked list")
    m.add_argument("--inputs", required=True, help="comma separated findings files")
    m.add_argument("--out", default="findings.json")
    m.add_argument("--seen", default="", help="JSON map of findings already reported")
    m.add_argument("--mark-seen", action="store_true", help="record these findings as reported")

    a = ap.parse_args(argv)

    if a.cmd == "check-queries":
        if not a.token:
            raise SystemExit("check-queries needs a token: --token or GITHUB_TOKEN")
        bad = 0
        for q in DISCOVERY_QUERIES:
            try:
                data = gh_get("https://api.github.com/search/code?per_page=1&q=%s"
                              % urllib.parse.quote(q), a.token)
                n = data.get("total_count", 0)
            except Exception as e:
                n = None
                print("%-64s ERROR  %s" % (q, str(e)[:70]))
                bad += 1
                time.sleep(6)
                continue
            if n == 0:
                bad += 1
            print("%-64s %s" % (q, "ZERO - no matches, or the syntax is not understood"
                                if n == 0 else n))
            time.sleep(6)
        print("\n%d of %d queries returned zero. Code search answers an unsupported "
              "query with zero results, not an error, so check any zero here by hand "
              "before trusting a run." % (bad, len(DISCOVERY_QUERIES)))
        return 1 if bad else 0

    if a.cmd == "discover":
        queries = DISCOVERY_QUERIES
        if a.queries_file:
            queries = [q.strip() for q in open(a.queries_file) if q.strip()
                       and not q.startswith("#")]
        skip = load_json(a.skip_repos, []) if a.skip_repos else []
        repos, provenance = discover(a.token, queries, a.per_query, a.max_repos, skip)
        with open(a.out, "w") as fh:
            fh.write("\n".join(repos) + ("\n" if repos else ""))
        if a.provenance:
            save_json(a.provenance, provenance)
        print("%d repositories -> %s" % (len(repos), a.out))
        return 0

    if a.cmd == "merge":
        seen, merged = set(), []
        for path in [x.strip() for x in a.inputs.split(",") if x.strip()]:
            for f in json.load(open(path))["findings"]:
                key = (f["repo"], f["path"], f["kind"], f["fingerprint"])
                if key in seen:
                    continue
                seen.add(key)
                merged.append(f)
        for f in merged:
            f["score"] = score(f, f.get("meta") or {})
        seen = load_json(a.seen, {}) if a.seen else {}
        for f in merged:
            f["seen_before"] = finding_key(f) in seen
        if a.seen and a.mark_seen:
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            for f in merged:
                seen.setdefault(finding_key(f), today)
            save_json(a.seen, seen)
        order = {"high": 0, "medium": 1, "low": 2}
        merged.sort(key=lambda f: (order.get(confidence(f), 3), -f["score"]))
        merged = enrich(merged)
        write_json(merged, a.out)
        print("%d findings -> %s" % (len(merged), a.out))
        return 0

    if a.cmd == "scan":
        repos = []
        if a.repos:
            repos += [x.strip() for x in a.repos.split(",") if x.strip()]
        if a.repos_file:
            repos += [x.strip() for x in open(a.repos_file) if x.strip() and not x.startswith("#")]
        if not repos:
            ap.error("give --repos or --repos-file")
        salt_path = Path(a.salt_file)
        salt = salt_path.read_bytes() if salt_path.exists() else None
        if salt is None:
            salt = safe.new_salt()
            salt_path.write_bytes(salt)
            os.chmod(salt_path, 0o600)
        redactor = safe.Redactor(salt)
        findings = enrich(scan(redactor, repos, history=not a.no_history,
                               max_commits=a.max_commits, per_repo_cap=a.per_repo_cap,
                               token=a.token, cache_path=a.cache, max_mb=a.max_mb,
                               provenance=load_json(a.provenance, {}) if a.provenance else {}))
        write_json(findings, a.out)
        print("\n%d findings -> %s" % (len(findings), a.out))
        return 0

    if a.cmd == "report":
        payload = json.load(open(a.findings))
        findings = enrich(payload["findings"])
        if a.only_new:
            fresh = [f for f in findings if not f.get("seen_before")]
            print("%d of %d findings are new" % (len(fresh), len(findings)))
            findings = fresh
        floor = {"high": 0, "medium": 1, "low": 2}[a.min_confidence]
        rank = {"high": 0, "medium": 1, "low": 2}
        displayable = [f for f in findings if rank.get(f.get("confidence"), 3) <= floor]
        shown = displayable[:a.max]
        if a.ts:
            extra = {"reposScanned": a.repos_scanned,
                     "generatedAt": payload.get("generated_at", ""),
                     "live": sum(1 for f in displayable if f["live_at_head"]),
                     "high": sum(1 for f in displayable if f.get("confidence") == "high"),
                     "medium": sum(1 for f in displayable if f.get("confidence") == "medium"),
                     "low": sum(1 for f in displayable if f.get("confidence") == "low")}
            extra["belowFloor"] = len(findings) - len(displayable)
            extra["dropped"] = dict(getattr(enrich, "dropped", {}) or {})
            write_ts(shown, a.ts, len(shown), len(displayable), extra)
            print("data -> %s" % a.ts)
        print("%d findings, %d at or above %s, %d shown"
              % (len(findings), len(displayable), a.min_confidence, len(shown)))
        if getattr(enrich, "dropped", None):
            print("dropped before ranking: %s" % enrich.dropped)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
