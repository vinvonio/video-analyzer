#!/usr/bin/env python3
"""
measure.py (Skill 1: video-style-blueprint) - precision measurements emitting universal,
tool-agnostic specs (zero proprietary syntax) with explicit confidence gating for graceful fallback.

Subcommands
  ocr     VIDEO OUTDIR   on-screen text timeline: text, timing, x%/y%, box_h%, fg/bg hex + confidence status
  camera  VIDEO          per-shot global camera move (static / pan / tilt / zoom / handheld / unmeasured)
  ease    VIDEO START    fit universal motion curve (cubic-bezier / spring / steps / bounce) + duration/delay/overshoot
  color   VIDEO TIME     exact median hex of a flat region (--box) or top whole-frame colors

Needs ffmpeg. ocr needs tesseract. camera/ease need opencv + numpy.
"""
import argparse
import difflib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    import numpy as np
except ImportError:
    np = None
try:
    from PIL import Image
except ImportError:
    Image = None
try:
    import cv2
except ImportError:
    cv2 = None

from video_evidence import probe, sh, mmss


def die(msg: str):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def need(mod, name: str, hint: str):
    if mod is None:
        die(f"{name} is required for this command ({hint})")


def decode_frames(video, start: float, dur: float, fps: float, width: int, crop=None, color: bool = False):
    info = probe(video)
    sw, sh_ = info["width"], info["height"]
    if crop:
        cw, ch_ = [int(x) for x in crop.split(":")[:2]]
        sw, sh_ = cw, ch_
    w = int(width) if sw > width else sw
    w = max(2, w - (w % 2))
    h = max(2, 2 * int(round(sh_ * w / max(sw, 1) / 2)))
    vf = (f"crop={crop}," if crop else "") + (f"fps={fps}," if fps else "") + f"scale={w}:{h}:flags=area," + ("format=rgb24" if color else "format=gray")
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(video),
         "-an", "-vf", vf, "-f", "rawvideo", "-"],
        capture_output=True,
    )
    ch = 3 if color else 1
    n = len(r.stdout) // (w * h * ch)
    if n == 0:
        die("no frames decoded: " + r.stderr.decode(errors="replace")[-300:])
    arr = np.frombuffer(r.stdout[: n * w * h * ch], dtype=np.uint8).reshape((n, h, w, ch) if color else (n, h, w))
    return arr, w, h


# =============================================================== ocr
def run_tesseract(img_path, psm: int = 11, lang: str = "eng") -> list:
    r = subprocess.run(
        ["tesseract", str(img_path), "stdout", "-l", lang, "--psm", str(psm), "tsv"],
        capture_output=True, text=True, errors="replace",
    )
    words = []
    for ln in r.stdout.splitlines()[1:]:
        c = ln.split("\t")
        if len(c) < 12 or not c[11].strip():
            continue
        try:
            conf = float(c[10])
        except ValueError:
            continue
        if conf < 0:
            continue
        words.append({
            "block": int(c[2]), "par": int(c[3]), "line": int(c[4]),
            "x": int(c[6]), "y": int(c[7]), "w": int(c[8]), "h": int(c[9]),
            "conf": conf, "text": c[11].strip(),
        })
    return words


def group_lines(words: list) -> list:
    lines = {}
    for w in words:
        lines.setdefault((w["block"], w["par"], w["line"]), []).append(w)
    out = []
    for ws in lines.values():
        ws.sort(key=lambda w: w["x"])
        x0, y0 = min(w["x"] for w in ws), min(w["y"] for w in ws)
        x1, y1 = max(w["x"] + w["w"] for w in ws), max(w["y"] + w["h"] for w in ws)
        out.append({
            "text": " ".join(w["text"] for w in ws),
            "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0,
            "conf": sum(w["conf"] for w in ws) / len(ws),
            "n": len(ws),
        })
    return out


