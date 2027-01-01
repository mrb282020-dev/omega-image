"""The build's own rule set (Main 05:32, item 6). Fails the build on:

  * a function defined twice at module level in the same file,
  * a new raw urlopen,
  * a new `except Exception: pass`.

Existing counts are recorded in the baseline and are grandfathered, so this stops the next one
rather than demanding a rewrite of 109 urlopen sites and 471 swallowed exceptions tonight. Usage:
    python ci_guard.py <app_root> <baseline.json>
Exit 0 when the tree is no worse than the baseline, 1 when it is.
"""
import ast
import re
import collections
import json
import sys
from pathlib import Path


# Build artifacts are copies of the same source, not served code: /app/build/lib/omega in the
# image is setuptools output of /app/omega. Checking them again only double-reports one file.
SKIP_DIRS = {"build", "dist", "__pycache__", ".git", "node_modules", "venv", ".venv", "site-packages"}



# 3.5.740 (Main 22 Dec 14:47): a library installed twice under two build flavours. The lock carried
# opencv-python and opencv-python-headless at the same version - the GUI build has no use on a
# server, and both wheels were installed, which is about 40 MB of a 223 MB image that is pulled
# whole on a cold deploy. A static import analysis cannot find this (it flags uvicorn, which is the
# entrypoint), so the rule matches on the name instead.
_VARIANT_SUFFIXES = (
    # build flavours of the same library. Deliberately narrow: a suffix only belongs here when the
    # base package exists on its own and the suffixed one is the same library built differently.
    # "core", "base", "dev", "test" and "static" are NOT flavours - pydantic-core and
    # python-dateutil-style names are separate packages, and a rule that flags them is a rule
    # people turn off.
    "headless", "binary", "cpu", "gpu", "cuda", "rocm", "mkl", "openblas", "nomkl", "simd",
    "noavx", "avx2", "full", "slim", "all", "extras",
)


