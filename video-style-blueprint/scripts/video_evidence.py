#!/usr/bin/env python3
"""
video_evidence.py (Skill 1: video-style-blueprint) - gather measurable evidence and visual strips
from a reference video so style analysis rests on numbers and frames instead of guesses.

Subcommands
  extract  VIDEO OUTDIR   full evidence pass (probe, debounced cuts, keyframes, contact sheets,
                          palette, motion, audio, optional transcript)
  hook     VIDEO OUT.jpg  dedicated 0-3s opening hook forensics strip
  sheet    VIDEO OUT.jpg  annotated scene-type contact sheet (from --scenes or --scenes-json)
  frame    VIDEO TIME     one frame at TIME seconds (optionally cropped) for close reading
  motion   VIDEO START    dense run of consecutive frames tiled into one strip

Needs ffmpeg + ffprobe on PATH. Pillow and numpy unlock sheets, palette, motion, and audio curves.
"""
import argparse
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import wave
from collections import Counter
from pathlib import Path

try:
    import numpy as np
except Exception:
    np = None
try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    Image = None


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", **kw)


def die(msg: str):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def mmss(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


# ----------------------------------------------------------------- probe
def frac(s: str) -> float:
    try:
        a, b = s.split("/")
        return float(a) / float(b) if float(b) else 0.0
    except Exception:
        return 0.0


def aspect_label(w: int, h: int) -> str:
    if not w or not h:
        return "unknown"
    r = w / h
    for name, val in [
        ("16:9", 16 / 9), ("9:16", 9 / 16), ("1:1", 1.0), ("4:5", 4 / 5), ("5:4", 5 / 4),
        ("4:3", 4 / 3), ("3:4", 3 / 4), ("21:9", 21 / 9), ("2.39:1", 2.39), ("3:2", 1.5),
    ]:
        if abs(r - val) / val < 0.02:
            return name
    return f"{r:.2f}:1"


def probe(video) -> dict:
    r = sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
            "-show_streams", "-show_chapters", str(video)])
    if r.returncode:
        die(f"ffprobe failed: {r.stderr.strip()[:300]}")
    j = json.loads(r.stdout)
    streams = j.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        die("no video stream found")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []):
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    rot = abs(rot or int(round(float(v.get("tags", {}).get("rotate") or 0)))) % 360
    if rot in (90, 270):
        w, h = h, w
    fmt = j.get("format", {})
    dur = float(fmt.get("duration") or v.get("duration") or 0.0)
    r_fps, a_fps = frac(v.get("r_frame_rate", "0/1")), frac(v.get("avg_frame_rate", "0/1"))
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    subs = [s for s in streams if s.get("codec_type") == "subtitle"]
    tags = {
        k: v_ for k, v_ in {**fmt.get("tags", {}), **v.get("tags", {})}.items()
        if k.lower() in ("title", "encoder", "handler_name", "comment", "creation_time",
                         "major_brand", "software", "description", "artist")
    }
    return {
        "duration_s": round(dur, 2),
        "width": w,
        "height": h,
        "aspect": aspect_label(w, h),
        "fps": round(a_fps or r_fps, 3),
        "variable_fps_suspected": bool(r_fps and a_fps and abs(r_fps - a_fps) > 0.5),
        "video_codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"),
        "color_transfer": v.get("color_transfer"),
        "color_primaries": v.get("color_primaries"),
        "video_bitrate_kbps": round(int(v.get("bit_rate", 0)) / 1000) if v.get("bit_rate") else None,
        "total_bitrate_kbps": round(int(fmt.get("bit_rate", 0)) / 1000) if fmt.get("bit_rate") else None,
        "audio_streams": [
            {"codec": a.get("codec_name"), "channels": a.get("channels"), "sample_rate": a.get("sample_rate")}
            for a in audio
        ],
        "subtitle_streams": len(subs),
        "chapters": [
            {"start": float(c["start_time"]), "title": c.get("tags", {}).get("title", "")}
            for c in j.get("chapters", [])
        ],
        "metadata_tags": tags,
    }