def text_colors(rgb, box):
    """Foreground / background hex of a text box with safe edge clamping (no negative-index wraparound)."""
    x, y, w, h = box
    H, W = rgb.shape[:2]
    pad = max(3, h // 4)
    X0, Y0 = max(0, x - pad), max(0, y - pad)
    X1, Y1 = min(W, x + w + pad), min(H, y + h + pad)
    crop = rgb[Y0:Y1, X0:X1].reshape(-1, 3).astype(float)
    if crop.size == 0:
        return "#ffffff", "#000000"
    strips = [
        rgb[Y0:Y1, X0:min(W, X0 + 2)].reshape(-1, 3),
        rgb[Y0:Y1, max(0, X1 - 2):X1].reshape(-1, 3),
        rgb[Y0:min(H, Y0 + 2), X0:X1].reshape(-1, 3),
        rgb[max(0, Y1 - 2):Y1, X0:X1].reshape(-1, 3),
    ]
    ring = np.concatenate([s for s in strips if s.size > 0], axis=0).astype(float)
    bg = np.median(ring, axis=0) if ring.size else np.median(crop, axis=0)
    d = np.linalg.norm(crop - bg, axis=1)
    k = max(5, int(len(d) * 0.04))
    fg = crop[np.argsort(-d)[:min(k, len(d))]].mean(axis=0)
    hexf = lambda c: "#%02x%02x%02x" % tuple(int(round(np.clip(v, 0, 255))) for v in c)
    return hexf(fg), hexf(bg)


def cmd_ocr(a):
    need(np, "numpy", "pip install numpy")
    need(Image, "Pillow", "pip install pillow")
    if not shutil.which("tesseract"):
        die("tesseract not found. Fall back to reading text visually from video_evidence.py frame --crop and tag [O].")
    info = probe(a.video)
    dur = info["duration_s"]
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    n = min(a.max_frames, max(4, int(dur * a.fps)))
    times = [round(dur * (i + 0.5) / n, 2) for i in range(n)]
    step = dur / max(n, 1)
    tmp = Path(tempfile.mkdtemp(prefix="ocr_"))
    samples = []
    try:
        for i, t in enumerate(times):
            p = tmp / f"f{i:03d}.png"
            sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(a.video),
                "-frames:v", "1", "-vf", f"scale='min(iw,{a.width})':-2,format=rgb24", str(p)])
            if not p.exists():
                continue
            im = Image.open(p).convert("RGB")
            rgb = np.asarray(im)
            H, W = rgb.shape[:2]
            gray = np.asarray(im.convert("L"))
            dark = gray.mean() < 128
            variants = [(True, "inv"), (False, "raw")] if dark else [(False, "raw"), (True, "inv")]
            best = []
            for invert, tag in variants:
                q = tmp / f"f{i:03d}_{tag}.png"
                (Image.fromarray(255 - gray) if invert else Image.fromarray(gray)).save(q)
                words = [w for w in run_tesseract(q, a.psm, a.lang)
                         if w["conf"] >= a.min_conf and re.search(r"[A-Za-z0-9]", w["text"])]
                if len(words) > len(best):
                    best = words
                if len(best) >= 3:
                    break
            for ln in group_lines(best):
                if len(re.sub(r"[^A-Za-z0-9]", "", ln["text"])) < 2 or ln["conf"] < a.min_conf:
                    continue
                if ln["h"] < 0.012 * H or ln["h"] > 0.45 * H:
                    continue
                fg, bg = text_colors(rgb, (ln["x"], ln["y"], ln["w"], ln["h"]))
                samples.append({
                    "t": t, "text": ln["text"],
                    "cx_pct": round(100 * (ln["x"] + ln["w"] / 2) / W, 1),
                    "cy_pct": round(100 * (ln["y"] + ln["h"] / 2) / H, 1),
                    "w_pct": round(100 * ln["w"] / W, 1),
                    "box_h_pct": round(100 * ln["h"] / H, 2),
                    "fg": fg, "bg": bg, "conf": round(ln["conf"]),
                })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    spans = []
    for s in samples:
        for sp in spans:
            if (abs(sp["cx_pct"] - s["cx_pct"]) < 6 and abs(sp["cy_pct"] - s["cy_pct"]) < 6
                    and difflib.SequenceMatcher(None, norm(sp["text"]), norm(s["text"])).ratio() > 0.8
                    and s["t"] - sp["last_t"] <= step * 2.5):
                sp["last_t"] = s["t"]
                sp["hits"] += 1
                if s["conf"] > sp["conf"]:
                    sp.update({k: s[k] for k in ("text", "conf", "fg", "bg", "box_h_pct", "w_pct")})
                break
        else:
            spans.append(dict(s, first_t=s["t"], last_t=s["t"], hits=1))
    for sp in spans:
        sp["start_s"] = round(max(0.0, sp.pop("first_t") - step / 2), 2)
        sp["end_s"] = round(min(dur, sp.pop("last_t") + step / 2), 2)
        sp.pop("t", None)
    spans.sort(key=lambda s: (s["start_s"], s["cy_pct"]))

    mean_conf = round(sum(s["conf"] for s in spans) / len(spans), 1) if spans else 0.0
    if not spans:
        status, rec_tag = "fallback_required", "O"
        fallback_note = "Zero text lines passed OCR confidence. Retry at most twice with --psm 6/--min-conf 45, or inspect frames visually [O]."
    elif mean_conf < 68.0:
        status, rec_tag = "low_confidence", "O"
        fallback_note = f"Mean OCR confidence is low ({mean_conf}). Verify text size/spelling visually via video_evidence.py frame --crop and tag [O]."
    else:
        status, rec_tag = "ok", "M"
        fallback_note = ""

    payload = {
        "video": str(a.video),
        "status": status,
        "recommended_tag": rec_tag,
        "mean_conf": mean_conf,
        "fallback_note": fallback_note,
        "sample_interval_s": round(step, 2),
        "lines": spans,
    }
    (out / "ocr_timeline.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    L = [
        f"# On-screen text (OCR) [{rec_tag}] (status: {status}, mean_conf: {mean_conf})", "",
        f"{len(spans)} text lines from {len(times)} frames (every ~{step:.1f}s). Times are +-{step / 2:.1f}s.",
        "Font size estimate = box_h_pct / 0.85..0.98 (verify exact proportions visually if critical).",
    ]
    if fallback_note:
        L += ["", f"**Fallback note:** {fallback_note}"]
    L += ["", "| start | end | text | x% | y% | box_h% | color on bg | conf |", "|---|---|---|---|---|---|---|---|"]
    for s in spans:
        L.append(f"| {mmss(s['start_s'])} | {mmss(s['end_s'])} | {s['text'][:60]} | {s['cx_pct']} | {s['cy_pct']} | {s['box_h_pct']} | {s['fg']} on {s['bg']} | {s['conf']} |")
    (out / "ocr_timeline.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    print(f"\n-> {out / 'ocr_timeline.json'}", file=sys.stderr)


# =============================================================== camera
def cmd_camera(a):
    need(np, "numpy", "pip install numpy")
    need(cv2, "opencv", "pip install opencv-python-headless")
    info = probe(a.video)
    dur = info["duration_s"]
    t_end = min(dur, a.max_seconds)
    fr, w, h = decode_frames(a.video, 0.0, t_end, a.fps, a.width)
    n = len(fr)
    cx, cy = w * 0.5, h * 0.5
    steps = []
    for i in range(1, n):
        A, B = fr[i - 1], fr[i]
        rec = {"t": i / a.fps, "ok": False}
        if float(np.abs(A.astype(np.int16) - B.astype(np.int16)).mean() / 255.0) < 0.2:
            p0 = cv2.goodFeaturesToTrack(A, maxCorners=250, qualityLevel=0.01, minDistance=7)
            if p0 is not None and len(p0) >= 12:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(A, B, p0, None, winSize=(21, 21), maxLevel=3)
                if st is not None:
                    good = st.ravel() == 1
                    if good.sum() >= 12:
                        M, inl = cv2.estimateAffinePartial2D(p0[good], p1[good], method=cv2.RANSAC, ransacReprojThreshold=1.5)
                        if M is not None:
                            tx = (M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx) / w
                            ty = (M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy) / h
                            ls = math.log(max(math.hypot(M[0, 0], M[1, 0]), 1e-6))
                            ir = float(inl.mean())
                            rec.update(tx=tx, ty=ty, ls=ls, inl=ir,
                                       ok=(ir >= 0.6 and abs(tx) < 0.06 and abs(ty) < 0.06 and abs(ls) < 0.06))
        steps.append(rec)

    win = a.window
    nb = int(math.ceil(t_end / win))
    bins = []
    for k in range(nb):
        t0, t1 = k * win, min(t_end, (k + 1) * win)
        seg = [r for r in steps if t0 <= r["t"] < t1]
        okr = [r for r in seg if r["ok"]]
        row = {"t0": t0, "t1": t1}
        if len(okr) < max(3, 0.5 * len(seg)):
            row["label"] = "unmeasured"
        else:
            tx = np.array([r["tx"] for r in okr])
            ty = np.array([r["ty"] for r in okr])
            ls = np.array([r["ls"] for r in okr])
            sc = len(seg) / len(okr)
            px, py = tx.sum() * sc * 100.0, ty.sum() * sc * 100.0
            zm = (math.exp(ls.sum() * sc) - 1.0) * 100.0
            jit = float(np.sqrt((np.var(tx) + np.var(ty)) / 2) * 100.0)
            dur_w = max(t1 - t0, 1e-6)
            lab = []
            if abs(zm) / dur_w >= a.min_zoom_rate:
                lab.append("zoom IN" if zm > 0 else "zoom OUT")
            if abs(px) / dur_w >= a.min_pan_rate:
                lab.append("pan " + ("right (content moves left)" if px < 0 else "left (content moves right)"))
            if abs(py) / dur_w >= a.min_pan_rate:
                lab.append("tilt " + ("down (content moves up)" if py < 0 else "up (content moves down)"))
            if not lab and jit >= a.min_jitter_pct:
                lab.append("handheld / shake")
            row.update(label=", ".join(lab) or "static", pan=px, tilt=py, zoom=zm, jit=jit)
        bins.append(row)

    segs = []
    for r in bins:
        if segs and segs[-1]["label"] == r["label"]:
            m = segs[-1]
            m["t1"] = r["t1"]
            for k_ in ("pan", "tilt", "zoom"):
                if k_ in r or k_ in m:
                    m[k_] = m.get(k_, 0.0) + r.get(k_, 0.0)
            if "jit" in r or "jit" in m:
                m["jit"] = max(m.get("jit", 0.0), r.get("jit", 0.0))
            m["n"] += 1
        else:
            segs.append(dict(r, n=1))
    for m in segs:
        if (m["t1"] - m["t0"]) < 1.5 and re.search(r"pan|tilt", m["label"]) and "zoom" not in m["label"]:
            m["label"] = "brief drift (likely element motion, not camera)"

    res = {
        "sample_fps": a.fps,
        "window_s": win,
        "analysed_seconds": round(t_end, 1),
        "segments": [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in s_.items()} for s_ in segs],
        "caveat": "Global optical-flow estimate. 'unmeasured' = dissolves, cuts, or large foreground motion. Zoom % is cumulative image-space scale.",
    }
    if a.out:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"{'time':>13}  {'camera move':46} {'pan x%':>7} {'tilt y%':>8} {'zoom%':>7} {'jitter%':>8}")
    for r in res["segments"]:
        print(f"{r['t0']:>6.1f}-{r['t1']:<6.1f}  {r['label'][:46]:46} {r.get('pan', ''):>7} {r.get('tilt', ''):>8} {r.get('zoom', ''):>7} {r.get('jit', ''):>8}")
    print("\n" + res["caveat"])


