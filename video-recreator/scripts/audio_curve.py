#!/usr/bin/env python3
"""
audio_curve.py (Skill 2: video-recreator) - precompute a drift-free, deterministic audio energy
curve so code animation can be audio-reactive across arbitrarily long videos.

  python scripts/audio_curve.py AUDIO_OR_VIDEO OUT.js [--fps 30]

Writes OUT.js defining window.AUDIO_CURVE = {fps, duration, rms:[], low:[], mid:[], high:[], beats:[seconds]}
(curves normalized 0..1, one value per video frame). Load with <script src="OUT.js"></script>.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--fps", type=float, default=30.0)
    a = ap.parse_args()

    SR = 16000
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", a.src, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
    ).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    if x.size == 0:
        sys.exit("ERROR: no audio decoded from " + a.src)

    # Floating-point frame step prevents cumulative A/V drift (e.g. 16000 / 30 = 533.333 samples/frame)
    hop_f = SR / a.fps
    win_len = max(64, int(round(2.0 * hop_f)))
    n = int(len(x) / hop_f)
    if n < 1:
        sys.exit("ERROR: audio shorter than 1 video frame")

    win = np.hanning(win_len)
    freqs = np.fft.rfftfreq(win_len, 1.0 / SR)
    low_m = freqs < 250
    mid_m = (freqs >= 250) & (freqs < 2000)
    high_m = freqs >= 2000

    rms, low, mid, high = [], [], [], []
    for i in range(n):
        start = int(round(i * hop_f))
        seg = x[start: start + win_len]
        if len(seg) < win_len:
            seg = np.pad(seg, (0, win_len - len(seg)))
        rms.append(float(np.sqrt(np.mean(seg ** 2))))
        S = np.abs(np.fft.rfft(seg * win))
        low.append(float(S[low_m].mean()) if low_m.any() else 0.0)
        mid.append(float(S[mid_m].mean()) if mid_m.any() else 0.0)
        high.append(float(S[high_m].mean()) if high_m.any() else 0.0)

    def norm(v):
        arr = np.asarray(v, dtype=float)
        hi = float(np.percentile(arr, 98)) if arr.size else 0.0
        if hi <= 1e-12:
            return np.zeros_like(arr)
        return np.clip(arr / hi, 0.0, 1.0)

    rms, low, mid, high = (norm(v) for v in (rms, low, mid, high))
    flux = np.maximum(np.diff(low, prepend=low[0]), 0.0)
    thr = float(flux.mean() + 1.5 * flux.std())
    beats, last = [], -1
    for i, f in enumerate(flux):
        if f > thr and (i - last) > a.fps * 0.25:
            beats.append(round(i / a.fps, 3))
            last = i

    data = {
        "fps": a.fps,
        "duration": round(n / a.fps, 3),
        "rms": [round(float(v), 3) for v in rms],
        "low": [round(float(v), 3) for v in low],
        "mid": [round(float(v), 3) for v in mid],
        "high": [round(float(v), 3) for v in high],
        "beats": beats,
    }
    out_p = Path(a.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text("window.AUDIO_CURVE = " + json.dumps(data) + ";\n", encoding="utf-8")
    print(f"{out_p}: {n} frames at {a.fps:g} fps, {len(beats)} beats detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())