# ----------------------------------------------------------------- shots
def detect_cuts(video, thr: float, min_shot_s: float = 0.18, dur: float = 0.0) -> list:
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-an", "-vf",
            f"scale=320:-2,select='gt(scene,{thr})',showinfo", "-f", "null", "-"])
    raw = sorted(float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr))
    # Debounce micro-cuts / flash frames near start, end, or immediately after another cut
    kept = []
    for c in raw:
        if c < min_shot_s:
            continue
        if dur > 0 and (dur - c) < min_shot_s:
            continue
        if kept and (c - kept[-1]) < min_shot_s:
            continue
        kept.append(c)
    return kept


def shot_stats(cuts: list, dur: float) -> dict:
    if dur <= 0:
        return {
            "shot_count": 0, "avg_shot_s": 0.0, "median_shot_s": 0.0,
            "min_shot_s": 0.0, "max_shot_s": 0.0, "cuts_per_min": 0.0,
            "cuts_in_first_15s": 0, "length_histogram": {},
            "cuts_per_tenth_of_video": [0] * 10, "shots": [],
        }
    b = [0.0] + [c for c in cuts if 0 < c < dur] + [dur]
    shots = [(b[i], b[i + 1]) for i in range(len(b) - 1)]
    lens = [e - s for s, e in shots]
    hist = Counter()
    for l in lens:
        hist["<1s" if l < 1 else "1-2s" if l < 2 else "2-4s" if l < 4 else "4-8s" if l < 8 else "8s+"] += 1
    bins = 10
    curve = [0] * bins
    for c in b[1:-1]:
        curve[min(bins - 1, int(c / dur * bins))] += 1
    return {
        "shot_count": len(shots),
        "avg_shot_s": round(statistics.mean(lens), 2),
        "median_shot_s": round(statistics.median(lens), 2),
        "min_shot_s": round(min(lens), 2),
        "max_shot_s": round(max(lens), 2),
        "cuts_per_min": round((len(shots) - 1) / (dur / 60.0), 1),
        "cuts_in_first_15s": sum(1 for c in b[1:-1] if c < 15.0),
        "length_histogram": dict(hist),
        "cuts_per_tenth_of_video": curve,
        "shots": [(round(s, 2), round(e, 2)) for s, e in shots],
    }


# ----------------------------------------------------------------- frames & sheets
def grab(video, t: float, out, width: int = 768, crop=None) -> bool:
    # format=rgb24 before encoding preserves BT.709 HD colors accurately
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    vf = (f"crop={crop}," if crop else "") + f"scale=w='min(iw,{width})':h=-2,format=rgb24"
    sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", str(video),
        "-frames:v", "1", "-vf", vf, "-q:v", "3", str(out)])
    return Path(out).exists()


def choose_times(shots: list, dur: float, max_n: int, min_n: int) -> list:
    if dur <= 0:
        return []
    times = [s + 0.4 * (e - s) if e - s > 0.6 else (s + e) / 2 for s, e in shots]
    if len(times) > max_n:
        idx = sorted({round(i * (len(times) - 1) / (max_n - 1)) for i in range(max_n)})
        times = [times[i] for i in idx]
    if len(times) < min_n:
        times += [t for t in (dur * (i + 0.5) / min_n for i in range(min_n))
                  if all(abs(t - x) > 1.0 for x in times)]
    for t in (0.2, max(0.2, dur - 0.5)):
        if all(abs(t - x) > 1.0 for x in times):
            times.append(t)
    return sorted({round(min(max(t, 0.05), max(dur - 0.05, 0.05)), 2) for t in times})