# =============================================================== universal ease fitter
def _eval_cubic_bezier(x1: float, y1: float, x2: float, y2: float, p: float) -> float:
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    cx = 3.0 * x1
    bx = 3.0 * (x2 - x1) - cx
    ax = 1.0 - cx - bx
    cy = 3.0 * y1
    by = 3.0 * (y2 - y1) - cy
    ay = 1.0 - cy - by
    X = lambda t: ((ax * t + bx) * t + cx) * t
    Y = lambda t: ((ay * t + by) * t + cy) * t
    dX = lambda t: (3.0 * ax * t + 2.0 * bx) * t + cx
    t = p
    for _ in range(8):
        e = X(t) - p
        if abs(e) < 1e-6:
            return Y(t)
        d = dX(t)
        if abs(d) < 1e-6:
            break
        t -= e / d
    lo, hi, t = 0.0, 1.0, p
    for _ in range(40):
        x = X(t)
        if abs(x - p) < 1e-6:
            break
        if x < p:
            lo = t
        else:
            hi = t
        t = 0.5 * (lo + hi)
    return Y(t)


def _spring_fn(os_frac: float):
    L = math.log(os_frac)
    z = -L / math.sqrt(math.pi ** 2 + L * L)
    wd = math.sqrt(1.0 - z * z)
    Ts = 5.3 / z
    x = lambda tau: 1.0 - math.exp(-z * tau) * (math.cos(wd * tau) + (z / wd) * math.sin(wd * tau))
    resid = 1.0 - x(Ts)
    return lambda p: x(min(max(p, 0.0), 1.0) * Ts) + resid * (min(max(p, 0.0), 1.0) ** 2) * (3.0 - 2.0 * min(max(p, 0.0), 1.0))


