---
name: video-style-blueprint
description: >
  Analyze any reference video (file, clip, frames, or link) like a director, motion designer, and editor,
  and output a universal, tool-agnostic Style Blueprint Package (style-blueprint.md, style-blueprint.json,
  hook-0-to-3s.jpg, annotated-scene-types.jpg) plus a live-verified recreation playbook (AI-First routes
  followed by Non-AI Fast/Beginner and Pro/Full Control routes). Use whenever the user wants to break down,
  reverse-engineer, or extract the style, pacing, typography, color palette, motion curves, script voice,
  or production pipeline of a video.
---

# Video Style Blueprint (`video-style-blueprint`)

Extract a video's exact creative and technical DNA into a **self-contained, multi-agent-portable Blueprint Package** that any AI agent (Gemini, Claude, ChatGPT, Cursor, Windsurf, Codex) or human creator can use to recreate the style on a new topic—without ever needing the original source video again.

## Hard Boundaries

1. **Stop at the blueprint and playbook.** Never render an unsolicited MP4, never scaffold a code project, and never ask technical tool/framework questions before delivering the blueprint.
2. **Zero proprietary syntax in outputs.** Never emit custom engine tokens (`outBack:1.7`, `R.codeWindow`, `S.anim`, `V.captions`) in `style-blueprint.md` or `style-blueprint.json`. Express all motion with universal standards (`cubic-bezier(...)`, physical `spring`, `steps`, or `bounce` + duration, delay, stagger, overshoot %) and all coordinates in normalized frame percentages (`x%`, `y%`, `w%`, `h%`).
3. **Workspace-relative paths only.** Write all working evidence and final deliverables under workspace-relative directories (e.g., `./ev_source/` and `./blueprint/`). Never hardcode platform container paths or platform-specific file-presentation tools.
4. **Honest evidence tags on every claim.** Tag all substantive findings with:
   - `[M]` **Measured** — computed by script and cross-checked by a second source where possible.
   - `[O]` **Observed** — directly seen in keyframes/strips or directly heard via native multimodal audio.
   - `[I]` **Inferred** — reasoned estimate (always use `[I]` for font identification from pixels and source software guesses unless proven in metadata).
   - `[R]` **Reported** — stated by the user or explicit file metadata.
   - `[?]` **Unverified / Unknown** — cannot be determined from available evidence.
5. **Mandatory live web verification for tool recommendations.** Never name an AI tool's pricing, clip length, resolution, or feature limits from memory. Verify against official docs/pricing pages and cite the **source URL + verification date** beside every recommended tool.

---

## Workflow

Execute these steps in order. Load reference files only when needed to keep context tight.

### Step 1 — Intake & Environment Check
- Identify what the user provided: a local video file, a URL (download/inspect only if permitted and available; otherwise ask for the file or clips/frames), or extracted stills.
- Run the lean capability check:
  ```bash
  python scripts/env_check.py --out ev_source/env.json
  ```
- **Multimodal audio check:** Determine whether *you* (the running agent) have native audio perception on the provided video/audio stream.
  - If **yes**: listen directly to evaluate voice tone, delivery, music genre/instrumentation, SFX palette, and mix balance, and tag those findings `[O]` (`audio_analysis_mode: "native_multimodal"`).
  - If **no** (audio-blind): rely on `video_evidence.py` acoustic metrics + transcript/OCR captions, and tag perceptual voice/music descriptions `[I]` (`"transcript_and_metrics"` or `"metrics_only"`). Ask the user only if a critical audio trait is ambiguous.

### Step 2 — Broad Evidence Pass & Visual Inspection
- Extract baseline metrics, shot list, keyframes, contact sheets, palette, motion curve, loudness, and optional transcript:
  ```bash
  python scripts/video_evidence.py extract <VIDEO> ev_source [--subs <SUBS> | --transcribe]
  ```
- Generate the dedicated 0–3s hook strip:
  ```bash
  python scripts/video_evidence.py hook <VIDEO> blueprint/hook-0-to-3s.jpg --dur 3.0 --step 0.2
  ```
- Inspect the generated contact sheets (`ev_source/sheet_*.jpg`) and `blueprint/hook-0-to-3s.jpg` directly before making any style claims.