def make_sheet(items: list, out, cols: int, cell_w: int, banner: bool = False) -> bool:
    if not Image or not items:
        return False
    try:
        font = ImageFont.load_default(size=18 if banner else 15)
    except TypeError:
        font = ImageFont.load_default()
    ims = []
    banner_h = 30 if banner else 0
    for p, label in items:
        im = Image.open(p).convert("RGB")
        th = max(1, int(im.height * cell_w / im.width))
        im = im.resize((cell_w, th))
        if banner:
            tile = Image.new("RGB", (cell_w, th + banner_h), (18, 22, 32))
            tile.paste(im, (0, banner_h))
            d = ImageDraw.Draw(tile)
            d.text((8, 5), label[:48], fill=(255, 230, 80), font=font)
            ims.append(tile)
        else:
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, min(cell_w, 9 * len(label) + 10), 22], fill=(0, 0, 0))
            d.text((5, 3), label, fill=(255, 255, 0), font=font)
            ims.append(im)
    ch = ims[0].height
    cols = max(1, min(cols, len(ims)))
    rows = math.ceil(len(ims) / cols)
    sheet = Image.new("RGB", (cols * cell_w, rows * ch), (24, 24, 28))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((cell_w, ch)), ((i % cols) * cell_w, (i // cols) * ch))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)
    return True


# ----------------------------------------------------------------- palette
def palette_stats(paths: list, warnings: list):
    if not (Image and np) or not paths:
        warnings.append("palette skipped (needs Pillow + numpy)")
        return None
    cnt = np.zeros(512)
    sums = np.zeros((512, 3))
    ecnt = np.zeros(512)
    esums = np.zeros((512, 3))
    lum, sat = [], []

    def acc(a, c, s):
        k = (a[:, 0] // 32) * 64 + (a[:, 1] // 32) * 8 + (a[:, 2] // 32)
        c += np.bincount(k, minlength=512)
        for i in range(3):
            s[:, i] += np.bincount(k, weights=a[:, i], minlength=512)

    for p in paths:
        im = Image.open(p).convert("RGB")
        im.thumbnail((160, 160))
        arr = np.asarray(im).astype(np.int64)
        a = arr.reshape(-1, 3)
        acc(a, cnt, sums)
        edge = np.concatenate([
            arr[:4].reshape(-1, 3), arr[-4:].reshape(-1, 3),
            arr[:, :4].reshape(-1, 3), arr[:, -4:].reshape(-1, 3),
        ])
        acc(edge, ecnt, esums)
        lum.append(float(((0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]) / 255).mean()))
        sat.append(float(np.asarray(im.convert("HSV"))[..., 1].mean() / 255))

    def top(c, s, n):
        tot = c.sum() or 1
        out = []
        for k in np.argsort(-c)[:n]:
            if c[k] == 0:
                break
            rgb = (s[k] / c[k]).round().astype(int)
            out.append({
                "hex": "#%02x%02x%02x" % tuple(int(v) for v in rgb),
                "share_pct": round(float(100 * c[k] / tot), 1),
            })
        return out

    ml = statistics.mean(lum)
    return {
        "dominant_colors": top(cnt, sums, 8),
        "edge_background_colors": top(ecnt, esums, 3),
        "mean_brightness": round(ml, 2),
        "brightness_range_across_frames": [round(min(lum), 2), round(max(lum), 2)],
        "mean_saturation": round(statistics.mean(sat), 2),
        "theme_hint": "dark" if ml < 0.35 else "light" if ml > 0.65 else "mid-tone",
        "note": "binned averages (~+-6/channel); confirm exact palette role hex with measure.py color --box",
    }


# ----------------------------------------------------------------- motion & letterbox
def motion_profile(video, dur: float, warnings: list):
    if not np:
        warnings.append("motion profile skipped (needs numpy)")
        return None
    fps = 4 if dur <= 600 else 2 if dur <= 1800 else 1
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf",
         f"fps={fps},scale=160:90,format=gray", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    n = len(r.stdout) // 14400
    if n < 3:
        return None
    f = np.frombuffer(r.stdout[: n * 14400], dtype=np.uint8).reshape(n, 14400).astype(np.int16)
    d = np.abs(np.diff(f, axis=0)).mean(axis=1) / 255.0
    cuts = int((d > 0.2).sum())
    calm = d[d <= 0.2]
    bins = np.array_split(d, 10)
    return {
        "sample_fps": fps,
        "mean_change": round(float(d.mean()), 4),
        "median_change": round(float(np.median(d)), 4),
        "p90_change": round(float(np.percentile(d, 90)), 4),
        "static_share_pct": round(float((d < 0.003).mean() * 100), 1),
        "hard_change_events": cuts,
        "mean_change_excluding_cuts": round(float(calm.mean()), 4) if len(calm) else None,
        "motion_curve_by_tenth": [round(float(b.mean()), 4) for b in bins if len(b)],
        "reading_guide": "median <0.004 ~ static/slideshow; 0.01-0.03 ~ typical animation/vlog; >0.05 ~ constant camera/effects motion",
    }


def letterbox(video, dur: float, w: int, h: int):
    if dur <= 0 or not w or not h:
        return None
    seen = []
    for frac_t in (0.25, 0.5, 0.75):
        r = sh(["ffmpeg", "-hide_banner", "-ss", f"{dur * frac_t:.2f}", "-i", str(video), "-vf",
                "cropdetect=24:2:0", "-frames:v", "25", "-f", "null", "-"])
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if m:
            seen.append(tuple(int(x) for x in m[-1]))
    if not seen:
        return None
    cw, ch, cx, cy = Counter(seen).most_common(1)[0][0]
    bars = abs(cw - w) / w > 0.03 or abs(ch - h) / h > 0.03
    return {
        "content_box": f"{cw}x{ch}+{cx}+{cy}",
        "content_box_pct": {
            "x": round(100 * cx / w, 1),
            "y": round(100 * cy / h, 1),
            "w": round(100 * cw / w, 1),
            "h": round(100 * ch / h, 1),
        },
        "bars_or_inset_detected": bars,
    }


# ----------------------------------------------------------------- audio & transcript
def run_ebur128(video) -> dict:
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr.split("Summary:")[-1] if "Summary:" in r.stderr else ""
    g = lambda pat: (float(re.search(pat, tail).group(1)) if re.search(pat, tail) else None)
    return {
        "integrated_lufs": g(r"I:\s+(-?[\d.]+) LUFS"),
        "loudness_range_lu": g(r"LRA:\s+(-?[\d.]+) LU"),
        "true_peak_dbfs": g(r"Peak:\s+(-?[\d.]+) dBFS"),
    }


def run_silence(video, dur: float) -> dict:
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af",
            "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"])
    durs = [float(x) for x in re.findall(r"silence_duration:\s*([\d.]+)", r.stderr)]
    return {
        "silence_gaps": len(durs),
        "gaps_over_1s": sum(1 for d in durs if d > 1.0),
        "median_gap_s": round(statistics.median(durs), 2) if durs else None,
        "silence_share_pct": round(100 * sum(durs) / dur, 1) if dur > 0 else None,
        "caveat": "music beds above -35 dB hide pauses; treat as a lower bound",
    }