def _bounce_out(p: float) -> float:
    n, d = 7.5625, 2.75
    if p < 1.0 / d:
        return n * p * p
    if p < 2.0 / d:
        p -= 1.5 / d
        return n * p * p + 0.75
    if p < 2.5 / d:
        p -= 2.25 / d
        return n * p * p + 0.9375
    p -= 2.625 / d
    return n * p * p + 0.984375


def _steps_end(count: int):
    return lambda p: 1.0 if p >= 1.0 else math.floor(max(0.0, p) * count) / count


# Universal curve catalog (zero proprietary tokens); overshoot y1 calibrated via 4*(y1-1)^3 / (3*y1-2)^2
BEZIER_PRESETS = {
    "linear":               ([0.00, 0.00, 1.00, 1.00], 0.0),
    "ease-in-sine":         ([0.12, 0.00, 0.39, 0.00], 0.0),
    "ease-out-sine":        ([0.61, 1.00, 0.88, 1.00], 0.0),
    "ease-in-out-sine":     ([0.37, 0.00, 0.63, 1.00], 0.0),
    "ease-in-quad":         ([0.11, 0.00, 0.50, 0.00], 0.0),
    "ease-out-quad":        ([0.50, 1.00, 0.89, 1.00], 0.0),
    "ease-in-out-quad":     ([0.45, 0.00, 0.55, 1.00], 0.0),
    "ease-in-cubic":        ([0.32, 0.00, 0.67, 0.00], 0.0),
    "ease-out-cubic":       ([0.33, 1.00, 0.68, 1.00], 0.0),
    "ease-in-out-cubic":    ([0.65, 0.00, 0.35, 1.00], 0.0),
    "ease-out-quart":       ([0.25, 1.00, 0.50, 1.00], 0.0),
    "ease-in-out-quart":    ([0.76, 0.00, 0.24, 1.00], 0.0),
    "ease-out-quint":       ([0.22, 1.00, 0.36, 1.00], 0.0),
    "ease-out-expo":        ([0.16, 1.00, 0.30, 1.00], 0.0),
    "ease-out-overshoot-4": ([0.34, 1.35, 0.64, 1.00], 4.0),
    "ease-out-overshoot-8": ([0.34, 1.50, 0.64, 1.00], 8.0),
    "ease-out-overshoot-14":([0.34, 1.69, 0.64, 1.00], 14.0),
    "ease-out-overshoot-22":([0.34, 1.92, 0.64, 1.00], 22.0),
}

