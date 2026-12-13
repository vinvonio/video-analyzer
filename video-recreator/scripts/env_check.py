#!/usr/bin/env python3
"""
env_check.py (Skill 2: video-recreator) - capability check for rendering, compositing,
code-animation frameworks, fonts, audio, and verification.

  python scripts/env_check.py                           # human summary
  python scripts/env_check.py --out recreation/env.json # also save JSON
  python scripts/env_check.py --json                    # JSON to stdout
"""
import argparse
import importlib
import json
import os
import platform
import re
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


def run(cmd, timeout: int = 30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except Exception as e:
        return 1, "", str(e)


def chromium_ok():
    if not has_mod("playwright"):
        return False, "python playwright not installed (pip install playwright)"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            v = b.version
            b.close()
        return True, v
    except Exception as e:
        return False, str(e).splitlines()[0][:160] + " (fix: playwright install chromium)"


def has_network() -> bool:
    for host in ("pypi.org", "1.1.1.1"):
        try:
            socket.create_connection((host, 443), timeout=2).close()
            return True
        except Exception:
            continue
    return False


def detect_fonts() -> list:
    fonts = set()
    if shutil.which("fc-list"):
        rc, o, _ = run(["fc-list", ":", "family"])
        if rc == 0:
            for ln in o.splitlines():
                for f in ln.split(","):
                    if f.strip():
                        fonts.add(f.strip())
    if fonts:
        return sorted(fonts)
    # Cross-platform fallback when fontconfig is absent (Windows / macOS)
    sys_name = platform.system()
    if sys_name == "Windows":
        try:
            import winreg
            for root_key in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(root_key, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as key:
                        for i in range(winreg.QueryInfoKey(key)[1]):
                            fam = winreg.EnumValue(key, i)[0].split("(")[0].strip()
                            fam = re.sub(r"\s+(Regular|Bold Italic|Bold|Italic|Medium|SemiBold|Light)$", "", fam, flags=re.I).strip()
                            if fam:
                                fonts.add(fam)
                except OSError:
                    pass
        except ImportError:
            pass
        if fonts:
            return sorted(fonts)
    dirs = []
    if sys_name == "Darwin":
        dirs = [Path("/System/Library/Fonts"), Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
    elif sys_name == "Windows":
        win = Path(os.environ.get("WINDIR", "C:/Windows"))
        dirs = [win / "Fonts", Path.home() / "AppData/Local/Microsoft/Windows/Fonts"]
    else:
        dirs = [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".local/share/fonts"]
    exts = {".ttf", ".otf", ".ttc", ".woff2"}
    for d in dirs:
        if d.exists():
            try:
                for p in d.rglob("*"):
                    if p.suffix.lower() in exts:
                        fonts.add(p.stem.replace("-", " ").replace("_", " ").strip())
            except Exception:
                pass
    return sorted(fonts)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="Optional path to write JSON report")
    ap.add_argument("--json", action="store_true", help="Print JSON to stdout")
    args = ap.parse_args()

    out = {"ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))}
    if out["ffmpeg"]:
        _, enc, _ = run(["ffmpeg", "-hide_banner", "-encoders"])
        _, flt, _ = run(["ffmpeg", "-hide_banner", "-filters"])
        out["x264"] = "libx264" in enc
        out["aac"] = " aac " in enc
        out["prores_alpha"] = "prores_ks" in enc
        out["vp9_alpha"] = "libvpx-vp9" in enc
        out["sidechaincompress"] = "sidechaincompress" in flt
        out["overlay_filter"] = " overlay " in flt
    out["chromium"], out["chromium_detail"] = chromium_ok()
    out["numpy"] = has_mod("numpy")
    out["pillow"] = has_mod("PIL")
    out["node"] = bool(shutil.which("node"))
    out["npx"] = bool(shutil.which("npx"))
    out["manim"] = bool(shutil.which("manim") or has_mod("manim"))
    out["tts"] = (
        [t for t in ("piper", "espeak-ng", "espeak", "say") if shutil.which(t)]
        + [m for m in ("pyttsx3", "TTS") if has_mod(m)]
    )
    out["speech_to_text"] = [m for m in ("faster_whisper", "whisper") if has_mod(m)]
    out["network"] = has_network()
    out["fonts"] = detect_fonts()
    out["render_here"] = bool(out["ffmpeg"] and out.get("x264") and out["chromium"])
    out["composite_here"] = bool(out["render_here"] and out.get("overlay_filter"))
    out["alpha_mov_here"] = bool(out["ffmpeg"] and out.get("prores_alpha") and out["chromium"])
    out["verify_here"] = bool(out["ffmpeg"] and out["numpy"])

    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(out, indent=2))
        return 0

    yn = lambda b: "yes" if b else "NO"
    print("Video Recreator — Environment Capabilities")
    print(f"  render code animations (MP4) .... {yn(out['render_here'])}" + ("" if out["render_here"] else f"  -> {out['chromium_detail'] if not out['chromium'] else 'ffmpeg/x264 missing'}"))
    print(f"  single-pass RGBA composite ...... {yn(out['composite_here'])}")
    print(f"  transparent ProRes 4444 (.mov) .. {yn(out['alpha_mov_here'])}")
    print(f"  transparent VP9 (.webm) ......... {yn(bool(out.get('vp9_alpha') and out['chromium']))}")
    print(f"  verify output (verify.py) ....... {yn(out['verify_here'])}")
    print(f"  Node / npx (Remotion capable) ... {yn(out['node'] and out['npx'])}")
    print(f"  Manim (math animation) .......... {yn(out['manim'])}")
    print(f"  local TTS ....................... {', '.join(out['tts']) or 'none'}")
    print(f"  internet (live tool check) ...... {yn(out['network'])}")
    print(f"  detected fonts .................. {len(out['fonts'])}")
    if not out["render_here"]:
        print("\nNOTE: Cannot render locally (needs ffmpeg + libx264 + playwright Chromium). Build the complete project and give the user RUN.md commands.")
    if args.out:
        print(f"\n(saved: {args.out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())