def duplicate_package_families(root: Path):
    """[(family, [(line, name), ...])] for a library pinned twice under two build flavours."""
    lock = root / "requirements.lock"
    if not lock.is_file():
        lock = root.parent / "requirements.lock"
    if not lock.is_file():
        return []
    seen = collections.defaultdict(list)
    for n, line in enumerate(lock.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        name = re.split(r"[=<>!~\s\[]", raw, 1)[0].lower().replace("_", "-")
        if not name:
            continue
        parts = name.split("-")
        while len(parts) > 1 and parts[-1] in _VARIANT_SUFFIXES:
            parts.pop()
        family = "-".join(parts)
        seen[family].append((n, name))
    return [(fam, rows) for fam, rows in sorted(seen.items()) if len(rows) > 1]


_MARKERS = ("<<<<<<<", ">>>>>>>")


def conflict_markers(root: Path):
    """Every line that still says a merge never finished. Zero is the only pass."""
    out = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "\x00" in text[:1024]:
            continue
        for i, line in enumerate(text.split("\n"), 1):
            for mark in _MARKERS:
                if line.startswith(mark):
                    out.append((str(path.relative_to(root)), i, mark))
                    break
    return out


def measure(root: Path):
    """(duplicate definitions, urlopen calls, swallowed exceptions, hand-typed price lists)."""
    dups, urlopen, swallow = [], collections.defaultdict(list), collections.defaultdict(list)
    price_lists = []
    keyword_gates = collections.defaultdict(list)
    conflicts = []
    parse_errors = []
    for p in sorted(root.rglob("*.py")):
        rel = str(p.relative_to(root))
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in Path(rel).parts):
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        # 3.5.749 (Main, 1 Jan 06:00): a merge left `<<<<<<<`/`=======`/`>>>>>>>` in the Dockerfile
        # and every test passed, because no test reads that file. The image build would have failed
        # after a deploy. This rule reads every file, not only the Python ones.
        if "\n<<<<<<< " in "\n" + raw or "\n>>>>>>> " in "\n" + raw:
            conflicts.append(rel)
        try:
            tree = ast.parse(raw)
        except SyntaxError as exc:
            parse_errors.append((rel, exc.lineno, exc.msg))
            continue
        names = collections.defaultdict(list)
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names[n.name].append(n.lineno)
        for name, lines in names.items():
            if len(lines) > 1:
                dups.append((rel, name, lines))
        # 3.5.739 v2 (Main 22 Dec 14:06): a figure typed in two places disagrees with itself.
        # _PRICE_FIGS carried 80/150/200/300/120/2000/50/40/700 and not 299 or 999, which are the
        # prices of pro and business, so the sale path could never release the transfer number.
        # A price list is derived from the table that prints it; a literal of digit strings under
        # a PRICE-ish name is the defect itself.
        for n in tree.body:
            if not isinstance(n, (ast.Assign, ast.AnnAssign)):
                continue
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            names = [t2.id for t2 in targets if isinstance(t2, ast.Name)]
            if not any("PRICE" in nm.upper() for nm in names):
                continue
            value = n.value
            if not isinstance(value, (ast.Tuple, ast.List, ast.Set)):
                continue
            items = [e.value for e in value.elts
                     if isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value.isdigit()]
            if len(items) >= 2:
                price_lists.append((rel, names[0], n.lineno, len(items)))
        # 3.5.748 (Main, 1 Jan 05:52): a gate that decides from a keyword must ask the intent
        # classifier first. The product knew _is_write_request and the payment gate did not ask
        # it, so «اكتب رسالة قصيرة لعميل يتأخر في الدفع» was answered with a sales line. This
        # counts every keyword gate so a new one cannot slip in: the count is a ratchet and only
        # goes down, and a new gate has to route through a classifier or be recorded here.
        keyword_consts = {}
        for n in tree.body:
            if not isinstance(n, (ast.Assign, ast.AnnAssign)):
                continue
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            names = [t2.id for t2 in targets if isinstance(t2, ast.Name)]
            val = n.value
            if names and isinstance(val, (ast.Tuple, ast.List, ast.Set)):
                items = [e.value for e in val.elts
                         if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if len(items) >= 2:
                    keyword_consts[names[0]] = len(items)
        if keyword_consts:
            for fn in [x for x in ast.walk(tree)
                       if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                for node in ast.walk(fn):
                    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                            and node.func.id == "any" and node.args):
                        continue
                    gen = node.args[0]
                    if not isinstance(gen, ast.GeneratorExp):
                        continue
                    for sub in ast.walk(gen):
                        if isinstance(sub, ast.Name) and sub.id in keyword_consts:
                            keyword_gates[rel].append((fn.name, sub.id))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and (
                    (isinstance(n.func, ast.Attribute) and n.func.attr == "urlopen")
                    or (isinstance(n.func, ast.Name) and n.func.id == "urlopen")):
                urlopen[rel].append(n.lineno)
            if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
                swallow[rel].append(n.lineno)
    return dups, urlopen, swallow, price_lists, keyword_gates, conflicts, parse_errors, sorted(str(p.relative_to(root)) for p in root.rglob("*.py")
                                           if not any(part in SKIP_DIRS or part.endswith(".egg-info")
                                                      for part in p.relative_to(root).parts))


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: ci_guard.py <app_root> <baseline.json>")
        return 2
    root, base_path = Path(sys.argv[1]), Path(sys.argv[2])
    base = json.loads(base_path.read_text(encoding="utf-8"))
    dups, urlopen, swallow, price_lists, keyword_gates, conflicts, parse_errors, files = measure(root)
    problems = []

    known = {("%s:%s" % (d[0], d[1])) for d in (base.get("duplicates") or [])}
    for rel, name, lines in sorted(dups):
        key = "%s:%s" % (rel, name)
        if key in known:
            continue
        problems.append("duplicate function definition %s at %s (first at %s)"
                        % (key, "line %d" % lines[-1], "line %d" % lines[0]))
    for key in sorted(known - {"%s:%s" % (d[0], d[1]) for d in dups}):
        print("note: %s is no longer defined twice - tighten the baseline" % key)

    for rel, lines in sorted(urlopen.items()):
        allowed = int((base.get("urlopen") or {}).get(rel, 0))
        if len(lines) > allowed:
            extra = lines[allowed:] if allowed else lines
            problems.append("raw urlopen in %s at %s (%d, baseline %d)"
                            % (rel, ", ".join("line %d" % n for n in extra[:5]), len(lines), allowed))
    for rel, lines in sorted(swallow.items()):
        allowed = int((base.get("swallow") or {}).get(rel, 0))
        if len(lines) > allowed:
            extra = lines[allowed:] if allowed else lines
            problems.append("new `except Exception: pass` in %s at %s (%d, baseline %d)"
                            % (rel, ", ".join("line %d" % n for n in extra[:5]), len(lines), allowed))

    totals = base.get("totals") or {}
    for rule, seen in (("urlopen", sum(len(v) for v in urlopen.values())),
                       ("swallow", sum(len(v) for v in swallow.values())),
                       ("keyword_gates", sum(len(v) for v in keyword_gates.values()))):
        stored = int(totals.get(rule, sum(int((base.get(rule) or {}).get(k, 0)) for k in (base.get(rule) or {}))))
        if seen > stored:
            problems.append("total %s went up: %d now, baseline %d - the baseline is a ratchet and only goes down"
                            % (rule, seen, stored))
        elif seen < stored:
            print("ratchet: %s is down to %d from %d - lower \"totals\":{\"%s\":%d} in ci_baseline.json in this same commit"
                  % (rule, seen, stored, rule, seen))

    for rel, gates in sorted(keyword_gates.items()):
        allowed = int((base.get("keyword_gates") or {}).get(rel, 0))
        if len(gates) > allowed:
            extra = gates[allowed:] if allowed else gates
            problems.append("new keyword gate in %s: %s (%d now, baseline %d) - route it through the "
                            "intent classifier (like _is_write_request) or record it in the baseline "
                            "with a reason"
                            % (rel, ", ".join("%s/%s" % (f, c) for f, c in extra[:4]),
                               len(gates), allowed))

    for rel in sorted(conflicts):
        problems.append("merge conflict markers left in %s - the file does not build, and no test "
                        "reads it, so only this rule sees it" % rel)

    for rel, name, lineno, count in sorted(price_lists):
        problems.append("hand-typed price list %s at %s:%d (%d figures) - derive it from the table "
                        "that prints the price, so a missing one cannot hide"
                        % (name, rel, lineno, count))

    families = duplicate_package_families(root)
    for fam, rows in families:
        problems.append("duplicate package family %r in requirements.lock at %s - keep one flavour; "
                        "every flavour in the image is pulled whole on a cold deploy"
                        % (fam, ", ".join("line %d %s" % (n, name) for n, name in rows)))

    for rel, lineno, msg in sorted(parse_errors):
        problems.append("cannot parse %s at line %s: %s" % (rel, lineno, msg))

    # 3.5.747 (Main 05:57): a conflict marker that survives a merge builds an image that cannot
    # run, and pytest does not read the Dockerfile - so a marker in the Dockerfile passed every
    # gate we had. The first file with a marker stops the line, and it is not a ratchet: zero is
    # the only acceptable number.
    for rel, lineno, mark in conflict_markers(root):
        problems.append("conflict marker %r in %s at line %d - the tree is mid-merge, not buildable"
                        % (mark, rel, lineno))

    print("ci guard: %d source files, urlopen %d, swallowed exceptions %d, duplicate definitions %d, "
          "hand-typed price lists %d, duplicate package families %d, keyword gates %d"
          % (len(files), sum(len(v) for v in urlopen.values()),
             sum(len(v) for v in swallow.values()), len(dups), len(price_lists), len(families),
             sum(len(v) for v in keyword_gates.values())))
    if problems:
        print("FAILED - %d new problem(s):" % len(problems))
        for p in problems:
            print("  " + p)
        return 1
    print("PASSED - nothing new on any of the six rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