CANDIDATES = {}
for _name, (_bz, _os) in BEZIER_PRESETS.items():
    CANDIDATES[_name] = ("cubic-bezier", (lambda b=_bz: lambda p: _eval_cubic_bezier(b[0], b[1], b[2], b[3], p))(), {"bezier": _bz, "overshoot_pct": _os})
for _os in (0.04, 0.08, 0.14, 0.22):
    CANDIDATES[f"spring-{int(_os*100)}pct"] = ("spring", _spring_fn(_os), {"overshoot_frac": _os})
CANDIDATES["bounce-out"] = ("bounce", _bounce_out, {"bounces": 4, "bounciness": 0.75})
for _st in (4, 6, 8, 12):
    CANDIDATES[f"steps-{_st}"] = ("steps", _steps_end(_st), {"count": _st, "jump_term": "end"})

_Q = np.linspace(0.0, 1.0, 1001) if np is not None else None
_TABLE = {}


def _table(name: str):
    if name not in _TABLE:
        fn = CANDIDATES[name][1]
        _TABLE[name] = np.array([fn(float(x)) for x in _Q])
    return _TABLE[name]


def _universal_curve_obj(name: str, dur_s: float) -> dict:
    ctype, _, meta = CANDIDATES[name]
    if ctype == "cubic-bezier":
        b = meta["bezier"]
        return {
            "type": "cubic-bezier",
            "bezier": b,
            "css": f"cubic-bezier({b[0]:g}, {b[1]:g}, {b[2]:g}, {b[3]:g})",
            "overshoot_pct": meta["overshoot_pct"],
        }
    if ctype == "spring":
        os_f = meta["overshoot_frac"]
        L = math.log(os_f)
        zeta = -L / math.sqrt(math.pi ** 2 + L * L)
        Ts = 5.3 / zeta
        wn = Ts / max(dur_s, 0.08)
        stiffness = round(wn * wn, 1)
        damping = round(2.0 * zeta * wn, 2)
        lo, hi = 1.0, 2.5
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            os_mid = (4.0 * (mid - 1.0) ** 3) / ((3.0 * mid - 2.0) ** 2)
            if os_mid < os_f:
                lo = mid
            else:
                hi = mid
        approx_y1 = round(0.5 * (lo + hi), 2)
        return {
            "type": "spring",
            "stiffness": stiffness,
            "damping": damping,
            "mass": 1.0,
            "overshoot_pct": round(os_f * 100.0, 1),
            "settling_s": round(dur_s, 3),
            "cubic_bezier_approx": [0.22, approx_y1, 0.36, 1.0],
        }
    if ctype == "steps":
        cnt = meta["count"]
        jt = meta["jump_term"]
        return {"type": "steps", "count": cnt, "jump_term": jt, "css": f"steps({cnt}, {jt})"}
    return {
        "type": "bounce",
        "bounces": meta["bounces"],
        "bounciness": meta["bounciness"],
        "cubic_bezier_approx": [0.22, 1.25, 0.36, 1.0],
    }