def audio_features(wav, warnings: list) -> dict:
    if not np:
        warnings.append("audio curves skipped (needs numpy)")
        return {}
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if len(x) < sr * 3:
        return {}
    sec = len(x) // sr
    rms = np.sqrt((x[: sec * sr].reshape(sec, sr) ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    out = {
        "energy_curve_db_by_tenth": [round(float(b.mean()), 1) for b in np.array_split(db, 10) if len(b)],
        "dynamic_range_db_p95_minus_p10": round(float(np.percentile(db, 95) - np.percentile(db, 10)), 1),
    }
    seg = x[: sr * 240]
    hop, win = 512, 1024
    nfr = (len(seg) - win) // hop
    if nfr > 300:
        idx = np.arange(win)[None, :] + hop * np.arange(nfr)[:, None]
        mag = np.abs(np.fft.rfft(seg[idx] * np.hanning(win), axis=1))
        flux = np.maximum(np.diff(np.log1p(mag * 10), axis=0), 0).sum(axis=1)
        flux -= flux.mean()
        ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
        fr = sr / hop
        lo, hi = int(fr * 60 / 180), int(fr * 60 / 60)
        k = lo + int(np.argmax(ac[lo:hi]))
        if 0 < k < len(ac) - 1:
            a, b, c = ac[k - 1], ac[k], ac[k + 1]
            k = k + 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else k
        out["tempo_bpm_rough"] = round(float(60 * fr / k), 1)
        out["tempo_confidence"] = round(float(ac[int(round(k))] / (ac[0] + 1e-9)), 2)
        out["tempo_note"] = "trust only if confidence >= 0.25 and music is present; may be half/double time"
    return out


def parse_subs(path) -> list:
    txt = Path(path).read_text(encoding="utf-8", errors="ignore").replace("\r", "")
    ts = lambda s: sum(float(p) * m for p, m in zip(reversed(s.replace(",", ".").split(":")), (1, 60, 3600)))
    segs = []
    for block in re.split(r"\n\s*\n", txt):
        m = re.search(r"((?:\d+:)?\d+:\d+[,.]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[,.]\d+)", block)
        if not m:
            continue
        rest = block[m.end():]
        body = rest.split("\n", 1)[1] if "\n" in rest else ""
        lines = [re.sub(r"<[^>]+>", "", l).strip() for l in body.split("\n") if l.strip()]
        text = " ".join(lines)
        if text and (not segs or segs[-1]["text"] != text):
            segs.append({"start": ts(m.group(1)), "end": ts(m.group(2)), "text": text})
    return segs


def transcribe(wav, model_name: str, warnings: list):
    try:
        from faster_whisper import WhisperModel
        m = WhisperModel(model_name, compute_type="int8")
        it, info = m.transcribe(str(wav), word_timestamps=False, vad_filter=True)
        return [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in it], info.language
    except ImportError:
        pass
    except Exception as e:
        warnings.append(f"faster-whisper failed: {e}")
    try:
        import whisper
        res = whisper.load_model(model_name).transcribe(str(wav))
        return [{"start": s["start"], "end": s["end"], "text": s["text"].strip()} for s in res["segments"]], res.get("language")
    except ImportError:
        pass
    except Exception as e:
        warnings.append(f"whisper failed: {e}")
    warnings.append("no local speech-to-text installed; use native multimodal audio, --subs, or OCR captions")
    return None, None


FILLERS = r"\b(um+|uh+|er|like|you know|i mean|basically|actually|literally|kind of|sort of|right\?)\b"
STOP = set("the a an and or but of to in on at is are was were it this that i you we they he she for with as be have has".split())


def speech_stats(segs: list, dur: float):
    text = " ".join(s["text"] for s in segs)
    words = text.split()
    if not words or dur <= 0:
        return None
    speaking = sum(max(0.0, s["end"] - s["start"]) for s in segs) or dur
    win = 30
    wins = Counter()
    for s in segs:
        wins[int(((s["start"] + s["end"]) / 2) // win)] += len(s["text"].split())
    wpm_curve = [round(wins[i] * 60 / win) for i in range(int(dur // win) + 1)]
    sents = [x for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    sl = [len(x.split()) for x in sents]
    low = [w.lower().strip(".,!?;:\"'()") for w in words]
    grams = Counter(" ".join(low[i:i + 3]) for i in range(len(low) - 2))
    grams = [(g, n) for g, n in grams.most_common(40) if n >= 3 and not all(t in STOP for t in g.split())][:8]
    gaps = [b["start"] - a["end"] for a, b in zip(segs, segs[1:]) if b["start"] - a["end"] > 0]
    n = len(words)
    cnt = lambda pat: len(re.findall(pat, text, flags=re.I))
    return {
        "word_count": n,
        "wpm_over_runtime": round(n * 60 / dur),
        "wpm_while_speaking": round(n * 60 / speaking),
        "wpm_curve_per_30s": wpm_curve,
        "avg_sentence_words": round(statistics.mean(sl), 1) if sl else None,
        "sentence_length_p90": sorted(sl)[int(len(sl) * 0.9) - 1] if len(sl) > 5 else None,
        "second_person_per_100w": round(100 * cnt(r"\b(you|your|you're|you'll)\b") / n, 1),
        "first_person_per_100w": round(100 * cnt(r"\b(i|i'm|i've|my|we|we're|our|let's)\b") / n, 1),
        "questions": text.count("?"),
        "exclamations": text.count("!"),
        "fillers_per_100w": round(100 * cnt(FILLERS) / n, 1),
        "pauses_over_0_7s_between_segments": sum(1 for g in gaps if g > 0.7),
        "repeated_3grams": grams,
        "opening_text_first_15s": " ".join(s["text"] for s in segs if s["start"] < 15)[:400],
        "closing_text_last_20s": " ".join(s["text"] for s in segs if s["end"] > dur - 20)[:400],
        "caveat": "word-based; for CJK or unpunctuated auto-captions, sentence and WPM figures are approximate",
    }


# ----------------------------------------------------------------- commands
def cmd_extract(a):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        die("ffmpeg/ffprobe not found on PATH")
    warnings = []
    video, out = Path(a.video), Path(a.outdir)
    (out / "keyframes").mkdir(parents=True, exist_ok=True)
    ev = {"file": str(video)}
    ev["probe"] = info = probe(video)
    dur, w, h = info["duration_s"], info["width"], info["height"]
    print(f"[1/6] probed: {w}x{h} {info['fps']}fps {dur}s", file=sys.stderr)

    cuts = detect_cuts(video, a.scene_threshold, min_shot_s=a.min_shot, dur=dur)
    ev["shots"] = st = shot_stats(cuts, dur)
    ev["shots"]["scene_threshold"] = a.scene_threshold
    print(f"[2/6] {st['shot_count']} shots", file=sys.stderr)

    times = choose_times(st["shots"], dur, a.max_keyframes, a.min_keyframes)
    items = []
    for t in times:
        p = out / "keyframes" / f"t{int(t * 100):06d}.jpg"
        if grab(video, t, p):
            items.append((p, mmss(t)))
    portrait = h > w
    cols, per = (8, 16) if portrait else (5, 20)
    sheets = []
    for i in range(0, len(items), per):
        sp = out / f"sheet_{i // per + 1:02d}.jpg"
        if make_sheet(items[i:i + per], sp, cols, 240 if portrait else 384):
            sheets.append(str(sp))
    if not sheets:
        warnings.append("contact sheets skipped (needs Pillow); inspect keyframes/ individually")
    ev["keyframes"] = {"count": len(items), "times_s": times, "sheets": sheets, "dir": str(out / "keyframes")}
    print(f"[3/6] {len(items)} keyframes, {len(sheets)} sheets", file=sys.stderr)

    ev["palette"] = palette_stats([p for p, _ in items], warnings)
    ev["motion"] = motion_profile(video, dur, warnings)
    ev["frame_box"] = letterbox(video, dur, w, h)
    print("[4/6] palette + motion done", file=sys.stderr)

    segs, lang = None, None
    if info["audio_streams"]:
        ev["loudness"] = run_ebur128(video)
        ev["silence"] = run_silence(video, dur)
        wav = out / "audio.wav"
        sh(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
        if wav.exists():
            ev["audio_features"] = audio_features(wav, warnings)
        print("[5/6] audio analysed", file=sys.stderr)
        if a.subs:
            segs = parse_subs(a.subs)
        elif a.transcribe and wav.exists():
            segs, lang = transcribe(wav, a.whisper_model, warnings)
        elif info["subtitle_streams"]:
            srt = out / "embedded.srt"
            sh(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-map", "0:s:0", str(srt)])
            segs = parse_subs(srt) if srt.exists() else None
    else:
        ev["audio"] = "no audio stream"
        print("[5/6] no audio stream", file=sys.stderr)
    if segs:
        (out / "transcript.txt").write_text("\n".join(f"[{mmss(s['start'])}] {s['text']}" for s in segs), encoding="utf-8")
        ev["speech"] = speech_stats(segs, dur)
        if ev["speech"]:
            ev["speech"]["language"] = lang
        ev["transcript_file"] = str(out / "transcript.txt")
    ev["warnings"] = warnings
    (out / "evidence.json").write_text(json.dumps(ev, indent=2, default=str), encoding="utf-8")
    report = render_report(ev)
    (out / "evidence_summary.md").write_text(report, encoding="utf-8")
    print("[6/6] done -> " + str(out), file=sys.stderr)
    print(report)


def render_report(ev: dict) -> str:
    p, s = ev["probe"], ev["shots"]
    L = [
        "# Evidence summary", "",
        f"- {p['width']}x{p['height']} ({p['aspect']}), {p['fps']} fps, {p['duration_s']} s, codec {p['video_codec']}"
        + (", variable fps suspected" if p["variable_fps_suspected"] else ""),
        f"- metadata tags: {p['metadata_tags'] or 'none'}; chapters: {len(p['chapters'])}",
        f"- shots: {s['shot_count']} | avg {s['avg_shot_s']}s | median {s['median_shot_s']}s | "
        f"{s['cuts_per_min']} cuts/min | first 15s cuts: {s['cuts_in_first_15s']} | hist {s['length_histogram']}",
        f"- cuts per tenth: {s['cuts_per_tenth_of_video']} (scene threshold {s['scene_threshold']})",
    ]
    if ev.get("frame_box"):
        L.append(f"- content box: {ev['frame_box']['content_box']} (bars/inset: {ev['frame_box']['bars_or_inset_detected']})")
    if ev.get("palette"):
        pal = ev["palette"]
        L += [
            f"- palette: {', '.join(c['hex'] + ' ' + str(c['share_pct']) + '%' for c in pal['dominant_colors'])}",
            f"- edge/background: {pal['edge_background_colors']} | brightness {pal['mean_brightness']} ({pal['theme_hint']}) | saturation {pal['mean_saturation']}",
        ]
    if ev.get("motion"):
        m = ev["motion"]
        L += [
            f"- motion: median {m['median_change']}, p90 {m['p90_change']}, static share {m['static_share_pct']}%, hard-change events {m['hard_change_events']}",
            f"  ({m['reading_guide']})",
        ]
    if ev.get("loudness"):
        L.append(f"- loudness: {ev['loudness']}")
        L.append(f"- silence: {ev['silence']}")
    if ev.get("audio_features"):
        L.append(f"- audio features: {ev['audio_features']}")
    if ev.get("speech"):
        sp = ev["speech"]
        L += [
            "- speech: " + json.dumps({k: v for k, v in sp.items() if k not in ("opening_text_first_15s", "closing_text_last_20s")}),
            f"- opening: {sp['opening_text_first_15s']}",
            f"- closing: {sp['closing_text_last_20s']}",
        ]
    L += ["", f"Contact sheets: {ev['keyframes']['sheets']}", f"Keyframes dir: {ev['keyframes']['dir']}"]
    if ev.get("warnings"):
        L += ["", "Warnings: " + "; ".join(ev["warnings"])]
    return "\n".join(L)


def cmd_hook(a):
    info = probe(a.video)
    dur = min(info["duration_s"], a.dur)
    if dur <= 0:
        die("video duration is 0")
    tmp = Path(tempfile.mkdtemp(prefix="hook_"))
    try:
        times = []
        t = 0.0
        while t <= dur + 1e-6 and len(times) < 30:
            times.append(round(min(t, max(0.0, info["duration_s"] - 0.02)), 3))
            t += a.step
        items = []
        for i, ts in enumerate(times):
            p = tmp / f"h_{i:03d}.jpg"
            if grab(a.video, ts, p, width=480):
                items.append((p, f"{ts:.2f}s"))
        portrait = info["height"] > info["width"]
        cols = a.cols or (5 if portrait else 5)
        cell_w = 240 if portrait else 360
        if not make_sheet(items, a.out, cols, cell_w, banner=True):
            die("could not write hook strip (needs Pillow)")
        print(f"{a.out} ({len(items)} frames, 0.00s to {dur:.2f}s every {a.step:.2f}s)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_sheet(a):
    """Build annotated-scene-types.jpg from --scenes 'S1_Hook@0.8,S2_Chart@12.4' or --scenes-json."""
    info = probe(a.video)
    specs = []
    if a.scenes_json:
        raw = json.loads(Path(a.scenes_json).read_text(encoding="utf-8"))
        for r in raw:
            specs.append((str(r["id"]), float(r["time_s"]), r.get("label", "")))
    elif a.scenes:
        for tok in a.scenes.split(","):
            tok = tok.strip()
            if not tok or "@" not in tok:
                continue
            sid, ts = tok.rsplit("@", 1)
            specs.append((sid.strip(), float(ts.strip()), ""))
    if not specs:
        die("provide --scenes 'S1_Hook@0.8,S2_List@5.2' or --scenes-json file.json")
    tmp = Path(tempfile.mkdtemp(prefix="sheet_"))
    try:
        items = []
        for i, (sid, ts, lab) in enumerate(specs):
            t_clamped = min(max(0.0, ts), max(0.0, info["duration_s"] - 0.02))
            p = tmp / f"s_{i:03d}.jpg"
            if grab(a.video, t_clamped, p, width=720):
                title = f"{sid} ({mmss(t_clamped)})" + (f" - {lab}" if lab else "")
                items.append((p, title))
        portrait = info["height"] > info["width"]
        cols = a.cols or (4 if portrait else 3)
        cell_w = 320 if portrait else 520
        if not make_sheet(items, a.out, cols, cell_w, banner=True):
            die("could not build annotated contact sheet (needs Pillow)")
        print(f"{a.out} ({len(items)} scene types)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_frame(a):
    out = a.out or f"frame_{int(float(a.time) * 100):06d}.png"
    if not grab(a.video, float(a.time), out, width=a.width, crop=a.crop):
        die("could not extract frame")
    print(out)


def cmd_motion(a):
    info = probe(a.video)
    step = a.step or 1.0 / max(info["fps"], 1.0)
    out = Path(a.out or f"motion_{int(float(a.start) * 100):06d}.jpg")
    fdir = out.with_suffix("")
    fdir.mkdir(parents=True, exist_ok=True)
    vf = (f"crop={a.crop}," if a.crop else "") + f"fps={1.0 / step:.4f},scale=w='min(iw,480)':h=-2,format=rgb24"
    sh(["ffmpeg", "-v", "error", "-y", "-ss", str(a.start), "-i", str(a.video), "-vf", vf,
        "-frames:v", str(a.frames), str(fdir / "f_%03d.png")])
    files = sorted(fdir.glob("f_*.png"))
    items = [(f, f"+{i * step:.3f}s") for i, f in enumerate(files)]
    if not make_sheet(items, out, a.cols, 320):
        die("needs Pillow to tile; individual frames are in " + str(fdir))
    print(f"{out} ({len(items)} frames, {step:.3f}s apart; singles in {fdir})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    e = sp.add_parser("extract")
    e.add_argument("video")
    e.add_argument("outdir")
    e.add_argument("--scene-threshold", type=float, default=0.3)
    e.add_argument("--min-shot", type=float, default=0.18, help="debounce micro-cuts shorter than N seconds")
    e.add_argument("--max-keyframes", type=int, default=60)
    e.add_argument("--min-keyframes", type=int, default=20)
    e.add_argument("--transcribe", action="store_true")
    e.add_argument("--whisper-model", default="base")
    e.add_argument("--subs", help="existing .srt/.vtt to use instead of transcribing")
    e.set_defaults(fn=cmd_extract)

    hk = sp.add_parser("hook")
    hk.add_argument("video")
    hk.add_argument("out", help="output JPG path (e.g. blueprint/hook-0-to-3s.jpg)")
    hk.add_argument("--dur", type=float, default=3.0)
    hk.add_argument("--step", type=float, default=0.2)
    hk.add_argument("--cols", type=int)
    hk.set_defaults(fn=cmd_hook)

    sh_cmd = sp.add_parser("sheet")
    sh_cmd.add_argument("video")
    sh_cmd.add_argument("out", help="output JPG path (e.g. blueprint/annotated-scene-types.jpg)")
    sh_cmd.add_argument("--scenes", help="comma-separated ID@seconds list, e.g. 'S1_Hook@0.8,S2_Chart@12.0'")
    sh_cmd.add_argument("--scenes-json", help="JSON list of {id, time_s, label?}")
    sh_cmd.add_argument("--cols", type=int)
    sh_cmd.set_defaults(fn=cmd_sheet)

    f = sp.add_parser("frame")
    f.add_argument("video")
    f.add_argument("time")
    f.add_argument("--crop", help="W:H:X:Y in source pixels")
    f.add_argument("--width", type=int, default=1280)
    f.add_argument("-o", "--out")
    f.set_defaults(fn=cmd_frame)

    m = sp.add_parser("motion")
    m.add_argument("video")
    m.add_argument("start")
    m.add_argument("--frames", type=int, default=12)
    m.add_argument("--step", type=float, help="seconds between frames (default: 1 source frame)")
    m.add_argument("--cols", type=int, default=4)
    m.add_argument("--crop")
    m.add_argument("-o", "--out")
    m.set_defaults(fn=cmd_motion)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()