# video-analyzer

A two-skill AI agent and CLI toolkit for reverse-engineering any reference video into a universal, tool-agnostic **Style Blueprint Package (`v1.0.0`)** and recreating videos on new topics with format-adaptive routing and automated fidelity verification.

```mermaid
flowchart LR
    V["Reference Video"] --> S1["1. video-style-blueprint"]
    S1 --> BP["Blueprint Package v1.0.0"]
    BP --> S2["2. video-recreator"]
    S2 --> RA["Route A: engine.js + render.py"]
    S2 --> RB["Route B: Remotion / Manim"]
    S2 --> RC["Route C/D: AI-Native / Hybrid / Capture + RGBA Overlays"]
    RA --> VER["verify.py (against verification_targets)"]
    RB --> VER
    RC --> VER
```

## Overview

The repository is organized as two complementary skills that communicate strictly through a portable **Blueprint Package** (`style-blueprint.json`, `style-blueprint.md`, `hook-0-to-3s.jpg`, and `annotated-scene-types.jpg`):

1. **[`video-style-blueprint`](./video-style-blueprint/SKILL.md)** — Extracts measurable technical and creative evidence from a reference video (probe metadata, debounced shot cuts, keyframes, contact sheets, 0–3s hook forensics, palette hexes, OCR text timelines, global camera moves, universal easing curves, audio loudness/features, and optional transcripts) and produces a self-contained blueprint plus a recreation playbook.
2. **[`video-recreator`](./video-recreator/SKILL.md)** — Consumes a `v1.0.0` `style-blueprint.json` and a new topic, routes production format-adaptively across deterministic code animation, external frameworks, or AI-native/hybrid workflows with true RGBA alpha compositing, and checks the rendered output directly against the blueprint's `verification_targets` without requiring the original source video.

## Repository Structure

```text
video-analyzer/
├── video-style-blueprint/               # Skill 1: video analysis & blueprint generation
│   ├── SKILL.md                         # Agent workflow and hard boundaries
│   ├── references/
│   │   ├── analysis-protocol.md         # 8-step protocol, 18 analysis layers, CV fallbacks
│   │   ├── blueprint-schema.md          # Universal Blueprint Package v1.0.0 JSON schema
│   │   ├── format-playbooks.md          # Format-specific guidance across 13 video formats
│   │   └── recreation-routing.md        # AI-first + traditional playbook & live verification rules
│   └── scripts/
│       ├── env_check.py                 # Check analysis dependencies (ffmpeg, PIL, cv2, tesseract, STT)
│       ├── video_evidence.py            # Broad evidence pass, hook strip, scene sheets, motion strips
│       └── measure.py                   # Precision OCR, camera tracking, universal easing fit, color probe
├── video-recreator/                     # Skill 2: format-adaptive recreation & verification
│   ├── SKILL.md                         # Recreation workflow and verification rules
│   ├── assets/
│   │   ├── engine.js                    # Zero-dependency deterministic runtime (window.__seek)
│   │   ├── recipes.js                   # Built-in theme-driven scene templates
│   │   └── template/                    # Starter project (index.html, style.js, content.js, scenes.js)
│   ├── references/
│   │   ├── route-selection.md           # Layer ownership & format-to-route decision matrix
│   │   ├── code-animation-guide.md      # engine.js, recipes.js, styling, and RGBA compositing guide
│   │   ├── ai-hybrid-playbook.md        # Live-verified AI/hybrid tool plan, consistency kit & prompts
│   │   └── verification-guide.md        # Automated verification & visual spot-check loop
│   └── scripts/
│       ├── env_check.py                 # Check render, compositing, framework, font & audio capabilities
│       ├── scaffold.py                  # Scaffold runnable code/overlay project from style-blueprint.json
│       ├── render.py                    # Deterministic Playwright -> FFmpeg renderer & RGBA compositor
│       ├── audio_curve.py               # Precompute drift-free audio RMS/band/beat curves for JS
│       ├── make_sfx.py                  # Offline numpy UI/transition SFX synthesizer
│       └── verify.py                    # Grade rendered video against blueprint verification_targets
├── requirements.txt                     # Core Python dependencies
├── requirements-optional.txt            # Optional speech-to-text & math animation dependencies
├── pyproject.toml                       # Linter & test configuration
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── CHANGELOG.md
└── LICENSE
```

