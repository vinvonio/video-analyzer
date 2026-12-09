#!/usr/bin/env python3
"""
make_sfx.py (Skill 2: video-recreator) - synthesise a small library of UI / explainer sound
effects offline with numpy only.

Clean deterministic placeholders; swap in studio files via S.sfx('assets/file.wav', at).

  python scripts/make_sfx.py OUTDIR            # writes pop click tick whoosh riser impact ding blip .wav
  python scripts/make_sfx.py OUTDIR whoosh pop # only these
"""
import sys
import wave
from pathlib import Path
import numpy as np

SR = 48000
NAMES = ["pop", "click", "tick", "whoosh", "riser", "impact", "ding", "blip"]


def _t(d):
    return np.arange(int(SR * d)) / SR


def _env(n, a=0.003, r=0.05):
    e = np.ones(n)
    na, nr = max(1, int(SR * a)), max(1, int(SR * r))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] = np.minimum(e[-nr:], np.linspace(1, 0, nr))
    return e


def _lowpass(x, cutoff):
    c = np.broadcast_to(np.asarray(cutoff, dtype=float), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):
        s += a[i] * (x[i] - s)
        y[i] = s
    return y


def _norm(x, peak=0.8):
    m = np.max(np.abs(x)) or 1.0
    return x / m * peak


def pop():
    t = _t(0.16)
    f = 520 * np.exp(-t * 14) + 180
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22) * _env(len(t), 0.001, 0.02), 0.7)


def click():
    t = _t(0.05)
    rng = np.random.default_rng(1)
    n = rng.standard_normal(len(t))
    return _norm((n * np.exp(-t * 400) * 0.6 + np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 180)) * _env(len(t), 0.0005, 0.01), 0.6)


def tick():
    t = _t(0.03)
    return _norm(np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 330) * _env(len(t), 0.0003, 0.005), 0.45)


def whoosh():
    t = _t(0.45)
    rng = np.random.default_rng(2)
    n = rng.standard_normal(len(t))
    cutoff = 250 + 5500 * np.sin(np.pi * np.clip(t / 0.45, 0, 1)) ** 1.5
    y = _lowpass(_lowpass(n, cutoff), cutoff)
    return _norm(y * np.sin(np.pi * np.clip(t / 0.45, 0, 1)) ** 1.6, 0.7)


def riser():
    d = 1.2
    t = _t(d)
    rng = np.random.default_rng(3)
    n = rng.standard_normal(len(t))
    p = t / d
    y = _lowpass(n, 300 + 7000 * p ** 2) * p ** 1.5 * 0.8 + np.sin(2 * np.pi * np.cumsum(200 + 1800 * p ** 2) / SR) * p ** 2 * 0.25
    return _norm(y * _env(len(t), 0.05, 0.03), 0.7)


def impact():
    t = _t(0.8)
    rng = np.random.default_rng(4)
    n = rng.standard_normal(len(t))
    y = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 6) + 38) / SR) * np.exp(-t * 5) + _lowpass(n, 1200) * np.exp(-t * 28) * 0.5
    return _norm(y * _env(len(t), 0.001, 0.1), 0.85)


def ding():
    t = _t(0.9)
    y = (np.sin(2 * np.pi * 1318 * t) + 0.5 * np.sin(2 * np.pi * 1976 * t) + 0.25 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 5.5)
    return _norm(y * _env(len(t), 0.002, 0.08), 0.55)


def blip():
    t = _t(0.09)
    return _norm(np.sin(2 * np.pi * 880 * t) * _env(len(t), 0.004, 0.03) * np.exp(-t * 18), 0.5)


GEN = {n: globals()[n] for n in NAMES}


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())


def generate(name, outdir):
    """Return path of <outdir>/<name>.wav, synthesising it if needed. Unknown names return None."""
    if name not in GEN:
        return None
    p = Path(outdir) / f"{name}.wav"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        write_wav(p, GEN[name]())
    return p


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for n in (sys.argv[2:] or NAMES):
        print(generate(n, out) or f"unknown sound: {n} (have: {', '.join(NAMES)})")