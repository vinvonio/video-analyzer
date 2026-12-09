---
name: video-recreator
description: >
  Recreate a video's exact style on a new topic from a universal Style Blueprint Package
  (style-blueprint.json, style-blueprint.md, annotated-scene-types.jpg, hook-0-to-3s.jpg).
  Routes format-adaptively between deterministic code animation (built-in engine.js, Remotion, or Manim),
  AI-native / hybrid workflows (live-verified tools, consistency kits, copy-paste prompt packs, RGBA alpha
  code overlays), and traditional editor guides—then verifies output fidelity directly against the
  blueprint's embedded verification_targets without requiring the original source MP4.
---

# Video Recreator (`video-recreator`)

Turn a universal Blueprint Package (from `video-style-blueprint` or any compatible `v1.0.0` `style-blueprint.json`) and a user's new topic into a verified recreation using the production route that actually fits the video's format.

## Hard Rules

1. **No throwaway builds.** If the user provides a blueprint without specifying a **new topic/script goal** (or when multiple viable routes exist and they haven't picked one), ask briefly for their topic and preferred route before burning compute rendering placeholder videos. Only build a stand-in demo if the user explicitly asks for one.
2. **Format-adaptive routing (no code-first dogma).** Match the primary route to the format's layer stack (`scene_types[].layers[]` and `recommended_routes.primary_route`):
   - **Code animation** (`engine.js`, Remotion, or Manim) -> motion graphics, kinetic typography, infographics, charts, code/math explainers, flat 2D vector, audio visualizers.
   - **AI-native or Hybrid** -> live-action, talking heads, cinematic b-roll, 3D/CGI, painterly art, or AI-native videos. Generate or capture footage slots via live-verified tools, and keep **deterministic layers** (readable text, exact hex colors, charts, captions, timing) in code or editor overlays.
3. **True RGBA transparency—never green-screen colorkey.** When compositing code overlays over footage or AI clips, use `render.py --composite BASE_VIDEO` (recommended default; preserves and mixes base video audio) or `render.py --alpha` (ProRes 4444 / VP9 WebM / PNG sequence). Never paint `#00FF00` green-screen slots.
4. **Live web verification for AI tools.** Whenever recommending or writing prompts for external AI video, image, voice, or music tools, verify current limits, pricing, and commercial terms against official docs and record **source URL + verification date**.
5. **Workspace-relative paths only.** Keep all projects and outputs in workspace-relative folders (e.g., `./recreation/`, `./out/`). Never hardcode container paths or platform-specific file-presentation tools.

---

## Workflow

Load reference files only when needed for the active route.

### Step 1 — Ingest Blueprint & Confirm Scope
- Read the user's Blueprint Package:
  - `style-blueprint.json` (canvas, palette, typography, universal motion curves, structure, script voice, scene layer stacks, audio, `verification_targets`).
  - `style-blueprint.md` (creative rules, voice samples, anti-style).
  - Visually inspect `annotated-scene-types.jpg` and `hook-0-to-3s.jpg` if present.
- **Topic & route check:** If the new topic, target duration, or asset availability (e.g., whether the user has filmed footage/voiceover or wants AI generation) is missing, ask 2–3 concise questions and wait before building.

### Step 2 — Environment Check & Route Selection
- Run the recreation capability check:
  ```bash
  python scripts/env_check.py --out recreation/env.json
  ```
- Read `references/route-selection.md` and commit to the right route:
  - **Route A — Built-in Code Engine (`engine.js` + `render.py`):** Best default for deterministic 2D motion graphics, kinetic text, charts, code explainers, and transparent RGBA overlays.
  - **Route B — External Code Framework (Remotion / Manim / Motion Canvas):** Choose when the user requests it or when the format strongly favors it (e.g., heavy 3D math geometry -> Manim; React app integration -> Remotion) *and* `env_check.py` confirms availability (or the user will render locally).
  - **Route C — AI-Native / Hybrid Pack:** Read `references/ai-hybrid-playbook.md`. Produce the verified tool plan, consistency kit, shot-chunked copy-paste prompt pack, voice/music/SFX briefs, and (when overlays are needed) a transparent code overlay project (`scaffold.py --alpha` + `render.py --composite`).

### Step 3 — Script & Beat Plan (Before Any Visuals)
- Draft the new topic's script (`recreation/narration.md`) following `blueprint.structure` (`beats[]`, `hook_type`, `retention_devices`, `ending_type`) and `blueprint.script` (`pov`, `register`, `sentence_cadence`, `formula_slots[]`, `voice_rules[]`).
- Time scene durations to the target `wpm_while_speaking` and beat proportions. Never copy sentences from the source video.
- Enforce `fingerprint.anti_style` as hard negative constraints on both code and AI prompts.

### Step 4 — Build the Recreation
- **For Code / Hybrid Overlay routes:** Read `references/code-animation-guide.md`.
  1. Scaffold directly from the universal blueprint:
     ```bash
     python scripts/scaffold.py recreation/project --blueprint blueprint/style-blueprint.json [--alpha] [--duration N]
     ```
  2. Write `content.js` (topic data) and `scenes.js` (scene templates matching `scene_types[]` and `hook_forensics_0_to_3s`).
  3. **Build one scene type first**, render stills, and inspect side-by-side against `annotated-scene-types.jpg` before coding the remaining scenes:
     ```bash
     python scripts/render.py recreation/project --lint --lint-out recreation/lint.json
     python scripts/render.py recreation/project --stills 0.5,2.0 --stills-dir recreation/stills
     ```
  4. Finish all scenes, verify zero lint errors, preview with `--preview`, then render final output:
     - Standalone code video: `python scripts/render.py recreation/project -o out/recreation.mp4 --lufs <target>`
     - Transparent overlay composited directly over footage/AI clip: `python scripts/render.py recreation/project --composite assets/footage.mp4 -o out/recreation.mp4 --lufs <target>`
     - Desktop NLE transparent overlay export: `python scripts/render.py recreation/project --alpha -o out/overlay.mov`
  5. If Playwright/Chromium is unavailable locally (`render_here: false`), still write the complete tested project and hand the user exact render commands from `RUN.md`, stating plainly that rendering did not run in this session.
- **For AI-Native / Hybrid footage slots:** Follow `references/ai-hybrid-playbook.md` (live-verified tools, pilot 3 assets on the hardest slot first, then batch-generate and assemble).

### Step 5 — Self-Verify Against Blueprint (No Source MP4 Needed)
- Read `references/verification-guide.md`.
- Run automated verification directly against `style-blueprint.json`'s `verification_targets` (automatically skips any `null` targets):
  ```bash
  python scripts/verify.py blueprint/style-blueprint.json out/recreation.mp4 \
    --lint recreation/lint.json --json recreation/verify.json
  ```
- Visually compare rendered stills against `annotated-scene-types.jpg` and `hook-0-to-3s.jpg` (checking layout zones, typography scale, anti-style compliance, and hook timing).
- Fix `FAIL` items and lint issues first—cap automated revision loops at **2 iterations**, then deliver the final artifacts with a candid verification report listing every PASS, WARN, FAIL, SKIP, and visual gap.