### Step 3 — Deep Analysis (Load References On Demand)
1. Read `references/analysis-protocol.md` and run the 8-step finding protocol:
   - **Fingerprint first** (3–7 signature moves + anti-style).
   - **Scene-type census** (cluster all keyframes into reusable scene types with back-to-front `layers[]` rated `code_exact | code_approx | external_slot`).
   - **0–3s hook forensics** (beat-by-beat table from `hook-0-to-3s.jpg`).
   - **Structure, script voice, and rhythm model** (timed beats, retention devices, formula slots, voice rules).
   - **Precision measurements** using `scripts/measure.py`:
     - `measure.py color <VIDEO> <TIME> --box W:H:X:Y` for each palette role.
     - `measure.py ocr <VIDEO> ev_source` for text sizes, positions, colors, and burned-in captions.
     - `measure.py camera <VIDEO> -o ev_source/camera.json` for global camera moves.
     - `measure.py ease <VIDEO> <START> --crop W:H:X:Y` for 3–6 representative motions.
2. **Graceful CV/OCR degradation (max-2-retry cap):**
   - If `measure.py ease` or `measure.py ocr` returns `status: "low_confidence"` or `"fallback_required"` (common on noisy, compressed, moving-camera, or decorative-font footage), adjust the crop/threshold at most **twice**.
   - If it still fails confidence thresholds, stop retrying, inspect a dense strip via `video_evidence.py motion <VIDEO> <START> --frames 12`, estimate visually, tag `[O]`, and record the fallback in `source_summary.evidence_notes`. Never stall or fudge `[M]`.
3. Identify the primary format (and secondary formats for hybrids) and read **only the matching section(s)** of `references/format-playbooks.md`.

### Step 4 — Build the Annotated Scene-Type Contact Sheet
- Select one clean representative timestamp per identified scene type (`S1`, `S2`, ...), and render the annotated contact sheet:
  ```bash
  python scripts/video_evidence.py sheet <VIDEO> blueprint/annotated-scene-types.jpg \
    --scenes "S1_Hook@0.8,S2_List@6.2,S3_Chart@14.5"
  ```
- Inspect `blueprint/annotated-scene-types.jpg` to verify every scene type is sharp, legible, and accurately labeled.

### Step 5 — Live-Verified Recreation Playbook
- Read `references/recreation-routing.md`.
- Perform **live web searches** to verify current AI tools, pricing, clip lengths, aspect ratios, resolution, and commercial rights for the video's actual format (do not force live-action or 3D into code).
- Structure the recreation guide in this **exact order**:
  1. **AI-First Recreation Routes** (format-adaptive; verified tools with source URLs and today's verification date; clear split between deterministic layers vs. generative layers).
  2. **Other Options (Non-AI / Traditional)** — explicitly split into:
     - **Fast / Beginner** (e.g., CapCut, Canva, stock libraries, ready templates)
     - **Pro / Full Control** (e.g., DaVinci Resolve, Premiere/After Effects, Blender, real camera/lighting/mic rigs)
     with realistic **time, cost, and skill tradeoffs**.

### Step 6 — Write & Self-Audit the Blueprint Package
- Read `references/blueprint-schema.md` and write:
  1. `blueprint/style-blueprint.json` (valid JSON matching schema `1.0.0`, including `structure`, `script`, `visual_style`, `scene_types[].layers[]`, universal `curve` objects, ranked `font_candidates[]`, structured `audio.sfx.cues[]`, and nullable format-dependent `verification_targets`).
  2. `blueprint/style-blueprint.md` (human- and agent-readable blueprint + recreation playbook).
- **Blind-rebuild self-audit:** Re-read `style-blueprint.md` and `style-blueprint.json` as if you had never seen the video. Verify:
  - Zero proprietary engine tokens anywhere.
  - Every `verification_targets` field not applicable to this format is explicitly `null`.
  - Every key number is tagged (`[M]`/`[O]`/`[I]`/`[R]`/`[?]`) and cross-checked.
  - All 4 artifacts exist in `./blueprint/`: `style-blueprint.md`, `style-blueprint.json`, `annotated-scene-types.jpg`, `hook-0-to-3s.jpg`.
- Present a crisp summary of the video's fingerprint, key specs, recreation routes, and paths to the Blueprint Package—then stop.