def progress_curves(fr):
    f = fr.astype(np.float32)
    f0, fN = f[0], f[-1]
    d = (fN - f0).ravel()
    dn = float(d @ d)
    out = {}
    if dn > 1e-6:
        out["fade"] = (np.array([float(((x - f0).ravel() @ d) / dn) for x in f]), True)

    if cv2 is not None:
        g = fr.astype(np.uint8)
        H, W = g[0].shape
        diff = (np.abs(g[-1].astype(np.int16) - g[0].astype(np.int16)) > 25).astype(np.uint8)
        diff = cv2.dilate(diff, np.ones((5, 5), np.uint8))
        nlab, _, stats, _ = cv2.connectedComponentsWithStats(diff)
        best, tpl = 0.0, None
        for i in range(1, nlab):
            x, y, w, h, area = stats[i]
            if area < 40 or w < 8 or h < 8:
                continue
            x0, y0, x1, y1 = max(0, x - 4), max(0, y - 4), min(W, x + w + 4), min(H, y + h + 4)
            patch = g[-1][y0:y1, x0:x1]
            ring_parts = [
                g[-1][max(0, y0 - 6):y0, x0:x1].ravel(),
                g[-1][y1:min(H, y1 + 6), x0:x1].ravel(),
                g[-1][y0:y1, max(0, x0 - 6):x0].ravel(),
                g[-1][y0:y1, x1:min(W, x1 + 6)].ravel(),
            ]
            ring = np.concatenate([p for p in ring_parts if p.size > 0]) if any(p.size > 0 for p in ring_parts) else np.array([])
            contrast = abs(float(patch.mean()) - float(ring.mean())) if ring.size else 0.0
            if contrast > best and patch.std() > 3:
                best, tpl = contrast, patch
        if tpl is not None and best > 6:
            pos, score = [], []
            for fm in g:
                m = cv2.matchTemplate(fm, tpl, cv2.TM_CCOEFF_NORMED)
                _, mx, _, loc = cv2.minMaxLoc(m)
                pos.append(loc)
                score.append(mx)
            pos = np.array(pos, float)
            score = np.array(score)
            ok = score > 0.75
            if ok.sum() >= 4:
                start, end = pos[ok][0], pos[ok][-1]
                vec = end - start
                L = np.linalg.norm(vec)
                if L > 3:
                    pr = ((pos - start) @ vec) / (L * L)
                    pr[~ok] = np.nan
                    out["move"] = (pr, L >= 8)

    g = fr.astype(np.int16)
    bgv = float(np.median(np.concatenate([g[-1][:3].ravel(), g[-1][-3:].ravel(), g[-1][:, :3].ravel(), g[-1][:, -3:].ravel()])))
    ext, cxs, cys = [], [], []
    for fm in g:
        ys, xs = np.where(np.abs(fm - bgv) > 20)
        if len(xs) < 12:
            ext.append(0.0); cxs.append(np.nan); cys.append(np.nan)
        else:
            ext.append(float(max(xs.max() - xs.min() + 1, ys.max() - ys.min() + 1)))
            cxs.append((xs.max() + xs.min()) / 2.0)
            cys.append((ys.max() + ys.min()) / 2.0)
    ext = np.array(ext)
    e0, eN = ext[0], ext[-1]
    if abs(eN - e0) > 6:
        pr = (ext - e0) / (eN - e0)
        inter = int(((pr > 0.1) & (pr < 0.9)).sum())
        big = ext > 0.3 * max(eN, e0)
        drift = 0.0
        if big.sum() >= 3:
            drift = float(max(
                np.nanmax(np.array(cxs)[big]) - np.nanmin(np.array(cxs)[big]),
                np.nanmax(np.array(cys)[big]) - np.nanmin(np.array(cys)[big]),
            )) / max(eN, e0, 1.0)
        out["scale"] = (pr, inter >= 4 and abs(eN - e0) / max(eN, e0, 1.0) > 0.15 and drift < 0.2)
    return out


