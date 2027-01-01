"""Read the code and say which Postgres tables it creates.

The boot check must measure the code, not a list somebody typed. This is the scanner both the
generator and the test use: every string constant in app/ that contains CREATE TABLE IF NOT EXISTS,
split on ';', minus the tables that belong to the SQLite store in app/omega/db.py.
"""
import ast
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQLITE_FILE = os.path.join("app", "omega", "db.py")
_PAT = re.compile(r"CREATE TABLE IF NOT EXISTS\s+([a-z_][a-z0-9_]*)\s*\(", re.I)


def scan(root=ROOT):
    """{table: (ddl, path)} for every Postgres table the code creates."""
    out = {}
    for path in glob.glob(os.path.join(root, "app", "**", "*.py"), recursive=True):
        rel = os.path.relpath(path, root)
        if rel == SQLITE_FILE:
            continue
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except Exception:  # noqa: BLE001 - a file that will not parse is the syntax gate's problem
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            if "CREATE TABLE" not in node.value.upper():
                continue
            for part in node.value.split(";"):
                m = _PAT.search(part)
                if not m:
                    continue
                name = m.group(1)
                if name not in out or len(part) > len(out[name][0]):
                    out[name] = (part.strip(), rel)
    return out


def names(root=ROOT):
    return sorted(scan(root))


if __name__ == "__main__":
    for t in names():
        print(t)
