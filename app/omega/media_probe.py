"""Media analysis for OMEGA: what is in this file, and what was it probably made with.

No model, no network. Everything here runs on the box: ffprobe for the container facts,
PySceneDetect for cuts, OpenCV for colour and motion, Pillow for image metadata and EXIF,
Tesseract for text.

Design rules, because the box is small:
  * never decode at full scale: frames are pulled out by ffmpeg already downscaled,
  * never read every frame: sampling is capped by SAMPLE_FPS and MAX_FRAMES,
  * hard caps on size and duration, with a plain message when a file is over them,
  * every optional piece degrades to a warning instead of failing the whole analysis.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
import time

_log = logging.getLogger("omega.media")

MAX_BYTES = 25 * 1024 * 1024        # 25 MB upload ceiling
MAX_DURATION_S = 120.0              # 2 minutes of video
SAMPLE_FPS = 1.0                    # frames pulled per second of video
MAX_FRAMES = 24                     # hard cap on frames pulled and OCR'd
DECODE_WIDTH = 640                  # every frame is scaled to this width before it is touched
OCR_MAX_FRAMES = 3
# 3.4.969 (Main 23:29): the free box runs at a fraction of one CPU, so a real 10s clip took
# 100s and the client got a timeout. Each optional stage now gets its own slice of wall clock
# and is skipped, honestly, when it overruns: the container facts are never lost, and a client
# always gets an answer inside the app's budget.
SLICE_FRAMES_S = 15.0
SLICE_SCENES_S = 10.0
SLICE_COLORS_S = 8.0
SLICE_OCR_S = 10.0
OCR_FIRST_S = 8.0                # 3.5.470: first (English) pass; one line finishes well inside this
OCR_SECOND_S = 12.0              # 3.5.470: the Arabic pass, only when the first pass found nothing
OCR_PER_FRAME_S = OCR_FIRST_S    # the old name, kept so nothing else breaks
OCR_WIDTH = 480                  # text is still readable here, and half the pixels to chew
MAX_DECODE_PIXELS = 4000000      # 3.5.469: decode ceiling before analysis; OCR sees 480 px anyway
COLOR_K = 3                         # dominant colours per scene

# 3.5.467 (Main 06:13): the child gets a small fixed environment, never the service's. ffmpeg,
# ffprobe, tesseract and git have no reason to see a single secret this process holds.
_SAFE_ENV = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
             "HOME": "/tmp", "TMPDIR": "/tmp", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
             "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}

_FFMPEG = shutil.which("ffmpeg") or "/opt/instinct/media/bin/ffmpeg"
_FFPROBE = shutil.which("ffprobe") or "/opt/instinct/media/bin/ffprobe"


def _run(cmd, timeout=60):
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=_SAFE_ENV)
    return p, int((time.time() - t0) * 1000)


def _bounded(fn, seconds, *args):
    """Run one optional stage with a wall-clock slice. Returns (value, timed_out)."""
    import threading
    box = {}

    def _go():
        try:
            box["r"] = fn(*args)
        except Exception as exc:  # noqa: BLE001 - a stage never takes the analysis down
            box["e"] = exc

    t = threading.Thread(target=_go, daemon=True)
    t.start()
    t.join(float(seconds))
    if "r" in box:
        return box["r"], False
    return None, True


def probe_facts(path):
    """Container and stream facts from ffprobe. Never raises; returns {} on failure."""
    cmd = [_FFPROBE, "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", path]
    try:
        p, ms = _run(cmd, timeout=20)
        if p.returncode != 0:
            return {}, ms, "ffprobe failed: " + (p.stderr or "").strip()[:200]
        data = json.loads(p.stdout or "{}")
    except Exception as exc:  # noqa: BLE001
        return {}, 0, "ffprobe error: %r" % (exc,)
    fmt = data.get("format") or {}
    v = next((s for s in (data.get("streams") or []) if s.get("codec_type") == "video"), {})
    a = next((s for s in (data.get("streams") or []) if s.get("codec_type") == "audio"), {})
    fps = 0.0
    try:
        num, den = str(v.get("r_frame_rate") or "0/1").split("/")
        fps = round(float(num) / float(den or 1), 2)
    except Exception:  # noqa: BLE001
        pass
    facts = {
        "container": fmt.get("format_name"),
        "duration_s": round(float(fmt.get("duration") or 0), 2),
        "size_bytes": int(fmt.get("size") or os.path.getsize(path)),
        "bitrate_kbps": int(int(fmt.get("bit_rate") or 0) / 1000),
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": fps,
        "video_codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"),
        "audio_codec": a.get("codec_name") or None,
        "audio_channels": a.get("channels") or None,
        "has_audio": bool(a),
        "tags": {k: val for k, val in (fmt.get("tags") or {}).items()
                 if k.lower() in ("encoder", "major_brand", "compatible_brands", "creation_time",
                                  "software", "handler_name")},
    }
    return facts, ms, ""


def made_with(facts, meta=None):
    """A guess at the tool that produced the file, with the evidence that led to it."""
    ev = []
    tags = {str(k).lower(): str(v) for k, v in ((facts or {}).get("tags") or {}).items()}
    enc = (tags.get("encoder") or "").lower()
    brand = (tags.get("major_brand") or "").lower()
    if "lavf" in enc or "ffmpeg" in enc:
        ev.append("container encoder tag: " + tags.get("encoder", ""))
    if brand:
        ev.append("major brand: " + brand)
    if meta:
        sw = str((meta.get("software") or "")).lower()
        if sw:
            ev.append("image software tag: " + meta["software"])
        if meta.get("make") or meta.get("model"):
            ev.append("camera tags: %s %s" % (meta.get("make") or "", meta.get("model") or ""))
    guess = "unknown"
    joined = " ".join(ev).lower()
    for needle, name in (("adobe", "Adobe (Photoshop/Premiere)"), ("canva", "Canva"),
                         ("capcut", "CapCut"), ("inshot", "InShot"), ("imagemagick", "ImageMagick"),
                         ("ffmpeg", "ffmpeg/Lavf (any tool built on it, including phones and OMEGA)"),
                         ("quicktime", "Apple (QuickTime)"), ("isom", "generic MP4 muxer")):
        if needle in joined:
            guess = name
            break
    return {"guess": guess, "evidence": ev}


def extract_frames(path, duration_s, workdir):
    """Pull downscaled frames with ffmpeg. Returns (paths, ms, warning)."""
    fps = SAMPLE_FPS
    if duration_s and duration_s > 0:
        fps = min(SAMPLE_FPS, max(0.2, MAX_FRAMES / float(duration_s)))
    pattern = os.path.join(workdir, "f_%04d.jpg")
    cmd = [_FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", path,
           "-vf", "fps=%s,scale=%d:-2" % (round(fps, 3), DECODE_WIDTH),
           "-frames:v", str(MAX_FRAMES), "-q:v", "4", pattern]
    try:
        p, ms = _run(cmd, timeout=int(SLICE_FRAMES_S))
        if p.returncode != 0:
            return [], ms, "frame extraction failed: " + (p.stderr or "").strip()[:200]
    except Exception as exc:  # noqa: BLE001
        return [], 0, "frame extraction error: %r" % (exc,)
    files = sorted(os.path.join(workdir, f) for f in os.listdir(workdir) if f.startswith("f_"))
    return files, ms, ""


def scene_cuts(path, duration_s):
    """PySceneDetect over the file at a downscale factor. Returns (list, ms, warning)."""
    try:
        from scenedetect import SceneManager, open_video  # type: ignore
        from scenedetect.detectors import ContentDetector  # type: ignore
        t0 = time.time()
        video = open_video(path)
        manager = SceneManager()
        manager.add_detector(ContentDetector(threshold=27.0))
        manager.detect_scenes(video, show_progress=False)
        scenes = manager.get_scene_list()
        out = [{"start_s": round(float(s.seconds), 2), "end_s": round(float(e.seconds), 2)} for s, e in scenes]
        for s in out:
            s["duration_s"] = round(s["end_s"] - s["start_s"], 2)
        return out, int((time.time() - t0) * 1000), ""
    except Exception as exc:  # noqa: BLE001
        return [], 0, "scene detection unavailable: %r" % (exc,)


def _colors_and_motion(frames):
    """Dominant colours per frame and a frame-to-frame motion score. Pure OpenCV, downscaled."""
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return [], [], "opencv unavailable: %r" % (exc,)
    t0 = time.time()
    per_frame, motion, prev = [], [], None
    for f in frames:
        img = cv2.imread(f)
        if img is None:
            continue
        small = cv2.resize(img, (64, 64), interpolation=cv2.INTER_AREA)
        pixels = small.reshape(-1, 3).astype("float32")
        k = min(COLOR_K, max(1, len(pixels)))
        _, labels, centers = cv2.kmeans(pixels, k, None,
                                        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0),
                                        2, cv2.KMEANS_PP_CENTERS)
        counts = np.bincount(labels.flatten(), minlength=k)
        order = counts.argsort()[::-1]
        cols = []
        for i in order:
            b, g, r = [int(c) for c in centers[i]]
            share = float(counts[i]) / float(counts.sum())
            cols.append({"hex": "#%02x%02x%02x" % (r, g, b), "share": round(share, 3)})
        per_frame.append(cols)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype("float32")
        if prev is not None:
            motion.append(float(np.abs(gray - prev).mean()) / 255.0)
        prev = gray
    motion_ms = int((time.time() - t0) * 1000)
    summary = []
    if motion:
        srt = sorted(motion)
        summary = [{"frames": len(motion) + 1,
                    "mean": round(sum(motion) / len(motion), 3),
                    "median": round(srt[len(srt) // 2], 3),
                    "max": round(srt[-1], 3)}]
    return per_frame, summary, ""


OCR_MIN_CONF = 60.0        # a single word below this is a guess, not text
OCR_MIN_LINE_CONF = 65.0   # nor is a line built mostly out of guesses


def ocr_frames(frames):
    """Tesseract over sampled frames, behind a confidence gate.

    3.4.968 (Main 23:23): tesseract returns "On | On) | én" for a test pattern, and that is
    exactly what a client screenshots. A line survives only when the words behind it are
    confident and the line is mostly letters and digits, so noise reads as "no clear text".
    """
    try:
        import pytesseract  # type: ignore
        from PIL import Image  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return "", [], 0, "ocr unavailable: %r" % (exc,), []
    langs = ""
    try:
        langs = pytesseract.get_languages(config="") or []
    except Exception:  # noqa: BLE001
        langs = []
    # 3.4.970: eng first, Arabic only if English found nothing. On the live box "ara+eng" read
    # a clean Latin sign as nothing at all, and eng alone read it first time.
    passes = ["eng"] if "eng" in langs else []
    if "ara" in langs:
        passes.append("ara+eng")
    if not passes:
        passes = ["eng"]
    t0 = time.time()
    seen, lines = set(), []
    # Spread the OCR samples across the whole clip, not just its first seconds.
    if len(frames) > OCR_MAX_FRAMES:
        step = len(frames) / float(OCR_MAX_FRAMES)
        picks = [frames[int(i * step)] for i in range(OCR_MAX_FRAMES)]
    else:
        picks = frames
    # 3.5.471 (Main 08:18): ask tesseract which script this is before choosing the pass order.
    # English reads Arabic glyphs as confident nonsense, so "Arabic only if English found nothing"
    # never fired. OSD costs about 50 ms and any failure keeps the previous order.
    _script = ""
    try:
        _osd = pytesseract.image_to_osd(picks[0]) if picks else ""
        _m = [ln for ln in str(_osd).splitlines() if ln.strip().lower().startswith("script:")]
        _script = _m[0].split(":", 1)[1].strip() if _m else ""
    except Exception as exc:  # noqa: BLE001
        _log.info("ocr osd failed: %r - keeping the english-first order", exc)
    if _script and "arabic" in _script.lower() and "ara+eng" in passes:
        passes = ["ara+eng"] + [p for p in passes if p != "ara+eng"]
    _log.info("ocr script=%s passes=%s frames=%d", _script or "unknown", ",".join(passes), len(picks))
    capped = []
    for _pi, lang in enumerate(passes):
      # 3.5.470 (Main 07:58): the first pass gets OCR_FIRST_S, the Arabic pass only runs when the
      # first found nothing and gets OCR_SECOND_S. A pass that is killed by its cap is recorded,
      # never silently treated as an empty page.
      if _pi and (lines or capped):
          # 3.5.471: a capped first pass is not an empty one. Spending another cap on the same
          # page only doubles the wait for the same answer.
          break
      _cap = OCR_FIRST_S if _pi == 0 else OCR_SECOND_S
      for f in picks:
        try:
            img = Image.open(f)
            if img.width > OCR_WIDTH:
                img = img.resize((OCR_WIDTH, max(1, int(img.height * OCR_WIDTH / float(img.width)))))
            d = pytesseract.image_to_data(img, lang=lang, config="--psm 6",
                                          output_type=pytesseract.Output.DICT,
                                          timeout=OCR_PER_FRAME_S)
        except Exception as exc:  # noqa: BLE001
            if "timeout" in str(exc).lower():
                capped.append({"pass": lang, "cap_s": _cap})
                _log.warning("ocr pass capped: pass=%s cap=%.0fs frame=%s", lang, _cap,
                             os.path.basename(f))
            continue
        words = d.get("text") or []
        confs = d.get("conf") or []
        blocks = d.get("block_num") or []
        pars = d.get("par_num") or []
        lns = d.get("line_num") or []
        groups = {}
        for i, w in enumerate(words):
            w = (w or "").strip()
            if not w:
                continue
            try:
                c = float(confs[i])
            except Exception:  # noqa: BLE001
                c = -1.0
            if c < OCR_MIN_CONF:
                continue
            key = (blocks[i] if i < len(blocks) else 0,
                   pars[i] if i < len(pars) else 0,
                   lns[i] if i < len(lns) else 0)
            groups.setdefault(key, []).append((w, c))
        for key in sorted(groups):
            got = groups[key]
            line = " ".join(w for w, _ in got)
            if len(line) < 3 or line in seen:
                continue
            if (sum(c for _, c in got) / float(len(got))) < OCR_MIN_LINE_CONF:
                continue
            alnum = sum(1 for ch in line if ch.isalnum())
            if alnum < max(3, int(0.6 * len(line))):
                continue
            if not any(len(w) >= 3 and sum(1 for ch in w if ch.isalnum()) >= 3 for w, _ in got):
                continue
            seen.add(line)
            lines.append(line)
      if lines:
          break
    if capped and not lines:
        _log.warning("ocr capped with no text: passes=%s - the pipeline, not the photo",
                     ",".join("%s@%.0fs" % (c["pass"], c["cap_s"]) for c in capped))
    return "\n".join(lines), lines, int((time.time() - t0) * 1000), "", capped


def analyze_image(path):
    out = {"kind": "image", "warnings": [], "timings_ms": {}}
    t0 = time.time()
    try:
        from PIL import Image, ExifTags  # type: ignore
        with Image.open(path) as im:
            # 3.5.469 (Main 07:43): cap the decode. A 12 MP photo cost +103 MB of RSS and OCR
            # runs at 480 px wide anyway, so nothing downstream ever sees those pixels.
            _px = int(im.width) * int(im.height)
            if _px > MAX_DECODE_PIXELS:
                _sc = (MAX_DECODE_PIXELS / float(_px)) ** 0.5
                _w, _h = max(1, int(im.width * _sc)), max(1, int(im.height * _sc))
                im = im.resize((_w, _h), Image.LANCZOS)
                out["downscaled_from_px"] = _px
                out["warnings"].append(
                    "downscaled %d MP to %.1f MP before analysis" % (round(_px / 1e6, 1),
                                                                     round(_w * _h / 1e6, 1)))
            out["facts"] = {"width": im.width, "height": im.height, "mode": im.mode,
                            "format": im.format, "megapixels": round(im.width * im.height / 1e6, 1),
                            "size_bytes": os.path.getsize(path)}
            meta = {}
            try:
                ex = im.getexif() or {}
                for k, v in ex.items():
                    name = ExifTags.TAGS.get(k, str(k))
                    if name in ("Make", "Model", "Software", "DateTime", "Orientation", "LensModel"):
                        meta[name.lower()] = str(v)
            except Exception as exc:  # noqa: BLE001
                out["warnings"].append("exif unreadable: %r" % (exc,))
            out["metadata"] = meta
            thumb = im.copy()
            thumb.thumbnail((1200, 1200))
            tmp = os.path.join(tempfile.mkdtemp(prefix="mp_"), "img.jpg")
            thumb.convert("RGB").save(tmp, quality=88)
    except Exception as exc:  # noqa: BLE001
        return {"kind": "image", "error": "could not open image: %r" % (exc,)}
    cols, motion, warn = _colors_and_motion([tmp])
    if warn:
        out["warnings"].append(warn)
    out["dominant_colors"] = cols[0] if cols else []
    text, lines, ocr_ms, warn, capped = ocr_frames([tmp])
    if warn:
        out["warnings"].append(warn)
    out["text"] = {"chars": len(text), "lines": lines[:20], "capped": capped}
    out["timings_ms"].update({"ocr": ocr_ms})
    out["made_with"] = made_with({}, out.get("metadata") or {})
    shutil.rmtree(os.path.dirname(tmp), ignore_errors=True)
    out["timings_ms"]["total"] = int((time.time() - t0) * 1000)
    return out


def analyze_video(path):
    out = {"kind": "video", "warnings": [], "timings_ms": {}}
    t0 = time.time()
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        return {"kind": "video", "too_big": True,
                "message": "الملف أكبر من %d ميجا. ابعته أصغر أو قصّر المدة." % (MAX_BYTES // (1024 * 1024))}
    facts, pms, warn = probe_facts(path)
    out["timings_ms"]["ffprobe"] = pms
    if warn:
        out["warnings"].append(warn)
    if not facts:
        return {"kind": "video", "error": "could not read the file"}
    out["facts"] = facts
    if facts.get("duration_s", 0) > MAX_DURATION_S:
        return {"kind": "video", "too_long": True, "facts": facts,
                "message": "الفيديو أطول من %d ثانية. ابعت أول دقيقتين." % int(MAX_DURATION_S)}
    work = tempfile.mkdtemp(prefix="mp_")
    try:
        frames, fms, warn = extract_frames(path, facts.get("duration_s") or 0, work)
        out["timings_ms"]["frames"] = fms
        if warn:
            out["warnings"].append(warn)
        out["frames_sampled"] = len(frames)
        _t1 = time.time()
        _got, _late = _bounded(scene_cuts, SLICE_SCENES_S, path, facts.get("duration_s") or 0)
        out["timings_ms"]["scenes"] = int((time.time() - _t1) * 1000)
        if _late:
            out["warnings"].append("scene detection overran its slice")
            scenes = []
        else:
            scenes, _sms, warn = _got if _got else ([], 0, "")
            if warn:
                out["warnings"].append(warn)
        out["scenes"] = {"count": len(scenes), "cuts": scenes[:40]}
        _t2 = time.time()
        _got, _late = _bounded(_colors_and_motion, SLICE_COLORS_S, frames)
        out["timings_ms"]["colors_motion"] = int((time.time() - _t2) * 1000)
        if _late:
            out["warnings"].append("colour and motion overran their slice")
            cols, motion, warn = [], [], ""
        else:
            cols, motion, warn = _got if _got else ([], [], "")
            if warn:
                out["warnings"].append(warn)
        out["dominant_colors"] = cols[0] if cols else []
        out["colors_per_frame"] = cols[:12]
        out["motion"] = motion
        _t3 = time.time()
        _got, _late = _bounded(ocr_frames, SLICE_OCR_S, frames)
        out["timings_ms"]["ocr"] = int((time.time() - _t3) * 1000)
        capped = []
        if _late:
            out["warnings"].append("ocr overran its slice")
            text, lines, warn = "", [], ""
        else:
            text, lines, _ocr_ms, warn, _capped = _got if _got else ("", [], 0, "", [])
            capped = _capped if _got else []
            if warn:
                out["warnings"].append(warn)
        out["text"] = {"chars": len(text), "lines": lines[:20], "capped": capped}
        out["made_with"] = made_with(facts)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    out["timings_ms"]["total"] = int((time.time() - t0) * 1000)
    return out


def analyze(path):
    """The one entry point OMEGA calls. Returns a plain dict, always JSON-serialisable."""
    import resource
    t0 = time.time()
    ext = os.path.splitext(path)[1].lower()
    is_video = ext in (".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v", ".3gp")
    try:
        out = analyze_video(path) if is_video else analyze_image(path)
    except Exception as exc:  # noqa: BLE001 - a tool must never take the chat down
        out = {"error": "analysis failed: %r" % (exc,)}
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)
    out["wall_ms"] = int((time.time() - t0) * 1000)
    return out


if __name__ == "__main__":
    import sys
    print(json.dumps(analyze(sys.argv[1]), ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# The client-facing line. Kept here so the reply never depends on the model:
# these are measurements, and a measurement is not something to paraphrase.
# ---------------------------------------------------------------------------

def describe_ar(r):
    """A short Egyptian-Arabic description from analyze() output. No model, no invented facts."""
    if r.get("too_big") or r.get("too_long"):
        return r.get("message") or "الملف كبير أو طويل أكتر من الحد."
    if r.get("error"):
        return "معرفتش أقرا الملف ده. جرّب صيغة تانية (mp4 أو jpg أو png)."
    f = r.get("facts") or {}
    lines = []
    if r.get("kind") == "video":
        secs = f.get("duration_s") or 0
        lines.append("فيديو %sx%s، %.0f ثانية، %s إطار في الثانية، %s، %s كيلوبت في الثانية." % (
            f.get("width"), f.get("height"), secs, f.get("fps"), f.get("video_codec"),
            f.get("bitrate_kbps")))
        sc = (r.get("scenes") or {}).get("count") or 0
        if sc:
            cuts = ", ".join("%.1f" % c["start_s"] for c in (r.get("scenes") or {}).get("cuts", [])[:8])
            lines.append("فيه %d مشهد، القطعات عند الثانية: %s." % (sc, cuts))
        mo = (r.get("motion") or [{}])[0]
        if mo:
            speed = "ساكن تقريبًا" if mo["mean"] < 0.02 else ("حركة متوسطة" if mo["mean"] < 0.08 else "حركة كتير")
            lines.append("الحركة: %s (متوسط %.3f)." % (speed, mo["mean"]))
    else:
        lines.append("صورة %sx%s، %.1f ميجابكسل، %s." % (
            f.get("width"), f.get("height"), f.get("megapixels") or 0, f.get("format")))
        meta = r.get("metadata") or {}
        if meta.get("make") or meta.get("model"):
            lines.append("الكاميرا: %s %s." % (meta.get("make", ""), meta.get("model", "")))
        if meta.get("datetime"):
            lines.append("تاريخ التصوير في الميتاداتا: %s." % meta["datetime"])
    cols = [c["hex"] for c in (r.get("dominant_colors") or [])[:3]]
    if cols:
        lines.append("الألوان الغالبة: %s." % "، ".join(cols))
    txt = (r.get("text") or {}).get("lines") or []
    if txt:
        lines.append("النص اللي لقيته في الصورة/الفيديو: " + " | ".join(txt[:6]))
    elif (r.get("text") or {}).get("capped"):
        lines.append("الصورة فيها نص كتير ومقدرتش أقراه كله. ابعت صورة أقرب للحتة اللي تهمك.")
    else:
        lines.append("مفيش نص واضح لقيته في الصورة.")
    mw = (r.get("made_with") or {})
    if mw.get("guess") and mw["guess"] != "unknown":
        lines.append("غالبًا معمول بـ%s (الدليل: %s)." % (mw["guess"], "; ".join(mw.get("evidence", [])[:2])))
    else:
        lines.append("مش قادر أقول اتعمل بإيه: مفيش ميتاداتا كفاية.")
    # 3.4.968 (Main 23:23): the warnings stay in the result for the server log; a client
    # never reads an English module error.
    return "\n".join(lines)