## Prerequisites

- **Python** 3.8+
- **FFmpeg & FFprobe** (4.3+ supported) available on `PATH` — required for both analysis and rendering/verification
- **Optional system tools**:
  - `tesseract` on `PATH` — required only for `measure.py ocr`
  - `fontconfig` (`fc-list`, `fc-match`) on Linux/macOS — `env_check.py` and `scaffold.py` include directory fallbacks on Windows/macOS
  - `node` / `npx` — required only if routing to Remotion or syntax-checking JS assets locally

## Installation

1. Clone the repository and create a virtual environment:

   ```bash
   git clone https://github.com/vinvonio/video-analyzer.git
   cd video-analyzer
   python -m venv .venv
   ```

   Activate the virtual environment:

   - **Linux / macOS:** `source .venv/bin/activate`
   - **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`

2. Install core Python dependencies and Playwright's Chromium binary:

   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

3. *(Optional)* Install local speech-to-text (`faster-whisper`) for `video_evidence.py extract --transcribe`:

   ```bash
   pip install -r requirements-optional.txt
   ```

4. Verify your local environment for each skill:

   ```bash
   python video-style-blueprint/scripts/env_check.py
   python video-recreator/scripts/env_check.py
   ```

## Quick Start (CLI)

### 1. Analyze a Reference Video (`video-style-blueprint`)

Run the broad evidence pass and generate the 0–3s hook strip:

```bash
python video-style-blueprint/scripts/video_evidence.py extract path/to/reference.mp4 ev_source
python video-style-blueprint/scripts/video_evidence.py hook path/to/reference.mp4 blueprint/hook-0-to-3s.jpg --dur 3.0 --step 0.2
```

Optional transcript inputs during `extract`:

- Pass `--subs path/to/captions.srt` to analyze existing `.srt`/`.vtt` subtitles.
- Pass `--transcribe` (with optional `--whisper-model base`) if `faster-whisper` or `openai-whisper` is installed.

Run targeted precision measurements as needed:

```bash
# Flat-region or dominant frame colors
python video-style-blueprint/scripts/measure.py color path/to/reference.mp4 1.5 --box 200:120:40:40

# On-screen text timeline (requires tesseract)
python video-style-blueprint/scripts/measure.py ocr path/to/reference.mp4 ev_source

# Global camera motion across shots (requires opencv-python-headless)
python video-style-blueprint/scripts/measure.py camera path/to/reference.mp4 -o ev_source/camera.json

# Universal easing curve fit around one moving element (cubic-bezier / spring / steps / bounce)
python video-style-blueprint/scripts/measure.py ease path/to/reference.mp4 0.4 --dur 1.2 --crop 320:180:100:200

# Build the annotated scene-type contact sheet
python video-style-blueprint/scripts/video_evidence.py sheet path/to/reference.mp4 blueprint/annotated-scene-types.jpg \
  --scenes "S1_Hook@0.8,S2_List@6.2,S3_Chart@14.5"
```

Other inspection helpers in `video_evidence.py`:

- `frame VIDEO TIME [--crop W:H:X:Y] [-o out.png]` — single frame capture for inspecting fonts, UI, or icons.
- `motion VIDEO START [--frames 12] [--step FLOAT] [--crop W:H:X:Y]` — consecutive-frame strip for manual easing inspection when CV tracking hits noise or moving backgrounds.

### 2. Recreate & Verify a Video (`video-recreator`)

Scaffold a code-animation or transparent overlay project directly from a `style-blueprint.json`:

```bash
# Standalone opaque canvas project
python video-recreator/scripts/scaffold.py recreation/project --blueprint blueprint/style-blueprint.json

