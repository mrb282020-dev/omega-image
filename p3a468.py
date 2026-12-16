"""3.5.468: the last bare spawn site gets the same treatment, and the build gets a rule set.
Run from /app.

Measured on 3.5.467: api.py's _media_has_video ran ffprobe with no env= (the full service
environment) and with no protocol whitelist, so a video upload handed ffprobe every secret and
let the container open more than a local file. This fixes both, and adds nothing else.
"""
import hashlib
import re
import sys

API = "omega/api.py"

OLD = '''    try:
        import subprocess as _sp  # noqa: PLC0415
        r = _sp.run(["ffprobe", "-v", "error", "-print_format", "json",
                            "-show_streams", path], capture_output=True, timeout=20)'''

NEW = '''    try:
        import subprocess as _sp  # noqa: PLC0415
        # 3.5.468 (Main 06:40): a scrubbed environment and a protocol whitelist. This call had
        # neither: ffprobe inherited every service secret, and the container could open more
        # than the file it was handed.
        r = _sp.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                     "-print_format", "json", "-show_streams", path],
                    capture_output=True, timeout=20, env=_CHILD_ENV)'''

ENV_BLOCK = '''# 3.5.468: the environment a media child gets. Never the service's own.
_CHILD_ENV = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
              "HOME": "/tmp", "TMPDIR": "/tmp", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
              "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}


def _media_has_video(path: str) -> bool:'''


def main() -> int:
    src = open(API, encoding="utf-8").read()
    if "_CHILD_ENV" in src:
        print("omega/api.py: already applied")
        return 1
    if OLD not in src:
        print("omega/api.py: ffprobe anchor not found")
        return 1
    src = src.replace(OLD, NEW, 1)
    if "def _media_has_video(path: str) -> bool:" not in src:
        print("omega/api.py: function anchor not found")
        return 1
    src = src.replace("def _media_has_video(path: str) -> bool:", ENV_BLOCK, 1)
    m = re.search(r'^VERSION = "3[.]5[.][0-9]+"', src, re.M)
    if not m:
        print("no VERSION line")
        return 1
    src = src[:m.start()] + 'VERSION = "3.5.468"' + src[m.end():]
    open(API, "w", encoding="utf-8").write(src)
    print("applied: ffprobe gets _CHILD_ENV and -protocol_whitelist file,pipe, VERSION 3.5.468")
    print("omega/api.py md5 %s bytes %d" % (hashlib.md5(src.encode("utf-8")).hexdigest(),
                                             len(src.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
