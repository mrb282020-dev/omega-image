"""leakwatch as a capability: one repository in, structured findings out.

The value of a credential never leaves the scan. What comes back is where it
is, what kind it is, how sure we are, where to report it, and what to rotate.

    from omega_api import check_repository
    result = check_repository("owner/name")

or over HTTP:

    python3 omega_api.py --serve --port 8080
    POST /check  {"repository": "owner/name"}

Free endpoints only: the public tarball for the code, and the unauthenticated
GitHub API for metadata. An optional token raises the metadata rate limit; it
is never written anywhere. When the check cannot be done the answer is a plain
"could not check" with a reason, never a guess.
"""
import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import leakwatch as L
import safe

VERSION = "1.0.0"
UA = {"User-Agent": "leakwatch-omega/%s" % VERSION,
      "Accept": "application/vnd.github+json"}
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_FILES = 20000
SKIP_DIRS = ("node_modules", "vendor", "dist", "build", ".git", "venv", ".venv",
             "site-packages", "third_party", "bower_components", "__pycache__", ".tox")

# What to rotate, and where. The order of a rotation plan comes from these.
PROVIDERS = {
    "aws_access_key_id": ("AWS", "Deactivate the access key, then delete it, then check CloudTrail for use",
                          "https://console.aws.amazon.com/iam/home#/users"),
    "aws_secret_key": ("AWS", "Deactivate the secret access key and issue a new pair",
                       "https://console.aws.amazon.com/iam/home#/users"),
    "github_token": ("GitHub", "Revoke the token, then create a new one with the same scopes",
                     "https://github.com/settings/tokens"),
    "github_fine_grained": ("GitHub", "Revoke the fine-grained token and issue a new one",
                            "https://github.com/settings/tokens"),
    "openai_key": ("OpenAI", "Revoke the key in the dashboard, then issue a new one",
                   "https://platform.openai.com/api-keys"),
    "anthropic_key": ("Anthropic", "Revoke the key, then issue a new one",
                      "https://console.anthropic.com/settings/keys"),
    "google_api_key": ("Google", "Restrict or delete the key, then issue a new one",
                       "https://console.cloud.google.com/apis/credentials"),
    "stripe_live_key": ("Stripe", "Roll the live secret key, then update every deployment",
                        "https://dashboard.stripe.com/apikeys"),
    "slack_webhook": ("Slack", "Revoke the incoming webhook in the app settings, then create a new one",
                      "https://api.slack.com/apps"),
    "db_connection_string": ("database host", "Change the password for that database user, then update the app",
                             "the database provider's console"),
    "private_key_block": ("certificate owner", "Replace the certificate and key pair, then redeploy",
                          "wherever the certificate is issued"),
}


def _get(url, token=None, timeout=25):
    req = urllib.request.Request(url, headers=dict(UA))
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _json(url, token=None):
    return json.loads(_get(url, token).decode("utf-8"))


def repo_facts(repo, token=None):
    """Default branch, stars, issues, reporting routes. One call, cached by caller."""
    facts = {"repository": repo, "default_branch": None, "stars": 0, "forks": 0,
             "pushed_at": "", "archived": False, "has_issues": False, "owner": repo.split("/")[0]}
    try:
        d = _json("https://api.github.com/repos/" + repo, token)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, "repository not found or not public"
        if e.code in (403, 429):
            return None, "GitHub rate limit reached, try again later"
        return None, "GitHub answered %s" % e.code
    except Exception as e:
        return None, "could not reach GitHub (%s)" % str(e)[:60]
    facts.update({
        "default_branch": d.get("default_branch") or "main",
        "stars": d.get("stargazers_count") or 0,
        "forks": d.get("forks_count") or 0,
        "pushed_at": d.get("pushed_at") or "",
        "archived": bool(d.get("archived")),
        "has_issues": bool(d.get("has_issues")),
        "owner": (d.get("owner") or {}).get("login") or facts["owner"],
    })
    return facts, None


def report_route(repo, facts, token=None):
    """The way this owner wants to be told. Never a public issue for a secret."""
    base = "https://github.com/" + repo
    for path in ("SECURITY.md", ".github/SECURITY.md", "docs/SECURITY.md", "SECURITY.txt"):
        try:
            _get("https://raw.githubusercontent.com/%s/HEAD/%s" % (repo, path), None, 15)
            return {"kind": "security_policy", "url": base + "/security/policy",
                    "note": "the repository publishes a security policy: use it"}
        except Exception:
            continue
    try:
        d = _json("https://api.github.com/repos/%s/private-vulnerability-reporting" % repo, token)
        if d.get("enabled"):
            return {"kind": "private_report", "url": base + "/security/advisories/new",
                    "note": "private vulnerability reporting is on: only the maintainers see it"}
    except Exception:
        pass
    profile = "https://github.com/" + (facts.get("owner") or repo.split("/")[0])
    if facts.get("has_issues"):
        return {"kind": "profile", "url": profile,
                "note": "no private channel; message the owner directly. Issues are open, "
                        "but a public issue would publish the location"}
    return {"kind": "profile", "url": profile,
            "note": "no private channel and issues are disabled; the owner's profile is the only route"}


def rotation(f):
    provider, what, where = PROVIDERS.get(f["kind"], ("the provider", "revoke and reissue the credential", "the provider's console"))
    if f["kind"] == "db_connection_string":
        host = (f.get("host") or "").lower()
        if "mongodb.net" in host:
            provider, where = "MongoDB Atlas", "https://cloud.mongodb.com"
        elif "amazonaws.com" in host:
            provider, where = "AWS RDS", "https://console.aws.amazon.com/rds"
        elif "supabase" in host:
            provider, where = "Supabase", "https://supabase.com/dashboard"
        elif "neon.tech" in host:
            provider, where = "Neon", "https://console.neon.tech"
    return {"provider": provider, "action": what, "console": where,
            "history_only": not f["live_at_head"]}


