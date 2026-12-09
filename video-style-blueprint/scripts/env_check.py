#!/usr/bin/env python3
"""
env_check.py (Skill 1: video-style-blueprint) - lean capability check for video analysis.

  python scripts/env_check.py                     # print human summary
  python scripts/env_check.py --out ev/env.json   # also write JSON
  python scripts/env_check.py --json              # print JSON to stdout

Checks only analysis tools: ffmpeg/ffprobe, numpy, Pillow, OpenCV, tesseract OCR,
local speech-to-text (faster-whisper / whisper), and internet connectivity (for live tool verification).
Does NOT require or launch headless Chromium.
"""
import argparse
import importlib
import json
import shutil
import socket
import subprocess
from pathlib import Path


def has_mod(name: str) -> bool:
    try:
        importlib.import_module(name)
        return True
    except Exception:
        return False


def has_network() -> bool:
    for host in ("pypi.org", "1.1.1.1"):
        try:
            socket.create_connection((host, 443), timeout=2).close()
            return True
        except Exception:
            continue
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="Optional path to write JSON report")
    ap.add_argument("--json", action="store_true", help="Print JSON to stdout instead of summary text")
    args = ap.parse_args()

    out = {
        "ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")),
        "numpy": has_mod("numpy"),
        "pillow": has_mod("PIL"),
        "opencv": has_mod("cv2"),
        "tesseract": bool(shutil.which("tesseract")),
        "speech_to_text": [m for m in ("faster_whisper", "whisper") if has_mod(m)],
        "network": has_network(),
    }
    out["measure_basic"] = bool(out["ffmpeg"] and out["numpy"] and out["pillow"])
    out["measure_ocr"] = bool(out["ffmpeg"] and out["numpy"] and out["pillow"] and out["tesseract"])
    out["measure_motion_cv"] = bool(out["ffmpeg"] and out["numpy"] and out["opencv"])

    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(out, indent=2))
        return 0

    yn = lambda b: "yes" if b else "NO"
    print("Video Style Blueprint — Analysis Environment")
    print(f"  ffmpeg + ffprobe ................ {yn(out['ffmpeg'])}")
    print(f"  basic metrics & contact sheets .. {yn(out['measure_basic'])}")
    print(f"  on-screen text OCR (tesseract) .. {yn(out['measure_ocr'])}")
    print(f"  camera + easing CV (opencv) ..... {yn(out['measure_motion_cv'])}")
    print(f"  local speech-to-text ............ {', '.join(out['speech_to_text']) or 'none'} (fallback: --subs, OCR, or native audio)")
    print(f"  network (live tool verification)  {yn(out['network'])}")
    if not out["ffmpeg"]:
        print("\nWARNING: ffmpeg/ffprobe missing — install ffmpeg before running video_evidence.py or measure.py.")
    if args.out:
        print(f"\n(saved: {args.out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())