# Transparent RGBA overlay stage (for compositing over live-action or AI-generated footage)
python video-recreator/scripts/scaffold.py recreation/project --blueprint blueprint/style-blueprint.json --alpha
```

Edit `recreation/project/content.js` (new topic copy/data) and `recreation/project/scenes.js` (scene compositions and timeline), then lint, inspect stills, render, and verify:

```bash
# Layout diagnostics (off-canvas, outside-safe-area, text-overlap, tiny-text)
python video-recreator/scripts/render.py recreation/project --lint --lint-out recreation/lint.json

# Render PNG stills + contact sheet
python video-recreator/scripts/render.py recreation/project --stills 0.5,2.0,4.0 --stills-dir recreation/stills

# Fast half-size 15 fps draft preview
python video-recreator/scripts/render.py recreation/project --preview -o recreation/preview.mp4

# Final standalone MP4 (with optional loudness normalization)
python video-recreator/scripts/render.py recreation/project -o out/recreation.mp4 --lufs -16

# Composite RGBA overlay directly over base footage (preserving and mixing base audio)
python video-recreator/scripts/render.py recreation/project --composite assets/footage.mp4 -o out/recreation.mp4 --lufs -16

# Export transparent overlay for desktop NLEs (ProRes 4444 .mov, VP9 .webm, or PNG sequence)
python video-recreator/scripts/render.py recreation/project --alpha -o out/overlay.mov
```

Optional audio helpers:

```bash
# Synthesize offline UI/transition SFX placeholders (pop, click, tick, whoosh, riser, impact, ding, blip)
python video-recreator/scripts/make_sfx.py recreation/project/assets

# Precompute frame-accurate audio energy/band/beat curves for audio-reactive JS scenes
python video-recreator/scripts/audio_curve.py path/to/audio.mp3 recreation/project/audio_curve.js --fps 30
```

Verify the final render against the blueprint's non-null `verification_targets`:

```bash
python video-recreator/scripts/verify.py blueprint/style-blueprint.json out/recreation.mp4 \
  --lint recreation/lint.json --json recreation/verify.json
```

## Using with AI Coding Agents

Both [`video-style-blueprint`](./video-style-blueprint/SKILL.md) and [`video-recreator`](./video-recreator/SKILL.md) follow the `SKILL.md` skill convention (YAML frontmatter + concise workflow + on-demand `references/`, `scripts/`, and `assets/`). You can install or symlink either folder into your agent's skills directory, or point an agent directly at the repository when analyzing or recreating videos.

## Key Design Principles

- **Universal, Tool-Agnostic Blueprints (`v1.0.0`):** Blueprint outputs use normalized frame percentages (`x%`, `y%`, `w%`, `h%`, `size_pct_h`) and universal motion curves (`cubic-bezier`, `spring`, `steps`, `bounce`) with zero engine-specific syntax.
- **Honest Evidence Tagging:** Findings in blueprints are tagged `[M]` (Measured), `[O]` (Observed), `[I]` (Inferred), `[R]` (Reported), or `[?]` (Unknown), with explicit fallback rules when CV/OCR confidence is low.
- **Format-Adaptive Routing:** Deterministic layers (text, captions, charts, code blocks, exact timing/hex) belong in code or editor overlays (`engine.js`, Remotion, Manim, Motion Canvas), while live-action, talking heads, and photoreal scenes route to real capture or live-verified AI tools.
- **True RGBA Alpha Compositing:** Overlays composite natively via Playwright `omit_background` and FFmpeg alpha/overlay pipelines—never green-screen colorkey.
- **Self-Contained Verification:** `verify.py` grades only active (non-null) targets in `verification_targets` without needing the original reference video.

## Contributing & Community

- [Contributing Guide](./CONTRIBUTING.md)
- [Code of Conduct](./CODE_OF_CONDUCT.md)
- [Security Policy](./SECURITY.md)
- [Changelog](./CHANGELOG.md)

## License

This project is licensed under the [MIT License](./LICENSE).