MAX_TARBALL_BYTES = 60 * 1024 * 1024


def download_tarball(repo, ref, token=None):
    url = "https://codeload.github.com/%s/tar.gz/%s" % (repo, urllib.parse.quote(ref))
    req = urllib.request.Request(url, headers=dict(UA))
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        length = int(r.headers.get("Content-Length") or 0)
        if length > MAX_TARBALL_BYTES:
            raise ValueError("repository is %d MB, over the %d MB limit"
                             % (length // (1024 * 1024), MAX_TARBALL_BYTES // (1024 * 1024)))
        return r.read(MAX_TARBALL_BYTES + 1)


def scan_tree(root, redactor):
    findings = []
    seen_files = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git")]
        for name in filenames:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).split(os.sep, 1)[-1]
            try:
                if os.path.getsize(path) > MAX_FILE_BYTES:
                    continue
                with open(path, "rb") as fh:
                    blob = fh.read()
                if b"\x00" in blob[:4096]:
                    continue
                text = blob.decode("utf-8", "replace")
            except Exception:
                continue
            seen_files += 1
            if seen_files > MAX_FILES:
                break
            for i, line in enumerate(text.splitlines(), 1):
                for kind, fp, vlen in L.detect_line(redactor, line, rel):
                    host = ""
                    if kind == "db_connection_string":
                        # the host is a public server name, not a secret: it names
                        # which console to rotate the password in
                        m = re.search(r"://[^@\s]{1,120}@([A-Za-z0-9.-]+)", line)
                        host = m.group(1) if m else ""
                    findings.append({"path": rel, "line": i, "kind": kind,
                                     "fingerprint": fp, "value_len": vlen,
                                     "host": host, "live_at_head": True})
    return findings, seen_files


def check_repository(repo, token=None, ref=None, max_findings=50):
    """Check one public repository. Returns a dict; never a credential value."""
    started = time.time()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo or ""):
        return {"ok": False, "repository": repo, "error": "could not check",
                "reason": "expected owner/name"}
    facts, err = repo_facts(repo, token)
    if err:
        return {"ok": False, "repository": repo, "error": "could not check", "reason": err}

    ref = ref or facts["default_branch"]
    try:
        blob = download_tarball(repo, ref, token)
    except Exception as e:
        return {"ok": False, "repository": repo, "error": "could not check",
                "reason": "could not download the code (%s)" % str(e)[:60]}

    workdir = tempfile.mkdtemp(prefix="omega-scan-")
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
            members = [m for m in tf.getmembers() if m.isfile() and m.size <= MAX_FILE_BYTES]
            tf.extractall(workdir, members=members)
        redactor = safe.Redactor(safe.new_salt())   # in memory only, never written
        raw, files_seen = scan_tree(workdir, redactor)
    except Exception as e:
        return {"ok": False, "repository": repo, "error": "could not check",
                "reason": "could not read the code (%s)" % str(e)[:60]}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    for f in raw:
        f["repo"] = repo
        f["label"] = next((d.label for d in L.DETECTORS if d.kind == f["kind"]), f["kind"])
        f["head_sha"] = ref
        f["commit"] = ""
        f["commit_date"] = ""
        f["value_repeats"] = 1
        f["line_kinds"] = 1
        f["meta"] = {"stars": facts["stars"], "forks": facts["forks"],
                     "pushed_at": facts["pushed_at"], "archived": facts["archived"]}
        f["score"] = L.score(f, f["meta"])
    kept = L.enrich(raw)
    route = report_route(repo, facts, token)
    out = []
    for f in kept[:max_findings]:
        out.append({
            "repository": repo,
            "path": f["path"],
            "line": f["line"],
            "kind": f["kind"],
            "label": f["label"],
            "confidence": f["confidence"],
            "live_at_head": f["live_at_head"],
            "location_url": "https://github.com/%s/blob/%s/%s#L%d" % (repo, ref, f["path"], f["line"]),
            "report_route": route,
            "rotation": rotation(f),
        })
    return {
        "ok": True,
        "repository": repo,
        "ref": ref,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "findings": out,
        "count": len(out),
        "dropped": dict(getattr(L.enrich, "dropped", {}) or {}),
        "limits": {"history_checked": False, "files_read": files_seen,
                   "max_file_bytes": MAX_FILE_BYTES,
                   "note": "current code only; history is a separate pass"},
        "took_seconds": round(time.time() - started, 1),
    }


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="leakwatch as a capability")
    ap.add_argument("--repo")
    ap.add_argument("--ref", default="")
    ap.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args(argv)

    if a.serve:
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path.rstrip("/") != "/check":
                    self.send_error(404)
                    return
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    body = json.loads(self.rfile.read(n) or b"{}")
                    result = check_repository(body.get("repository", ""),
                                              a.token, body.get("ref") or None)
                    code = 200 if result.get("ok") else 422
                except Exception as e:
                    result = {"ok": False, "error": "could not check", "reason": str(e)[:80]}
                    code = 400
                payload = json.dumps(result, ensure_ascii=False).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass   # no repository or path in the service log

        print("listening on :%d, POST /check" % a.port)
        HTTPServer(("0.0.0.0", a.port), H).serve_forever()
        return 0

    if not a.repo:
        ap.error("give --repo owner/name, or --serve")
    result = check_repository(a.repo, a.token, a.ref or None)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
