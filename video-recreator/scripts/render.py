#!/usr/bin/env python3
"""
render.py (Skill 2: video-recreator) - deterministic Playwright -> ffmpeg renderer with
true RGBA alpha compositing (zero green-screen colorkey) and ffmpeg 4.3+ audio mix compatibility.

  python scripts/render.py PROJECT_DIR -o out.mp4                          # standalone opaque MP4
  python scripts/render.py PROJECT_DIR --composite base.mp4 -o final.mp4   # RECOMMENDED overlay composite (mixes base audio)
  python scripts/render.py PROJECT_DIR --alpha -o overlay.mov              # desktop NLE ProRes 4444 (.mov)
  python scripts/render.py PROJECT_DIR --alpha --alpha-format webm -o o.webm
  python scripts/render.py PROJECT_DIR --alpha --alpha-format png -o frames/
  python scripts/render.py PROJECT_DIR --preview -o preview.mp4            # fast half-size 15fps draft
  python scripts/render.py PROJECT_DIR --stills 0.5,3,7.2                  # PNG stills + contact sheet
  python scripts/render.py PROJECT_DIR --lint                              # layout check

Needs: python playwright + Chromium, ffmpeg/ffprobe. Optional: Pillow (contact sheets), numpy (built-in SFX).
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

_AMIX_HAS_NORMALIZE = None


def die(msg: str, code: int = 1):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", **kw)


def _num(val, default: float) -> float:
    return float(default if val is None else val)


def amix_supports_normalize() -> bool:
    global _AMIX_HAS_NORMALIZE
    if _AMIX_HAS_NORMALIZE is None:
        r = sh(["ffmpeg", "-hide_banner", "-h", "filter=amix"])
        _AMIX_HAS_NORMALIZE = r.returncode == 0 and bool(re.search(r"^\s+normalize\b", r.stdout, re.MULTILINE))
    return _AMIX_HAS_NORMALIZE


def probe_media(path: Path) -> dict:
    r = sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    if r.returncode:
        die(f"ffprobe failed on {path}: {r.stderr.strip()[:250]}")
    j = json.loads(r.stdout)
    streams = j.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(j.get("format", {}).get("duration") or (v.get("duration") if v else 0) or 0.0)
    return {
        "has_video": v is not None,
        "has_audio": a is not None,
        "width": int(v["width"]) if v else 0,
        "height": int(v["height"]) if v else 0,
        "duration_s": dur,
    }


# ------------------------------------------------------------------ browser session
class Page:
    def __init__(self, project, size=None, scale: float = 1.0, transparent: bool = False):
        from playwright.sync_api import sync_playwright
        self.index = Path(project)
        if self.index.is_dir():
            self.index = self.index / "index.html"
        if not self.index.exists():
            die(f"{self.index} not found")
        self.transparent = transparent
        self.pw = sync_playwright().start()
        launch_args = [
            "--font-render-hinting=none",
            "--hide-scrollbars",
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
        ]
        try:
            self.browser = self.pw.chromium.launch(args=launch_args)
        except Exception:
            try:
                self.browser = self.pw.chromium.launch(args=["--font-render-hinting=none", "--hide-scrollbars"])
            except Exception as e:
                die("could not launch headless Chromium: " + str(e).splitlines()[0] +
                    "\n  Fix: `playwright install chromium`, or run this on a machine that has it.")
        self.errors = []
        self.ctx = self.browser.new_context(viewport={"width": 640, "height": 360})
        init_js = "window.__RENDER__ = true;" + ("window.__ALPHA__ = true;" if transparent else "")
        self.ctx.add_init_script(init_js)
        self.page = self.ctx.new_page()
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", lambda m: (m.type in ("error", "warning")) and self.errors.append(f"console.{m.type}: {m.text}"))
        self.page.goto(self.index.resolve().as_uri())
        self._wait_ready()
        self.meta = self.page.evaluate("window.__meta")
        if not self.meta:
            die("page did not define window.__meta - is engine.js loaded and createVideo() called?\n" + "\n".join(self.errors[:5]))
        if self.meta.get("transparent") and not self.transparent:
            self.transparent = True
        W, H = int(self.meta["width"]), int(self.meta["height"])
        vw, vh = size if size else (round(W * scale), round(H * scale))
        vw, vh = max(2, vw - (vw % 2)), max(2, vh - (vh % 2))
        self.vw, self.vh = vw, vh
        self.page.set_viewport_size({"width": vw, "height": vh})
        self.page.evaluate("window.dispatchEvent(new Event('resize'))")
        self._wait_ready()
        self.audio = self.page.evaluate("window.__audio || []")
        self.scenes = self.page.evaluate("window.__scenes || []")
        if self.errors:
            print("Page reported problems while loading:\n  " + "\n  ".join(dict.fromkeys(self.errors)), file=sys.stderr)

    def _wait_ready(self):
        try:
            self.page.evaluate("window.__ready")
        except Exception as e:
            die("page error while loading: " + str(e).splitlines()[0] + "\n" + "\n".join(self.errors[:5]))

    def seek(self, t: float):
        self.page.evaluate("t => window.__seek(t)", t)

    def shot(self, fmt: str = "png"):
        kw = {"type": fmt}
        if fmt == "jpeg":
            kw["quality"] = 95
        elif self.transparent:
            kw["omit_background"] = True
        return self.page.screenshot(**kw)

    def lint(self, times: list):
        return self.page.evaluate("ts => window.__lint(ts)", times)

    def close(self):
        try:
            self.browser.close()
            self.pw.stop()
        except Exception:
            pass


# ------------------------------------------------------------------ video streaming
def x264_args(fps: int, crf: int, preset: str) -> list:
    return [
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-r", str(fps), "-movflags", "+faststart",
    ]


def render_frames_opaque(pg: Page, out: Path, f0: int, f1: int, fps: int, fmt: str, crf: int, preset: str, label: str = ""):
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps),
        "-c:v", "png" if fmt == "png" else "mjpeg", "-i", "-",
        "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709",
    ] + x264_args(fps, crf, preset) + [str(out)]
    _stream_frames(pg, cmd, f0, f1, fps, fmt, label)


def render_frames_composite(pg: Page, base_video: Path, out: Path, f0: int, f1: int, fps: int, r0: float, dur_seg: float, crf: int, preset: str):
    """Single-pass RGBA overlay composite over BASE_VIDEO (zero green screen, crisp antialiased edges)."""
    w, h = pg.vw, pg.vh
    fc = (
        f"[0:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=rgba[bg];"
        f"[1:v]format=rgba[fg];"
        f"[bg][fg]overlay=0:0:shortest=1:format=auto,"
        f"scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p[vout]"
    )
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-ss", f"{r0:.3f}", "-t", f"{dur_seg:.3f}", "-i", str(base_video),
        "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-",
        "-filter_complex", fc, "-map", "[vout]", "-an",
    ] + x264_args(fps, crf, preset) + [str(out)]
    _stream_frames(pg, cmd, f0, f1, fps, "png", label="[composite] ")


def render_frames_alpha(pg: Page, out: Path, f0: int, f1: int, fps: int, alpha_fmt: str, crf: int):
    if alpha_fmt == "png":
        out.mkdir(parents=True, exist_ok=True)
        n = f1 - f0
        t0 = time.time()
        for i, f in enumerate(range(f0, f1)):
            pg.seek(f / fps)
            (out / f"frame_{i + 1:06d}.png").write_bytes(pg.shot("png"))
            if (i + 1) % 60 == 0 or i + 1 == n:
                el = time.time() - t0
                print(f"  [alpha-png] frame {i + 1}/{n}  {el:.0f}s elapsed", file=sys.stderr, flush=True)
        return

    if alpha_fmt == "mov":
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps),
            "-c:v", "png", "-i", "-",
            "-vf", "format=rgba,scale=out_color_matrix=bt709:out_range=tv,format=yuva444p10le",
            "-c:v", "prores_ks", "-profile:v", "4444", "-vendor", "apl0",
            "-alpha_bits", "16", "-pix_fmt", "yuva444p10le",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-r", str(fps), str(out),
        ]
        _stream_frames(pg, cmd, f0, f1, fps, "png", label="[alpha-prores4444] ")
    elif alpha_fmt == "webm":
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps),
            "-c:v", "png", "-i", "-",
            "-vf", "format=rgba,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p",
            "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", str(crf),
            "-auto-alt-ref", "0", "-r", str(fps), str(out),
        ]
        _stream_frames(pg, cmd, f0, f1, fps, "png", label="[alpha-vp9] ")
    else:
        die(f"unsupported --alpha-format: {alpha_fmt}")


def _stream_frames(pg: Page, cmd: list, f0: int, f1: int, fps: int, fmt: str, label: str = ""):
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = f1 - f0
    t0 = time.time()
    try:
        for i, f in enumerate(range(f0, f1)):
            pg.seek(f / fps)
            ff.stdin.write(pg.shot(fmt))
            if (i + 1) % 60 == 0 or i + 1 == n:
                el = time.time() - t0
                rem = el / (i + 1) * (n - i - 1)
                print(f"  {label}frame {i + 1}/{n}  {el:.0f}s elapsed, ~{rem:.0f}s left", file=sys.stderr, flush=True)
        ff.stdin.close()
    except (BrokenPipeError, OSError):
        pass
    err = ff.stderr.read().decode(errors="replace")
    ff.wait()
    if ff.returncode:
        die("ffmpeg failed: " + err[-700:])


# ------------------------------------------------------------------ audio
def measure_lufs(path: Path):
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr.split("Summary:")[-1]
    m = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    return float(m.group(1)) if m else None


def build_audio(cues: list, project: Path, r0: float, duration: float, out_wav: Path,
                lufs=None, duck_db: float = 14.0, base_audio_src: Path = None) -> bool:
    """Mix code cues (and optional base video audio) trimmed cleanly to [r0, r0 + duration]."""
    tmp = Path(tempfile.mkdtemp(prefix="sfx_"))
    inputs = []
    buses = {"sfx": [], "voice": [], "music": [], "base": []}
    try:
        import make_sfx
    except Exception:
        make_sfx = None

    if base_audio_src is not None:
        inputs.append((str(base_audio_src), False))
        buses["base"].append((0, {"kind": "base", "at": 0.0, "gain": 0.0, "_base_trim": (r0, duration)}))

    for c in cues:
        kind = c.get("kind", "sfx")
        if kind not in buses:
            continue
        src = c.get("src") or c.get("name")
        if not src:
            continue
        at_abs = _num(c.get("at"), 0.0)
        rel_at = at_abs - r0
        if rel_at >= duration - 1e-3:
            continue
        path = None
        if kind == "sfx" and make_sfx and src in make_sfx.GEN:
            try:
                path = make_sfx.generate(src, tmp)
            except Exception as e:
                print(f"  (could not synthesise sfx '{src}': {e})", file=sys.stderr)
        if path is None:
            p = Path(src)
            p = p if p.is_absolute() else (Path(project) / p)
            if p.exists():
                path = p
        if path is None:
            print(f"  warning: audio file not found for cue {c} - skipped", file=sys.stderr)
            continue
        loop = bool(kind == "music" if c.get("loop") is None else c.get("loop"))
        if not loop and rel_at < 0:
            c_dur = probe_media(Path(path))["duration_s"]
            if c_dur > 0 and (rel_at + c_dur) <= 1e-3:
                continue
        idx = len(inputs)
        inputs.append((str(path), loop))
        buses[kind].append((idx, dict(c, _rel_at=rel_at)))

    if not inputs:
        shutil.rmtree(tmp, ignore_errors=True)
        return False

    cmd = ["ffmpeg", "-v", "error", "-y"]
    for path, loop in inputs:
        cmd += (["-stream_loop", "-1"] if loop else []) + ["-i", path]

    has_norm = amix_supports_normalize()
    fc = []

    def chain(idx: int, c: dict, kind: str) -> str:
        f = [f"[{idx}:a]aformat=sample_fmts=flt|fltp:sample_rates=48000:channel_layouts=stereo"]
        if kind == "base":
            b0, bdur = c["_base_trim"]
            f.append(f"atrim=start={max(0.0, b0):.3f}:duration={max(0.05, bdur):.3f},asetpts=PTS-STARTPTS")
            f.append(f"volume={_num(c.get('gain'), 0.0)}dB")
            if not has_norm:
                f.append(f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}")
            return ",".join(f)

        rel_at = float(c["_rel_at"])
        clip_offset = max(0.0, -rel_at)
        delay_ms = max(0, int(round(max(0.0, rel_at) * 1000.0)))

        if kind == "music":
            start_abs = _num(c.get("at"), 0.0)
            if c.get("dur") is not None:
                total_len = float(c["dur"])
            elif c.get("end") is not None:
                total_len = max(0.1, float(c["end"]) - start_abs)
            else:
                total_len = max(0.1, r0 + duration - start_abs)
            if clip_offset >= total_len:
                f.append("volume=0")
                if not has_norm:
                    f.append(f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}")
                return ",".join(f)
            f.append(f"atrim=start={clip_offset:.3f}:end={total_len:.3f},asetpts=PTS-STARTPTS")
            seg_len = total_len - clip_offset
            fi = _num(c.get("fadeIn"), 1.0) if clip_offset == 0 else 0.0
            fo = _num(c.get("fadeOut"), 1.5)
            if fi > 0:
                f.append(f"afade=t=in:st=0:d={min(fi, seg_len):.3f}")
            if fo > 0:
                f.append(f"afade=t=out:st={max(0.0, seg_len - fo):.3f}:d={min(fo, seg_len):.3f}")
        else:
            trim_end = float(c["trim"]) if c.get("trim") is not None else None
            if clip_offset > 0 or trim_end is not None:
                if trim_end is not None and clip_offset >= trim_end:
                    f.append("volume=0")
                    if not has_norm:
                        f.append(f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}")
                    return ",".join(f)
                t_clause = f"start={clip_offset:.3f}" + (f":end={trim_end:.3f}" if trim_end is not None else "")
                f.append(f"atrim={t_clause},asetpts=PTS-STARTPTS")

        f.append(f"volume={_num(c.get('gain'), 0.0)}dB")
        if delay_ms > 0:
            f.append(f"adelay={delay_ms}|{delay_ms}")
        # On ffmpeg <= 4.3 (no amix normalize=0), pad every input to exact duration so amix divisor stays constant
        if not has_norm:
            f.append(f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}")
        return ",".join(f)

    def mix_streams(stream_labels: list, out_label: str, finalize: bool = False) -> str:
        n_in = len(stream_labels)
        tail = f",atrim=0:{duration:.3f},apad=whole_dur={duration:.3f}" if finalize else ""
        if n_in == 1:
            return f"[{stream_labels[0]}]anull{tail}[{out_label}]"
        prefix = "".join(f"[{o}]" for o in stream_labels)
        if has_norm:
            return f"{prefix}amix=inputs={n_in}:normalize=0:dropout_transition=0{tail}[{out_label}]"
        return f"{prefix}amix=inputs={n_in}:dropout_transition=0,volume={n_in}{tail}[{out_label}]"

    labels = {}
    for kind in ("base", "sfx", "voice", "music"):
        outs = []
        for idx, c in buses[kind]:
            lab = f"a{idx}"
            fc.append(chain(idx, c, kind) + f"[{lab}]")
            outs.append(lab)
        if outs:
            if len(outs) == 1:
                labels[kind] = outs[0]
            else:
                fc.append(mix_streams(outs, f"{kind}bus"))
                labels[kind] = f"{kind}bus"

    mix_in = []
    key_bus = "voice" if "voice" in labels else ("base" if "base" in labels else None)
    need_duck = key_bus is not None and "music" in labels and any(True if c.get("duck") is None else bool(c.get("duck")) for _, c in buses["music"])
    if need_duck:
        ratio = max(2.0, min(20.0, duck_db / 1.4))
        fc.append(f"[{labels[key_bus]}]asplit=2[key_mix][key_sc]")
        fc.append(f"[{labels['music']}]aformat=sample_fmts=flt:sample_rates=48000:channel_layouts=stereo[music_sc]")
        fc.append("[key_sc]aformat=sample_fmts=flt:sample_rates=48000:channel_layouts=stereo[key_sc_fmt]")
        fc.append(f"[music_sc][key_sc_fmt]sidechaincompress=threshold=0.03:ratio={ratio:.1f}:attack=15:release=350:makeup=1[music_d]")
        mix_in += ["music_d", "key_mix"]
        for k in ("base", "voice"):
            if k in labels and k != key_bus:
                mix_in.append(labels[k])
    else:
        mix_in += [labels[k] for k in ("base", "music", "voice") if k in labels]
    if "sfx" in labels:
        mix_in.append(labels["sfx"])

    fc.append(mix_streams(mix_in, "mix", finalize=True))
    cmd += ["-filter_complex", ";".join(fc), "-map", "[mix]", "-ar", "48000", "-ac", "2", str(out_wav)]
    r = sh(cmd)
    shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode:
        print("  audio mix failed (falling back to silent): " + r.stderr[-450:], file=sys.stderr)
        return False

    if lufs is not None:
        cur = measure_lufs(out_wav)
        if cur is not None and cur > -70:
            gain = max(-30.0, min(30.0, lufs - cur))
            tmp2 = str(out_wav) + ".norm.wav"
            r2 = sh(["ffmpeg", "-v", "error", "-y", "-i", str(out_wav), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false", tmp2])
            if r2.returncode == 0:
                os.replace(tmp2, out_wav)
                print(f"  audio gain-matched: {cur:.1f} -> ~{lufs:.1f} LUFS", file=sys.stderr)
    return True


def make_silent_wav(dur_seg: float, out_wav: Path) -> bool:
    r = sh(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{dur_seg:.3f}", str(out_wav)])
    if r.returncode:
        print("  warning: failed to generate silent audio track: " + r.stderr[-250:], file=sys.stderr)
        return False
    return out_wav.exists()


def mux(video: Path, audio, out: Path, container: str = "mp4"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video)]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-c:v", "copy"]
    if audio:
        if container == "mov":
            cmd += ["-c:a", "pcm_s16le", "-shortest"]
        elif container == "webm":
            cmd += ["-c:a", "libopus", "-b:a", "192k", "-shortest"]
        else:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:
        cmd += ["-an"]
    if container == "mp4":
        cmd += ["-movflags", "+faststart"]
    r = sh(cmd + [str(out)])
    if r.returncode:
        die("mux failed: " + r.stderr[-500:])


# ------------------------------------------------------------------ commands
def cmd_lint(pg: Page, a) -> int:
    dur = float(pg.meta["duration"])
    times = {round(i * 0.5, 2) for i in range(int(dur / 0.5) + 1)}
    for s in pg.scenes:
        times |= {round(s["at"] + 0.45, 2), round(s["at"] + s["dur"] - 0.3, 2), round(s["at"] + s["dur"] / 2, 2)}
    times = sorted(t for t in times if 0 <= t < dur)
    issues = pg.lint(times)
    merged = {}
    for i in issues:
        key = (i["type"], i["node"])
        m = merged.setdefault(key, {
            "type": i["type"], "node": i["node"], "times": [],
            "detail": {k: v for k, v in i.items() if k not in ("t", "type", "node")},
        })
        m["times"].append(i["t"])
    out = list(merged.values())
    lp = Path(a.lint_out)
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text(json.dumps({"checked_times": len(times), "issues": out}, indent=2), encoding="utf-8")
    if not out:
        print(f"LINT OK: {len(times)} sample times, 0 layout issues.")
    else:
        print(f"LINT: {len(out)} problem(s) across {len(times)} sample times:")
        hints = {
            "off-canvas": "move/resize element or shorten text",
            "outside-safe-area": "pull inside safe margins (or set STYLE.canvas.safe if intentional)",
            "text-overlap": "separate elements or pass overlapOK:true if intentional",
            "tiny-text": "increase font size (>= 2% of frame height)",
        }
        for m in out:
            ts = [round(x, 2) + 0.0 for x in m["times"]]
            rng = f"{ts[0]}s" if len(ts) == 1 else f"{ts[0]}s-{ts[-1]}s ({len(ts)} samples)"
            print(f"  - {m['type']}: {m['node']} at {rng} {m['detail'] or ''} -> {hints.get(m['type'], '')}")
    print(f"(details: {lp})")
    return 2 if (out and a.strict) else 0


def cmd_stills(pg: Page, a) -> int:
    outdir = Path(a.stills_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    files = []
    for t in [float(x) for x in a.stills.split(",") if x.strip()]:
        pg.seek(min(t, float(pg.meta["duration"]) - 1e-3))
        p = outdir / f"still_{t:07.2f}.png"
        p.write_bytes(pg.shot("png"))
        files.append((p, t))
    if not files:
        die("no valid timestamps in --stills")
    print("\n".join(str(p) for p, _ in files))
    try:
        from PIL import Image, ImageDraw
        cols = 3 if pg.vw >= pg.vh else 5
        cw = 480 if pg.vw >= pg.vh else 240
        ims = []
        for p, t in files:
            im = Image.open(p).convert("RGB")
            im = im.resize((cw, max(1, int(im.height * cw / im.width))))
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 74, 20], fill=(0, 0, 0))
            d.text((5, 3), f"{t:.2f}s", fill=(255, 255, 0))
            ims.append(im)
        rows = math.ceil(len(ims) / cols)
        sheet = Image.new("RGB", (cols * cw, rows * ims[0].height), (28, 28, 32))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * cw, (i // cols) * ims[0].height))
        sp = outdir / "stills_sheet.jpg"
        sheet.save(sp, quality=90)
        print("contact sheet: " + str(sp))
    except Exception as e:
        print("(no contact sheet: " + str(e) + ")")
    return 0


def resolve_composite_path(raw_path: str, project_dir: Path) -> Path:
    cand = Path(raw_path)
    if not cand.exists() and not cand.is_absolute() and (project_dir / cand).exists():
        cand = project_dir / cand
    return cand.resolve()


def cmd_render(pg: Page, a, project_dir: Path) -> int:
    meta = pg.meta
    fps = a.fps or (15 if a.preview else min(int(round(meta["fps"])), 60))
    dur = float(meta["duration"])
    r0, r1 = 0.0, dur
    if a.range:
        r0, r1 = [float(x) for x in a.range.split(":")]
        r1 = min(r1, dur)
    dur_seg = r1 - r0
    f0, f1 = int(round(r0 * fps)), int(round(r1 * fps))
    if f1 <= f0:
        die("empty frame range")

    base_video = resolve_composite_path(a.composite, project_dir) if a.composite else None
    base_info = None
    if base_video:
        if not base_video.exists():
            die(f"--composite base video not found: {base_video}")
        base_info = probe_media(base_video)
        if not base_info["has_video"]:
            die(f"--composite file has no video stream: {base_video}")

    if a.alpha:
        default_out = {"mov": "overlay.mov", "webm": "overlay.webm", "png": "overlay_frames"}[a.alpha_format]
    elif base_video:
        default_out = "composite.mp4"
    else:
        default_out = "preview.mp4" if a.preview else "out.mp4"
    out = Path(a.out or default_out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    crf = a.crf if a.crf is not None else (27 if a.preview else (24 if a.alpha and a.alpha_format == "webm" else 17))
    preset = "veryfast" if a.preview else "medium"
    t0 = time.time()

    if a.alpha and a.alpha_format == "png":
        print(f"Rendering {f1 - f0} RGBA PNG frames: {pg.vw}x{pg.vh} @ {fps} fps -> {out}", file=sys.stderr)
        render_frames_alpha(pg, out, f0, f1, fps, "png", crf)
        if not a.no_audio and pg.audio:
            wav_out = out / "audio_mix.wav"
            if build_audio(pg.audio, project_dir, r0, dur_seg, wav_out, a.lufs, a.duck_db):
                print(f"  wrote audio mix -> {wav_out}", file=sys.stderr)
        print(f"Done in {time.time() - t0:.0f}s -> {out}")
        return 0

    work = Path(tempfile.mkdtemp(prefix="render_"))
    try:
        if a.alpha:
            ext = "mov" if a.alpha_format == "mov" else "webm"
            vid = work / f"video.{ext}"
            print(f"Rendering {f1 - f0} RGBA frames ({a.alpha_format}): {pg.vw}x{pg.vh} @ {fps} fps", file=sys.stderr)
            render_frames_alpha(pg, vid, f0, f1, fps, a.alpha_format, crf)
            container = ext
        elif base_video:
            vid = work / "video.mp4"
            print(f"Compositing {f1 - f0} RGBA overlay frames over {base_video.name}: {pg.vw}x{pg.vh} @ {fps} fps", file=sys.stderr)
            render_frames_composite(pg, base_video, vid, f0, f1, fps, r0, dur_seg, crf, preset)
            container = "mp4"
        else:
            vid = work / "video.mp4"
            fmt = "jpeg" if a.preview else "png"
            print(f"Rendering {f1 - f0} frames: {pg.vw}x{pg.vh} @ {fps} fps ({r0:.1f}s-{r1:.1f}s of {dur:.1f}s)", file=sys.stderr)
            render_frames_opaque(pg, vid, f0, f1, fps, fmt, crf, preset)
            container = "mp4"

        audio_wav = None
        base_audio_src = base_video if (base_video and base_info and base_info["has_audio"] and not a.mute_base_audio) else None
        if not a.no_audio and (pg.audio or base_audio_src):
            audio_wav = work / "mix.wav"
            if build_audio(pg.audio, project_dir, r0, dur_seg, audio_wav, a.lufs, a.duck_db, base_audio_src=base_audio_src):
                src_desc = f"{len(pg.audio)} cue(s)" + (" + base video audio" if base_audio_src else "")
                print(f"  mixed audio: {src_desc}", file=sys.stderr)
            else:
                audio_wav = None
        elif a.silent_track:
            audio_wav = work / "silence.wav"
            if not make_silent_wav(dur_seg, audio_wav):
                audio_wav = None

        mux(vid, audio_wav, out, container=container)
        print(f"Done in {time.time() - t0:.0f}s -> {out}  ({out.stat().st_size / 1e6:.1f} MB)")
        if a.alpha and a.alpha_format == "mov":
            print("Note: ProRes 4444 alpha works in Resolve/Premiere/AE/FCP/CapCut Desktop. For CapCut Mobile/Web, use --composite BASE_VIDEO instead.")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


def run_parallel(a, project: Path, project_dir: Path, scale: float, size) -> int:
    pg = Page(project, size=size, scale=scale, transparent=False)
    meta, audio = pg.meta, pg.audio
    pg.close()
    fps = a.fps or (15 if a.preview else min(int(round(meta["fps"])), 60))
    dur = float(meta["duration"])
    r0, r1 = (0.0, dur) if not a.range else [float(x) for x in a.range.split(":")]
    r1 = min(r1, dur)
    dur_seg = r1 - r0
    f0, f1 = int(round(r0 * fps)), int(round(r1 * fps))
    if f1 <= f0:
        die("empty frame range")
    n = min(a.workers, f1 - f0)
    edges = [f0 + round(i * (f1 - f0) / n) for i in range(n + 1)]
    work = Path(tempfile.mkdtemp(prefix="render_par_"))
    try:
        procs = []
        seg_files = []
        for i in range(n):
            if edges[i] >= edges[i + 1]:
                continue
            seg = work / f"seg{i:02d}.mp4"
            seg_files.append(seg)
            cmd = [
                sys.executable, str(Path(__file__).resolve()), str(project),
                "--fps", str(fps), "-o", str(seg), "--_chunk", f"{edges[i]}:{edges[i + 1]}",
            ]
            if a.preview:
                cmd.append("--preview")
            if size:
                cmd += ["--size", f"{size[0]}x{size[1]}"]
            elif a.scale:
                cmd += ["--scale", str(a.scale)]
            if a.crf is not None:
                cmd += ["--crf", str(a.crf)]
            procs.append(subprocess.Popen(cmd))
        if any(p.wait() for p in procs):
            die("a parallel render worker failed")
        lst = work / "list.txt"
        lines = []
        for seg in seg_files:
            safe_p = str(seg.resolve()).replace("'", "'\\''")
            lines.append(f"file '{safe_p}'\n")
        lst.write_text("".join(lines), encoding="utf-8")
        vid = work / "video.mp4"
        r = sh(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(vid)])
        if r.returncode:
            die("concat failed: " + r.stderr[-400:])
        audio_wav = None
        if not a.no_audio and audio:
            audio_wav = work / "mix.wav"
            if not build_audio(audio, project_dir, r0, dur_seg, audio_wav, a.lufs, a.duck_db):
                audio_wav = None
        elif a.silent_track:
            audio_wav = work / "silence.wav"
            if not make_silent_wav(dur_seg, audio_wav):
                audio_wav = None
        out = Path(a.out or ("preview.mp4" if a.preview else "out.mp4")).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        mux(vid, audio_wav, out, container="mp4")
        print(f"Done -> {out}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="project folder (with index.html) or an index.html path")
    ap.add_argument("-o", "--out")
    ap.add_argument("--preview", action="store_true", help="half size, 15 fps, jpeg frames: fast drafts")
    ap.add_argument("--alpha", action="store_true", help="render with transparent RGBA background")
    ap.add_argument("--alpha-format", choices=["mov", "webm", "png"], default="mov", help="format for --alpha (default: mov ProRes 4444)")
    ap.add_argument("--composite", help="BASE_VIDEO path: composite transparent RGBA overlay directly over footage in one pass")
    ap.add_argument("--mute-base-audio", action="store_true", help="when using --composite, mute BASE_VIDEO's original audio track")
    ap.add_argument("--fps", type=int)
    ap.add_argument("--scale", type=float, help="output size as fraction of design size")
    ap.add_argument("--size", help="WxH output size (even numbers)")
    ap.add_argument("--crf", type=int)
    ap.add_argument("--range", help="START:END seconds")
    ap.add_argument("--stills", help="comma-separated times; writes PNGs + contact sheet instead of a video")
    ap.add_argument("--stills-dir", default="stills")
    ap.add_argument("--lint", action="store_true", help="check layout and exit")
    ap.add_argument("--lint-out", default="lint.json")
    ap.add_argument("--strict", action="store_true", help="exit 2 if lint finds problems")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--silent-track", action="store_true", help="add silent audio track when no cues exist")
    ap.add_argument("--lufs", type=float, help="gain-match mix to integrated loudness (e.g. -16)")
    ap.add_argument("--duck-db", type=float, default=14.0)
    ap.add_argument("--workers", type=int, default=1, help="parallel browsers (opaque MP4 only)")
    ap.add_argument("--_chunk", help=argparse.SUPPRESS)
    a = ap.parse_args()

    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        die("ffmpeg/ffprobe not found on PATH")
    if a.alpha and a.composite:
        die("use either --composite BASE_VIDEO or --alpha, not both")

    size = tuple(int(x) for x in a.size.lower().split("x")) if a.size else None
    scale = a.scale or (0.5 if a.preview else 1.0)
    project = Path(a.project)
    project_dir = project if project.is_dir() else project.parent

    if a.workers > 1 and not (a.lint or a.stills or a._chunk or a.alpha or a.composite):
        return run_parallel(a, project, project_dir, scale, size)

    transparent = bool(a.alpha or a.composite)
    pg = Page(project, size=size, scale=scale, transparent=transparent)
    try:
        if a.lint:
            return cmd_lint(pg, a)
        if a.stills:
            return cmd_stills(pg, a)
        if a._chunk:
            f0, f1 = [int(x) for x in a._chunk.split(":")]
            fps = a.fps
            fmt = "jpeg" if a.preview else "png"
            crf = a.crf if a.crf is not None else (27 if a.preview else 17)
            preset = "veryfast" if a.preview else "medium"
            render_frames_opaque(pg, Path(a.out), f0, f1, fps, fmt, crf, preset, label=f"[{f0}-{f1}] ")
            return 0
        rc = cmd_render(pg, a, project_dir)
        if pg.errors:
            print("Page reported problems while rendering:\n  " + "\n  ".join(dict.fromkeys(pg.errors)), file=sys.stderr)
        return rc
    finally:
        pg.close()


if __name__ == "__main__":
    raise SystemExit(main())