def fit_ease(t, p, fps: float):
    p = np.asarray(p, float)
    good = ~np.isnan(p)
    t, p = t[good], p[good]
    if len(t) < 4:
        return None, 0
    mono = np.maximum.accumulate(np.clip(p, -0.2, 1.4))
    on_i = int(np.argmax(mono > 0.03)) if (mono > 0.03).any() else 0
    off_i = int(np.argmax(mono > 0.97)) if (mono > 0.97).any() else len(t) - 1
    active_frames = max(0, off_i - on_i + 1)
    t_on = t[max(on_i - 1, 0)]
    base = max(t[off_i] - t_on, 2.0 / fps)
    span = t[-1] - t[0]
    delays = np.arange(t_on - 0.7 * base, t_on + 2.01 / fps, 0.5 / fps)
    delays = delays[delays >= t[0] - 1e-9]
    durs = np.unique(np.round(np.geomspace(
        max(0.7 * base, 1.0 / fps),
        min(max(3.5 * base, 4.0 / fps), max(span, 2.0 / fps) * 1.05),
        75,
    ), 4))
    res = []
    for name in CANDIDATES:
        tab = _table(name)
        best = None
        for t0 in delays:
            q = np.clip((t[None, :] - t0) / durs[:, None], 0.0, 1.0)
            pred = np.interp(q, _Q, tab)
            err = np.sqrt(np.mean((pred - p[None, :]) ** 2, axis=1))
            j = int(np.argmin(err))
            if best is None or err[j] < best[0]:
                best = (float(err[j]), float(t0), float(durs[j]))
        res.append({
            "preset": name,
            "rmse": round(best[0], 4),
            "delay_s": round(best[1], 3),
            "dur_s": round(best[2], 3),
            "curve": _universal_curve_obj(name, best[2]),
        })
    res.sort(key=lambda r: r["rmse"])
    return res, active_frames


def cmd_ease(a):
    need(np, "numpy", "pip install numpy")
    info = probe(a.video)
    fps = a.fps or info["fps"] or 30.0
    fr, _, _ = decode_frames(a.video, float(a.start), a.dur, fps, a.width, crop=a.crop)
    if len(fr) < 5:
        die("fewer than 5 frames decoded; check START/--dur and --fps")
    t = np.arange(len(fr)) / fps
    curves = progress_curves(fr)
    if not curves:
        report = {
            "status": "fallback_required",
            "recommended_tag": "O",
            "reason": "no motion delta detected in window; retry at most twice with tighter --crop/START or inspect via video_evidence.py motion",
        }
        print(json.dumps(report, indent=2))
        if a.out:
            p = Path(a.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return

    names = {"fade": "fade / opacity", "move": "translate / slide", "scale": "scale / grow"}
    pref = a.mode if a.mode in curves else next(
        (m for m in ("scale", "move", "fade") if m in curves and curves[m][1]),
        "fade" if "fade" in curves else next(iter(curves)),
    )
    print(f"{len(fr)} frames at {fps:g} fps from {a.start}s ({1000 / fps:.0f} ms/frame).\n")
    report = {"selected_mode": pref, "status": "fallback_required", "recommended_tag": "O", "fps": fps, "start_window_s": float(a.start), "modes": {}}

    for mode in [pref] + [m for m in curves if m != pref]:
        p = curves[mode][0]
        fit, active_frames = fit_ease(t, p, fps)
        if not fit:
            continue
        peak = float(np.nanmax(p))
        over_pct = round(max(0.0, peak - 1.0) * 100.0, 1)
        best = fit[0]
        close = [f["preset"] for f in fit[1:6] if f["rmse"] - best["rmse"] < 0.006]

        if best["rmse"] < 0.04 and active_frames >= 5:
            status, conf, tag = "ok", "high", "M"
            note = "Clean fit; confirm visually on a motion strip for double-source [M]."
        elif best["rmse"] < 0.08 and active_frames >= 4:
            status, conf, tag = "low_confidence", "medium", "O"
            note = "Moderate noise or short duration (<5 active frames); cross-check with video_evidence.py motion and tag [O]."
        else:
            status, conf, tag = "fallback_required", "poor", "O"
            note = "Fit failed confidence threshold (noisy/moving background). Max 2 retries; fall back to visual frame-strip estimation [O]."

        entry = {
            "status": status,
            "confidence": conf,
            "recommended_tag": tag,
            "active_frames": active_frames,
            "abs_start_s": round(float(a.start) + best["delay_s"], 3),
            "duration_s": best["dur_s"],
            "observed_overshoot_pct": over_pct,
            "rmse": best["rmse"],
            "preset_label": best["preset"],
            "curve": best["curve"],
            "near_equivalents": close,
            "note": note,
        }
        report["modes"][mode] = entry
        if mode == pref:
            report["status"] = status
            report["recommended_tag"] = tag
            print(f"[{names[mode]}] <- SELECTED  (status: {status}, confidence: {conf}, tag: [{tag}])")
            print(f"  start: {entry['abs_start_s']}s | duration: {entry['duration_s']}s | active frames: {active_frames} | rmse: {best['rmse']}")
            print(f"  observed overshoot: {over_pct}% | near-equivalents: {close or 'none'}")
            print(f"  universal curve: {json.dumps(best['curve'])}")
            print(f"  guidance: {note}\n")
        else:
            print(f"[secondary mode {names[mode]}] {best['preset']} rmse={best['rmse']} (not selected)\n")

    if a.out:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, indent=2), encoding="utf-8")


