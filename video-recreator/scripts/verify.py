#!/usr/bin/env python3
"""
verify.py (Skill 2: video-recreator) - lean, self-contained verifier that measures a rendered
video ONLY for the non-null metrics in style-blueprint.json -> verification_targets.

  python scripts/verify.py blueprint/style-blueprint.json out/recreation.mp4 [--lint lint.json] [--subs sub.srt] [--json verify.json]

Does NOT require the original source MP4 and does NOT duplicate OCR, camera tracking, or contact-sheet logic.
Any field set to null in verification_targets is cleanly skipped.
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
from collections import Counter
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None


def die(msg: str):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace")


def _num(val, default: float) -> float:
    return float(default if val is None else val)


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


def probe_video(video: Path) -> dict:
    r = sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video)])
    if r.returncode:
        die(f"ffprobe failed: {r.stderr.strip()[:300]}")
    j = json.loads(r.stdout)
    streams = j.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        die("no video stream found in " + str(video))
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
    fps = frac(v.get("avg_frame_rate", "0/1")) or frac(v.get("r_frame_rate", "0/1"))
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    has_subs = any(s.get("codec_type") == "subtitle" for s in streams)
    return {
        "width": w, "height": h, "aspect": aspect_label(w, h),
        "fps": round(fps, 3), "duration_s": round(dur, 2),
        "has_audio": has_audio, "has_subs": has_subs,
    }


def measure_shots(video: Path, dur: float, thr: float = 0.3) -> dict:
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-an", "-vf",
            f"scale=320:-2,select='gt(scene,{thr})',showinfo", "-f", "null", "-"])
    raw = sorted(float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr))
    cuts = []
    for c in raw:
        if c < 0.18 or (dur - c) < 0.18:
            continue
        if cuts and (c - cuts[-1]) < 0.18:
            continue
        cuts.append(c)
    b = [0.0] + [c for c in cuts if 0 < c < dur] + [dur]
    lens = [b[i + 1] - b[i] for i in range(len(b) - 1)]
    return {
        "shot_count": len(lens),
        "avg_shot_s": round(statistics.mean(lens), 2) if lens else 0.0,
        "cuts_per_min": round((len(lens) - 1) / (dur / 60.0), 1) if dur > 0 else 0.0,
    }


def measure_color_stats(video: Path, dur: float, w: int, h: int, samples: int = 18) -> dict:
    """Decode ~18 evenly spaced RGB frames directly in memory (zero temp files, BT.709-safe rgb24)."""
    if np is None:
        die("numpy is required for palette/brightness verification (pip install numpy)")
    sw = 160
    sh_ = max(2, 2 * int(round(h * sw / max(w, 1) / 2)))
    sample_fps = max(samples / max(dur, 0.5), 0.1)
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf",
         f"fps={sample_fps:.4f},scale={sw}:{sh_}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    frame_bytes = sw * sh_ * 3
    n = len(r.stdout) // frame_bytes
    if n == 0:
        return {}
    frames = np.frombuffer(r.stdout[: n * frame_bytes], dtype=np.uint8).reshape(n, sh_, sw, 3)

    cnt = np.zeros(512)
    sums = np.zeros((512, 3))
    ecnt = np.zeros(512)
    esums = np.zeros((512, 3))
    lums, sats = [], []

    def acc(a, c, s):
        k = (a[:, 0] // 32) * 64 + (a[:, 1] // 32) * 8 + (a[:, 2] // 32)
        c += np.bincount(k, minlength=512)
        for ch in range(3):
            s[:, ch] += np.bincount(k, weights=a[:, ch], minlength=512)

    for arr in frames:
        a = arr.reshape(-1, 3).astype(np.int64)
        acc(a, cnt, sums)
        edge = np.concatenate([
            arr[:4].reshape(-1, 3), arr[-4:].reshape(-1, 3),
            arr[:, :4].reshape(-1, 3), arr[:, -4:].reshape(-1, 3),
        ]).astype(np.int64)
        acc(edge, ecnt, esums)
        lums.append(float(((0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]) / 255.0).mean()))
        af = arr.reshape(-1, 3).astype(np.float32) / 255.0
        mx = af.max(axis=1)
        mn = af.min(axis=1)
        sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
        sats.append(float(sat.mean()))

    def top(c, s, k_n):
        tot = c.sum() or 1
        out = []
        for k in np.argsort(-c)[:k_n]:
            if c[k] == 0:
                break
            rgb = (s[k] / c[k]).round().astype(int)
            out.append({
                "hex": "#%02x%02x%02x" % tuple(int(v) for v in rgb),
                "share_pct": round(float(100 * c[k] / tot), 1),
            })
        return out

    edge_top = top(ecnt, esums, 1)
    return {
        "dominant_colors": top(cnt, sums, 6),
        "edge_background_hex": edge_top[0]["hex"] if edge_top else None,
        "mean_brightness": round(statistics.mean(lums), 2),
        "mean_saturation": round(statistics.mean(sats), 2),
    }


def measure_motion(video: Path, dur: float) -> dict:
    if np is None:
        die("numpy is required for motion verification (pip install numpy)")
    fps = 4 if dur <= 600 else 2
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf",
         f"fps={fps},scale=160:90,format=gray", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    n = len(r.stdout) // 14400
    if n < 3:
        return {}
    f = np.frombuffer(r.stdout[: n * 14400], dtype=np.uint8).reshape(n, 14400).astype(np.int16)
    d = np.abs(np.diff(f, axis=0)).mean(axis=1) / 255.0
    return {
        "median_change": round(float(np.median(d)), 4),
        "static_share_pct": round(float((d < 0.003).mean() * 100.0), 1),
    }


def measure_loudness(video: Path) -> dict:
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr.split("Summary:")[-1] if "Summary:" in r.stderr else ""
    def g(pat):
        m = re.search(pat, tail)
        return float(m.group(1)) if m else None
    lufs = g(r"I:\s+(-?[\d.]+) LUFS")
    if lufs is None and re.search(r"I:\s+-inf\s+LUFS", tail, re.I):
        lufs = -70.0
    return {
        "integrated_lufs": lufs,
        "loudness_range_lu": g(r"LRA:\s+(-?[\d.]+) LU"),
    }


def measure_wpm_from_subs(sub_path: Path) -> float:
    txt = sub_path.read_text(encoding="utf-8", errors="ignore").replace("\r", "")
    ts = lambda s: sum(float(p) * m for p, m in zip(reversed(s.replace(",", ".").split(":")), (1, 60, 3600)))
    words, speaking = 0, 0.0
    for block in re.split(r"\n\s*\n", txt):
        m = re.search(r"((?:\d+:)?\d+:\d+[,.]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[,.]\d+)", block)
        if not m:
            continue
        rest = block[m.end():]
        cue_body = rest.split("\n", 1)[1] if "\n" in rest else ""
        body = " ".join(re.sub(r"<[^>]+>", "", l).strip() for l in cue_body.split("\n") if l.strip())
        if body:
            words += len(body.split())
            speaking += max(0.0, ts(m.group(2)) - ts(m.group(1)))
    return round(words * 60.0 / speaking) if words and speaking > 0 else None


def _parse_hex(h: str):
    if not isinstance(h, str):
        return None
    s = h.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return None
    return [int(s[i:i + 2], 16) for i in (0, 2, 4)]


def rgb2lab(hexs: list):
    rgb = [_parse_hex(h) for h in hexs]
    if any(v is None for v in rgb):
        raise ValueError(f"invalid hex color in {hexs}")
    c = np.array(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = (c @ M.T) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack([116.0 * f[:, 1] - 16.0, 500.0 * (f[:, 0] - f[:, 1]), 200.0 * (f[:, 1] - f[:, 2])], axis=1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("blueprint", help="Path to style-blueprint.json")
    ap.add_argument("video", help="Path to rendered recreation video")
    ap.add_argument("--lint", help="Path to lint.json from render.py --lint")
    ap.add_argument("--subs", help="Optional .srt/.vtt subtitle file to verify speech WPM")
    ap.add_argument("--scene-threshold", type=float, default=0.3)
    ap.add_argument("--tolerance", type=float, default=1.0, help="Multiply thresholds (e.g. 1.5 = more forgiving)")
    ap.add_argument("--strict", action="store_true", help="Exit with status 2 if any check is FAIL")
    ap.add_argument("--json", help="Optional path to save JSON report")
    a = ap.parse_args()

    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        die("ffmpeg/ffprobe not found on PATH")

    bp = json.loads(Path(a.blueprint).read_text(encoding="utf-8"))
    T = bp.get("verification_targets")
    if not isinstance(T, dict):
        die("blueprint JSON missing 'verification_targets' object")

    vid = Path(a.video)
    if not vid.exists():
        die(f"rendered video not found: {vid}")

    tol = a.tolerance
    info = probe_video(vid)
    rows = []

    def add(name, status, ref, got, fix=""):
        rows.append({"name": name, "status": status, "target": ref, "measured": got, "fix": fix})

    def grade(name, ref, got, warn, fail, fix, mode="abs", unit=""):
        if ref is None or got is None:
            return
        if mode == "ratio":
            denom = abs(ref) if abs(ref) > 1e-9 else 1e-3
            dev = 0.0 if abs(got - ref) <= 1e-9 else abs(got - ref) / denom
        else:
            dev = abs(got - ref)
        st = "PASS" if dev <= warn * tol else "WARN" if dev <= fail * tol else "FAIL"
        add(name, st, f"{ref}{unit}", f"{got}{unit}", fix if st != "PASS" else "")

    # 1. Technical canvas
    if T.get("aspect") is not None:
        st = "PASS" if T["aspect"] == info["aspect"] else "FAIL"
        add("aspect ratio", st, T["aspect"], info["aspect"], "" if st == "PASS" else "match STYLE.canvas width/height aspect")
    if T.get("fps") is not None:
        fps_tol = _num(T.get("fps_tolerance"), 1.0) * tol
        st = "PASS" if abs(T["fps"] - info["fps"]) <= fps_tol else "WARN"
        add("frame rate", st, T["fps"], info["fps"], "" if st == "PASS" else "match STYLE.canvas.fps / render.py --fps")

    # 2. Shot pacing (only probe if active)
    if T.get("avg_shot_s") is not None or T.get("cuts_per_min") is not None:
        shots = measure_shots(vid, info["duration_s"], thr=a.scene_threshold)
        pw = _num(T.get("pacing_ratio_warn"), 0.25)
        pf = _num(T.get("pacing_ratio_fail"), 0.50)
        if T.get("avg_shot_s") is not None:
            grade("average shot length", T["avg_shot_s"], shots["avg_shot_s"], pw, pf,
                  "adjust scene durations to match target pacing", mode="ratio", unit="s")
        if T.get("cuts_per_min") is not None:
            grade("cuts per minute", T["cuts_per_min"], shots["cuts_per_min"], pw, pf,
                  "adjust beat/cut frequency", mode="ratio")

    # 3. Color & tone (only probe if any color target is non-null)
    need_color = any(T.get(k) is not None for k in ("dominant_colors", "background_hex", "mean_brightness", "mean_saturation"))
    if need_color:
        col = measure_color_stats(vid, info["duration_s"], info["width"], info["height"])
        if T.get("mean_brightness") is not None:
            grade("brightness", T["mean_brightness"], col.get("mean_brightness"),
                  _num(T.get("brightness_abs_warn"), 0.07), _num(T.get("brightness_abs_fail"), 0.15),
                  "adjust palette.bg or large surface luminance", mode="abs")
        if T.get("mean_saturation") is not None:
            grade("saturation", T["mean_saturation"], col.get("mean_saturation"),
                  _num(T.get("saturation_abs_warn"), 0.08), _num(T.get("saturation_abs_fail"), 0.16),
                  "tune accent/surface saturation toward blueprint roles", mode="abs")
        ref_dom = T.get("dominant_colors")
        got_dom = col.get("dominant_colors")
        if ref_dom and got_dom and np is not None:
            ra = [c for c in ref_dom[:5] if isinstance(c, dict) and _parse_hex(c.get("hex"))]
            rb = [c for c in got_dom[:5] if isinstance(c, dict) and _parse_hex(c.get("hex"))]
            if ra and rb:
                la, lb = rgb2lab([c["hex"] for c in ra]), rgb2lab([c["hex"] for c in rb])
                wa = np.array([float(c.get("share_pct") or 0.0) for c in ra], float)
                wb = np.array([float(c.get("share_pct") or 0.0) for c in rb], float)
                wa = (wa / wa.sum()) if wa.sum() > 0 else np.full(len(ra), 1.0 / len(ra))
                wb = (wb / wb.sum()) if wb.sum() > 0 else np.full(len(rb), 1.0 / len(rb))
                D = np.linalg.norm(la[:, None, :] - lb[None, :, :], axis=2)
                de = float(0.5 * (np.sum(wa * D.min(axis=1)) + np.sum(wb * D.min(axis=0))))
                dw, df = _num(T.get("palette_de_warn"), 10.0), _num(T.get("palette_de_fail"), 20.0)
                st = "PASS" if de <= dw * tol else "WARN" if de <= df * tol else "FAIL"
                add("palette distance (weighted dE)", st, f"<= {dw}", f"{de:.1f}", "" if st == "PASS" else "align STYLE.theme.palette hexes with blueprint")
        if T.get("background_hex") is not None and _parse_hex(T["background_hex"]) and col.get("edge_background_hex") and np is not None:
            de_bg = float(np.linalg.norm(rgb2lab([T["background_hex"]]) - rgb2lab([col["edge_background_hex"]])))
            bw, bf = _num(T.get("background_de_warn"), 6.0), _num(T.get("background_de_fail"), 12.0)
            st = "PASS" if de_bg <= bw * tol else "WARN" if de_bg <= bf * tol else "FAIL"
            add("background hex dE", st, T["background_hex"], f"{col['edge_background_hex']} (dE {de_bg:.1f})",
                "" if st == "PASS" else "set STYLE.theme.palette.bg to target background_hex")

    # 4. Motion (only probe if active)
    if T.get("motion_median_change") is not None or T.get("motion_static_share_pct") is not None:
        mot = measure_motion(vid, info["duration_s"])
        if T.get("motion_median_change") is not None:
            grade("motion amount (median)", T["motion_median_change"], mot.get("median_change"),
                  0.6, 1.5, "tune ambient drift / animation density", mode="ratio")
        if T.get("motion_static_share_pct") is not None:
            grade("static frame share", T["motion_static_share_pct"], mot.get("static_share_pct"),
                  20.0, 35.0, "adjust hold durations vs active motion", mode="abs", unit="%")

    # 5. Audio loudness (only probe if active)
    if T.get("integrated_lufs") is not None or T.get("loudness_range_lu") is not None:
        if not info["has_audio"]:
            add("audio stream", "FAIL", f"{T.get('integrated_lufs')} LUFS", "none (silent)",
                "add voice/music/SFX cues or remove --no-audio; if intentionally silent, set target null")
        else:
            loud = measure_loudness(vid)
            if T.get("integrated_lufs") is not None:
                if loud.get("integrated_lufs") is None:
                    add("integrated loudness", "FAIL", f"{T['integrated_lufs']} LUFS", "unmeasurable",
                        "check audio stream integrity")
                else:
                    grade("integrated loudness", T["integrated_lufs"], loud["integrated_lufs"],
                          _num(T.get("lufs_abs_warn"), 2.5), _num(T.get("lufs_abs_fail"), 5.0),
                          f"render with --lufs {T['integrated_lufs']}", mode="abs", unit=" LUFS")
            if T.get("loudness_range_lu") is not None:
                grade("loudness range", T["loudness_range_lu"], loud.get("loudness_range_lu"),
                      5.0, 10.0, "adjust music gain / ducking depth", mode="abs", unit=" LU")

    # 6. Speech WPM (active only if target non-null)
    if T.get("wpm_while_speaking") is not None:
        if a.subs:
            sub_p = Path(a.subs)
            if sub_p.exists():
                wpm = measure_wpm_from_subs(sub_p)
                if wpm is not None:
                    grade("speech pace (WPM)", T["wpm_while_speaking"], wpm, 0.15, 0.30,
                          "re-time narration script / voice pacing", mode="ratio")
                else:
                    add("speech pace (WPM)", "SKIP", str(T["wpm_while_speaking"]), "empty subs",
                        f"no subtitle cues found in {sub_p}")
            else:
                add("speech pace (WPM)", "WARN", str(T["wpm_while_speaking"]), "missing --subs file",
                    f"subtitle file not found: {sub_p}")
        elif info["has_subs"]:
            tmp_dir = Path(tempfile.mkdtemp(prefix="verify_subs_"))
            try:
                srt = tmp_dir / "embedded.srt"
                sh(["ffmpeg", "-v", "error", "-y", "-i", str(vid), "-map", "0:s:0", str(srt)])
                wpm = measure_wpm_from_subs(srt) if srt.exists() else None
                if wpm is not None:
                    grade("speech pace (WPM)", T["wpm_while_speaking"], wpm, 0.15, 0.30,
                          "re-time narration script / voice pacing", mode="ratio")
                else:
                    add("speech pace (WPM)", "SKIP", str(T["wpm_while_speaking"]), "empty embedded subs",
                        "pass --subs <file.srt> to verify narration WPM")
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)
        else:
            add("speech pace (WPM)", "SKIP", str(T["wpm_while_speaking"]), "no --subs",
                "pass --subs <file.srt> to verify narration WPM")

    # 7. Layout lint
    if a.lint:
        L = json.loads(Path(a.lint).read_text(encoding="utf-8"))
        n_iss = len(L.get("issues", []))
        st = "PASS" if n_iss == 0 else "FAIL"
        add("layout lint", st, "0 issues", f"{n_iss} issues", "" if st == "PASS" else "fix every item in lint.json")
    elif T.get("require_zero_lint_issues"):
        add("layout lint", "WARN", "0 issues", "not provided", "run render.py --lint and pass --lint lint.json")

    print(f"{'check':32}{'result':>7}  {'target':>16}  {'measured':>22}  action")
    for r in rows:
        print(f"{r['name']:32}{r['status']:>7}  {str(r['target']):>16}  {str(r['measured']):>22}  {r['fix']}")
    c = Counter(r["status"] for r in rows)
    print(f"\nSummary: {c['PASS']} PASS, {c['WARN']} WARN, {c['FAIL']} FAIL, {c['SKIP']} SKIP ({len(rows)} checks; null targets skipped).")
    print("Remember: pair numeric checks with a visual spot-check against blueprint/annotated-scene-types.jpg and hook-0-to-3s.jpg.")

    if a.json:
        out_p = Path(a.json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({
            "blueprint": str(a.blueprint),
            "video": str(vid),
            "probe": info,
            "checks": rows,
            "summary": dict(c),
        }, indent=2), encoding="utf-8")

    return 2 if (a.strict and c["FAIL"] > 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())