"""3.5.467: the children get a clean environment, and the API container runs as a non-root user.

Measured on 3.5.466: media_probe._run (ffmpeg/ffprobe/tesseract) and lw/leakwatch.run plus its
git Popen called subprocess with no env= at all, so every child inherited the whole service
environment - the same secret exposure the sandbox jail had, from three other doors. And the
image ran as root, so any child could read /proc/<api>/environ anyway.
Run from /app.
"""
import hashlib
import re
import sys

MEDIA = "omega/media_probe.py"
LW = "omega/lw/leakwatch.py"
API = "omega/api.py"

SAFE_ENV = '''
# 3.5.467 (Main 06:13): the child gets a small fixed environment, never the service's. ffmpeg,
# ffprobe, tesseract and git have no reason to see a single secret this process holds.
_SAFE_ENV = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
             "HOME": "/tmp", "TMPDIR": "/tmp", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
             "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
'''


def patch_media(src: str) -> str:
    if "_SAFE_ENV" in src:
        return src
    anchor = '_FFMPEG = shutil.which("ffmpeg")'
    if anchor not in src:
        raise SystemExit("media_probe: anchor not found")
    src = src.replace(anchor, SAFE_ENV.strip() + "\n\n" + anchor, 1)
    old = '''def _run(cmd, timeout=60):
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)'''
    new = '''def _run(cmd, timeout=60):
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=_SAFE_ENV)'''
    if old not in src:
        raise SystemExit("media_probe: _run anchor not found")
    return src.replace(old, new, 1)


def patch_leakwatch(src: str) -> str:
    if "_SAFE_ENV" in src:
        return src
    anchor = "def run(cmd, cwd=None, timeout=600):"
    if anchor not in src:
        raise SystemExit("leakwatch: run anchor not found")
    src = src.replace(anchor, SAFE_ENV.strip() + "\n\n\n" + anchor, 1)
    old = '''    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          errors="replace", timeout=timeout)'''
    new = '''    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          errors="replace", timeout=timeout, env=_SAFE_ENV)'''
    if old not in src:
        raise SystemExit("leakwatch: run body anchor not found")
    src = src.replace(old, new, 1)
    old2 = '''    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, errors="replace", bufsize=1)'''
    new2 = '''    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, errors="replace", bufsize=1, env=_SAFE_ENV)'''
    if old2 not in src:
        raise SystemExit("leakwatch: Popen anchor not found")
    return src.replace(old2, new2, 1)


def main() -> int:
    media = patch_media(open(MEDIA, encoding="utf-8").read())
    lw = patch_leakwatch(open(LW, encoding="utf-8").read())
    api = open(API, encoding="utf-8").read()
    m = re.search(r'^VERSION = "3[.]5[.][0-9]+"', api, re.M)
    if not m:
        print("no VERSION line")
        return 1
    api = api[:m.start()] + 'VERSION = "3.5.467"' + api[m.end():]
    open(MEDIA, "w", encoding="utf-8").write(media)
    open(LW, "w", encoding="utf-8").write(lw)
    open(API, "w", encoding="utf-8").write(api)
    for path, text in ((MEDIA, media), (LW, lw)):
        print("%s md5 %s" % (path, hashlib.md5(text.encode("utf-8")).hexdigest()))
    print("applied: scrubbed env for ffmpeg/ffprobe/tesseract/git, VERSION 3.5.467")
    return 0


if __name__ == "__main__":
    sys.exit(main())