# =============================================================== color
def cmd_color(a):
    need(np, "numpy", "pip install numpy")
    need(Image, "Pillow", "pip install pillow")
    tmp_dir = Path(tempfile.mkdtemp(prefix="color_"))
    try:
        tmp = tmp_dir / "f.png"
        vf = (f"crop={a.box}," if a.box else "") + "format=rgb24"
        sh(["ffmpeg", "-v", "error", "-y", "-ss", str(a.time), "-i", str(a.video),
            "-frames:v", "1", "-vf", vf, str(tmp)])
        if not tmp.exists():
            die("could not extract frame")
        arr = np.asarray(Image.open(tmp).convert("RGB")).reshape(-1, 3)
        hexf = lambda c: "#%02x%02x%02x" % tuple(int(round(v)) for v in c)
        if a.box:
            med = hexf(np.median(arr, axis=0))
            std = arr.std(axis=0).round(1).tolist()
            print(f"median color of box {a.box} at {a.time}s: {med}  (std {std}; flat interiors have std < 3)")
        else:
            q = (arr // 8) * 8 + 4
            cnt = Counter(map(tuple, q[:: max(1, len(q) // 200000)]))
            tot = sum(cnt.values())
            print("most common colors (8-level bins):")
            for c, n in cnt.most_common(a.top):
                print(f"  {hexf(c)}  {100 * n / tot:.1f}%")
        print("Note: H.264/BT.709 video stays within ~+-4/channel on flat interiors; avoid antialiased edges.")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    o = sp.add_parser("ocr")
    o.add_argument("video")
    o.add_argument("outdir")
    o.add_argument("--fps", type=float, default=1.0)
    o.add_argument("--max-frames", type=int, default=60)
    o.add_argument("--width", type=int, default=1600)
    o.add_argument("--psm", type=int, default=11)
    o.add_argument("--lang", default="eng")
    o.add_argument("--min-conf", type=float, default=55)
    o.set_defaults(fn=cmd_ocr)

    c = sp.add_parser("camera")
    c.add_argument("video")
    c.add_argument("--fps", type=float, default=6)
    c.add_argument("--width", type=int, default=320)
    c.add_argument("--max-seconds", type=float, default=240)
    c.add_argument("--window", type=float, default=1.0)
    c.add_argument("--min-zoom-rate", type=float, default=0.5)
    c.add_argument("--min-pan-rate", type=float, default=1.0)
    c.add_argument("--min-jitter-pct", type=float, default=0.35)
    c.add_argument("-o", "--out", help="optional JSON output path")
    c.set_defaults(fn=cmd_camera)

    e = sp.add_parser("ease")
    e.add_argument("video")
    e.add_argument("start", help="seconds just BEFORE the motion begins")
    e.add_argument("--dur", type=float, default=1.2)
    e.add_argument("--crop", help="W:H:X:Y in source pixels around ONE moving element")
    e.add_argument("--mode", choices=["move", "scale", "fade"])
    e.add_argument("--fps", type=float)
    e.add_argument("--width", type=int, default=640)
    e.add_argument("-o", "--out", help="optional JSON output path")
    e.set_defaults(fn=cmd_ease)

    k = sp.add_parser("color")
    k.add_argument("video")
    k.add_argument("time")
    k.add_argument("--box", help="W:H:X:Y of a flat region")
    k.add_argument("--top", type=int, default=6)
    k.set_defaults(fn=cmd_color)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()