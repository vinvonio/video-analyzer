#!/usr/bin/env python3
"""
scaffold.py (Skill 2: video-recreator) - create a ready-to-edit code animation or RGBA overlay
project directly from a universal style-blueprint.json (v1.0.0).

  python scripts/scaffold.py OUTDIR --blueprint blueprint/style-blueprint.json [--alpha] [--blank] [--duration N]

Writes OUTDIR/{index.html, engine.js, recipes.js, style.js, content.js, scenes.js, RUN.md, assets/}.
Zero regex mutation of scenes.js: scenes.js reads STYLE.canvas.duration and STYLE.canvas.transparent directly.
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TEMPLATE = ASSETS / "template"

CATEGORY_FALLBACKS = {
    "monospace": ["JetBrains Mono", "Fira Code", "DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", "Consolas", "Menlo", "Courier New"],
    "serif": ["Georgia", "DejaVu Serif", "Liberation Serif", "Noto Serif", "Times New Roman"],
    "slab-serif": ["Rockwell", "DejaVu Serif", "Liberation Serif", "Georgia"],
    "default": ["Inter", "DejaVu Sans", "Liberation Sans", "Noto Sans", "Helvetica Neue", "Arial", "FreeSans"],
}

TRANSITION_MAP = {
    "hard_cut": "cut",
    "cut": "cut",
    "cross_dissolve": "fade",
    "fade": "fade",
    "slide_left": "slideLeft",
    "slideLeft": "slideLeft",
    "slide_right": "slideRight",
    "slideRight": "slideRight",
    "slide_up": "slideUp",
    "slideUp": "slideUp",
    "zoom_in": "zoomIn",
    "zoomIn": "zoomIn",
    "wipe": "wipe",
}

FRAME_FEEL_FPS = {
    "smooth_native": None,
    "on_twos_12fps": 12,
    "on_threes_8fps": 8,
    "stop_motion": 10,
}


def _num(val, default: float) -> float:
    return float(default if val is None else val)


def installed_fonts() -> set:
    fonts = set()
    if shutil.which("fc-list"):
        try:
            r = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=15)
            if r.returncode == 0:
                fonts = {f.strip() for ln in r.stdout.splitlines() for f in ln.split(",") if f.strip()}
        except Exception:
            pass
    if fonts:
        return fonts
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
            return fonts
    dirs = []
    if sys_name == "Darwin":
        dirs = [Path("/System/Library/Fonts"), Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
    elif sys_name == "Windows":
        win = Path(os.environ.get("WINDIR", "C:/Windows"))
        dirs = [win / "Fonts", Path.home() / "AppData/Local/Microsoft/Windows/Fonts"]
    for d in dirs:
        if d.exists():
            try:
                for p in d.rglob("*"):
                    if p.suffix.lower() in {".ttf", ".otf", ".ttc"}:
                        fonts.add(p.stem.replace("-", " ").replace("_", " ").strip())
            except Exception:
                pass
    return fonts


def resolve_font_candidates(candidates: list, have: set, category: str = "", role: str = ""):
    if not candidates:
        candidates = []
    low = {h.lower(): h for h in have}
    for want in candidates:
        if not want:
            continue
        if not have:
            return want, "unchecked (font list unavailable)"
        if want in have:
            return want, "installed"
        if want.lower() in low:
            return low[want.lower()], "installed"
    # Try fc-match on top candidate for non-mono fonts
    is_mono = role == "mono" or "mono" in category.lower()
    if candidates and shutil.which("fc-match") and not is_mono:
        try:
            r = subprocess.run(["fc-match", "-f", "%{family}", candidates[0]], capture_output=True, text=True, timeout=5)
            m = r.stdout.split(",")[0].strip() if r.returncode == 0 else ""
            if m and m in have:
                return m, f"candidates {candidates} not installed -> fc-match '{m}'"
        except Exception:
            pass
    cat_key = "monospace" if is_mono else ("serif" if "serif" in category.lower() else "default")
    for cand in CATEGORY_FALLBACKS[cat_key]:
        if cand in have or cand.lower() in low:
            matched = cand if cand in have else low[cand.lower()]
            return matched, f"candidates {candidates} not installed -> nearest installed '{matched}'"
    chosen = candidates[0] if candidates else CATEGORY_FALLBACKS[cat_key][0]
    return chosen, f"no installed match for {candidates}; keeping '{chosen}'"


def build_style_from_blueprint(bp: dict, alpha: bool, duration_override=None, fps_override=None, size_override=None):
    notes = []
    canvas_bp = bp.get("canvas") or {}
    w = int(canvas_bp.get("width") or 1920)
    h = int(canvas_bp.get("height") or 1080)
    if size_override:
        w, h = size_override
    fps = int(round(_num(fps_override if fps_override is not None else canvas_bp.get("fps"), 30.0)))
    dur = _num(duration_override if duration_override is not None else (bp.get("source_summary") or {}).get("duration_s"), 15.0)
    if dur <= 0:
        dur = 15.0
    safe_pct = canvas_bp.get("safe_area_pct") or {"left": 5.0, "right": 5.0, "top": 6.0, "bottom": 8.0}
    safe = {
        "l": round(_num(safe_pct.get("left"), 5.0) / 100.0, 4),
        "r": round(_num(safe_pct.get("right"), 5.0) / 100.0, 4),
        "t": round(_num(safe_pct.get("top"), 6.0) / 100.0, 4),
        "b": round(_num(safe_pct.get("bottom"), 8.0) / 100.0, 4),
    }

    motion_bp = bp.get("motion") or {}
    q_fps = FRAME_FEEL_FPS.get(motion_bp.get("frame_rate_feel") or "smooth_native")

    palette = {
        "bg": "#0B1020", "surface": "#141B2D", "fg": "#F8FAFC",
        "muted": "#94A3B8", "accent": "#4ADE80", "accent2": "#60A5FA",
        "warn": "#F59E0B", "danger": "#F87171",
    }
    pal_bp = bp.get("palette") or {}
    roles_bp = pal_bp.get("roles") or {}
    for role, val in roles_bp.items():
        if isinstance(val, dict) and val.get("hex"):
            palette[role] = val["hex"]
        elif isinstance(val, str):
            palette[role] = val

    raw_syntax = pal_bp.get("code_syntax_colors") or {}
    code_syntax = {}
    if isinstance(raw_syntax, dict):
        for token, val in raw_syntax.items():
            if isinstance(val, dict) and val.get("hex"):
                code_syntax[token] = val["hex"]
            elif isinstance(val, str) and val.strip():
                code_syntax[token] = val.strip()

    have = installed_fonts()
    fonts = {"display": "Inter", "body": "Inter", "mono": "DejaVu Sans Mono"}
    requested_fonts = {}
    type_scale = {"title": 0.085, "body": 0.042, "caption": 0.052, "mono": 0.036}
    type_roles = (bp.get("typography") or {}).get("roles") or {}
    for role, spec in type_roles.items():
        if not isinstance(spec, dict):
            continue
        cands = spec.get("font_candidates") or ([spec["font_family"]] if spec.get("font_family") else [])
        requested_fonts[role] = cands
        if role in ("display", "body", "mono", "caption"):
            got, note = resolve_font_candidates(cands, have, spec.get("fallback_category") or "", role)
            fonts[role] = got
            if note != "installed":
                notes.append(f"font {role}: {note}")
        if spec.get("size_pct_h"):
            key = "title" if role == "display" else role
            type_scale[key] = round(float(spec["size_pct_h"]) / 100.0, 4)

    # Convert universal blueprint motion presets into engine-ready STYLE.theme.motion
    motion_presets = {}
    for pname, pspec in (motion_bp.get("presets") or {}).items():
        if not isinstance(pspec, dict):
            continue
        entry = {
            "dur": _num(pspec.get("duration_s"), 0.4),
            "delay": _num(pspec.get("delay_s"), 0.0),
            "stagger": _num(pspec.get("stagger_s"), 0.0),
            "ease": pspec.get("curve") or {"type": "cubic-bezier", "bezier": [0.22, 1.0, 0.36, 1.0]},
            "properties": pspec.get("properties") or [],
        }
        travel = pspec.get("travel_pct") or {}
        if travel:
            entry["travelPct"] = {"x": _num(travel.get("x"), 0.0), "y": _num(travel.get("y"), 0.0)}
            dist_mag = max(abs(entry["travelPct"]["x"]), abs(entry["travelPct"]["y"])) / 100.0
            if dist_mag > 0:
                entry["dist"] = round(dist_mag, 4)
        if pspec.get("scale_from") is not None:
            entry["from"] = float(pspec["scale_from"])
        motion_presets[pname] = entry

    # Semantic aliases so template/recipes inherit schema presets without hardcoding names
    if "focal_pop" in motion_presets and "pop" not in motion_presets:
        motion_presets["pop"] = dict(motion_presets["focal_pop"])
    if "headline_enter" in motion_presets and "riseIn" not in motion_presets:
        motion_presets["riseIn"] = dict(motion_presets["headline_enter"])

    tr_bp = motion_bp.get("scene_transitions") or {}
    tr_type = TRANSITION_MAP.get(tr_bp.get("primary") or "fade", "fade")
    scene_transition = {
        "type": tr_type,
        "dur": 0.0 if tr_type == "cut" and tr_bp.get("duration_s") is None else _num(tr_bp.get("duration_s"), 0.3),
        "ease": tr_bp.get("curve") or {"type": "cubic-bezier", "bezier": [0.4, 0.0, 0.2, 1.0]},
    }

    audio_bp = bp.get("audio") or {}
    music_bp = audio_bp.get("music") or {}
    audio_cfg = {
        "hasAudio": bool(audio_bp.get("has_audio", True)),
        "targetLufs": audio_bp.get("integrated_lufs"),
        "musicGainDb": _num(music_bp.get("relative_level_db_under_voice"), -18.0),
        "duck": bool(True if music_bp.get("ducking") is None else music_bp.get("ducking")),
    }

    style = {
        "schemaVersion": bp.get("schema_version") or "1.0.0",
        "canvas": {
            "width": w,
            "height": h,
            "fps": fps,
            "duration": round(dur, 2),
            "safe": safe,
            "transparent": bool(alpha),
            "quantizeFps": q_fps,
        },
        "theme": {
            "palette": palette,
            "fonts": fonts,
            "motion": motion_presets,
            "code": code_syntax,
        },
        "type": type_scale,
        "sceneTransition": scene_transition,
        "audio": audio_cfg,
        "antiStyle": (bp.get("fingerprint") or {}).get("anti_style") or [],
        "requestedFonts": requested_fonts,
    }
    return style, notes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdir", help="Destination folder for the code animation project")
    ap.add_argument("--blueprint", help="Path to universal style-blueprint.json (v1.0.0)")
    ap.add_argument("--alpha", action="store_true", help="Enable RGBA transparent stage for overlay compositing")
    ap.add_argument("--blank", action="store_true", help="Start with a minimal single scene instead of the multi-scene template")
    ap.add_argument("--duration", type=float, help="Override total duration in seconds")
    ap.add_argument("--fps", type=int, help="Override frame rate")
    ap.add_argument("--size", help="Override canvas WxH (e.g. 1080x1920)")
    a = ap.parse_args()

    size_override = None
    if a.size:
        parts = a.size.lower().split("x")
        if len(parts) != 2 or not all(p.isdigit() and int(p) > 0 for p in parts):
            print(f"ERROR: invalid --size '{a.size}', expected WxH (e.g. 1920x1080)", file=sys.stderr)
            return 1
        size_override = (int(parts[0]), int(parts[1]))

    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(exist_ok=True)

    for fname in ("index.html", "content.js", "scenes.js"):
        shutil.copy(TEMPLATE / fname, out / fname)
    shutil.copy(ASSETS / "engine.js", out / "engine.js")
    shutil.copy(ASSETS / "recipes.js", out / "recipes.js")

    bp = json.loads(Path(a.blueprint).read_text(encoding="utf-8")) if a.blueprint else {}
    style, notes = build_style_from_blueprint(
        bp, alpha=a.alpha, duration_override=a.duration, fps_override=a.fps, size_override=size_override
    )

    (out / "style.js").write_text(
        "// STYLE: generated from universal style-blueprint.json. Tune look values here, not in scenes.js.\n"
        "const STYLE = " + json.dumps(style, indent=2) + ";\n",
        encoding="utf-8",
    )

    if a.blank:
        (out / "content.js").write_text(
            "// CONTENT: topic text, data, and narration. Edit this file to change topics.\n"
            "const CONTENT = { headline: 'Your Headline Here' };\n",
            encoding="utf-8",
        )
        (out / "scenes.js").write_text(
            "// SCENES: build reusable scene functions here. Times inside a scene are local (0 = scene start).\n"
            "const T = STYLE.theme, W = STYLE.canvas.width, H = STYLE.canvas.height;\n"
            "const V = createVideo({ ...STYLE.canvas, theme: T });\n"
            "const sz = k => (STYLE.type[k] || 0.05) * H;\n\n"
            "V.scene({ name: 'scene1', dur: STYLE.canvas.duration }, S => {\n"
            "  const t = S.text(CONTENT.headline, {\n"
            "    x: W / 2, y: H / 2, anchor: 'c', align: 'center',\n"
            "    size: sz('title'), weight: 800, font: 'display', name: 'headline'\n"
            "  });\n"
            "  S.preset(t, (T.motion && T.motion.focal_pop) ? 'focal_pop' : 'pop', { at: 0.2 });\n"
            "});\n",
            encoding="utf-8",
        )

    lufs_flag = f" --lufs {style['audio']['targetLufs']}" if style["audio"].get("targetLufs") is not None else ""
    render_script = Path(__file__).resolve().parent / "render.py"
    verify_script = Path(__file__).resolve().parent / "verify.py"

    (out / "RUN.md").write_text(
        "# Run & Verify This Project\n\n"
        "Preview interactively in any browser: open `index.html`.\n\n"
        "## 1. Lint & Stills\n\n"
        f"    python \"{render_script}\" . --lint --lint-out lint.json\n"
        f"    python \"{render_script}\" . --stills 0.5,2.0,4.0 --stills-dir stills\n\n"
        "## 2. Render\n\n"
        "Fast preview (half size, 15 fps):\n\n"
        f"    python \"{render_script}\" . --preview -o preview.mp4\n\n"
        + (
            "Recommended overlay composite over base footage (preserves & mixes base audio):\n\n"
            f"    python \"{render_script}\" . --composite assets/footage.mp4 -o final.mp4{lufs_flag}\n\n"
            "Desktop NLE transparent export (ProRes 4444 .mov — Resolve/Premiere/AE/CapCut Desktop; CapCut Mobile/Web may flatten alpha):\n\n"
            f"    python \"{render_script}\" . --alpha -o overlay.mov\n\n"
            if a.alpha else
            "Final standalone MP4:\n\n"
            f"    python \"{render_script}\" . -o final.mp4{lufs_flag}\n\n"
        )
        + "## 3. Verify Against Blueprint\n\n"
        f"    python \"{verify_script}\" <path/to/style-blueprint.json> final.mp4 --lint lint.json --json verify.json\n",
        encoding="utf-8",
    )

    print(f"Project scaffolded -> {out} ({'RGBA alpha overlay' if a.alpha else 'opaque canvas'})")
    for n in notes:
        print("  note: " + n)
    if not a.blueprint:
        print("  (no --blueprint provided: using default style; edit style.js)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())