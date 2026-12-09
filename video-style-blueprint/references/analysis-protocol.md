---

### 2. `video-style-blueprint/references/analysis-protocol.md`

```markdown
# Analysis Protocol: Extracting a Video's Style

Use this protocol during Step 3 of `SKILL.md`. The goal is a style specification precise enough that **any** downstream agent or human creator can recreate the video's look, rhythm, voice, and motion on a new topic without ever seeing the source video again.

---

## 1. The 8-Step Finding Protocol

1. **Fingerprint first.** After reviewing the contact sheets, name the **3 to 7 defining signatures**—the traits that, if removed, make the video unrecognizable (e.g., a 0.3s pop with 8% overshoot, a single accent hex reserved solely for numbers, hard black beats between chapters, tight breath-trimmed jump cuts). Replication effort prioritizes signature moves first.
2. **Scene-type census.** Cluster every keyframe into reusable **scene types** (title hook, talking head, bullet list, chart, code window, b-roll montage, outro, etc.). Record each type's runtime share (%), occurrence count, average duration, layout zones in `%` coordinates, and back-to-front layer stack.
3. **Layer stack per scene type (back to front).** Break each scene type into ordered layers:
   `background` -> `subject` / `footage` -> `graphic` -> `text` -> `overlay` (grain, vignette, glow, progress bar).
   Classify every layer with a `route_class`:
   - `code_exact` — deterministic geometry, flat color, gradients, typography, captions, charts, diagrams, code blocks, equations, lower thirds, UI mockups, transitions, easing, camera drift, progress bars, subtle grain/vignette.
   - `code_approx` — stylized approximations code can mimic with a visible gap (hand-drawn texture, soft atmosphere, simple CSS/isometric 2.5D, light leaks).
   - `external_slot` — photoreal people/faces, live-action footage, complex 3D/CGI, painterly/organic illustration, human/TTS voice, original music beds.
4. **Measure with double-source verification.** Prefer measurements over eye estimates. Cross-check key numbers from two independent sources before tagging `[M]`:
   - Shot length: `video_evidence.py extract` scene detection **and** visual contact-sheet count (reconcile if fades or static slides fooled scene detection).
   - Easing & duration: `measure.py ease` **and** visual confirmation on a `video_evidence.py motion` frame strip.
   - Colors: `video_evidence.py` dominant palette **and** `measure.py color --box` on a flat interior region.
5. **Hook forensics (0.0s to 3.0s).** Inspect `blueprint/hook-0-to-3s.jpg` (sampled every 0.1–0.2s). Record exact visual state at `0.0s`, time of first motion, first spoken word, first text on screen, first cut, and the viewer promise.
6. **Rhythm model.** Correlate visual events with audio: do text pops lead stressed words by ~0.05s? Do cuts land on sentence endings, musical downbeats, or mid-sentence pattern interrupts? Cross-reference OCR timestamps, transcript, and audio energy curves.
7. **Anti-style & production tells.** Explicitly list what the video **never** does (no drop shadows, no background music, no camera shake, no emoji, max 2 weights). Record production tells (pixel-crisp repeated easings -> code/template; optical DOF & motion blur -> real camera/3D renderer; morphing textures or periodic lighting resets -> generative AI video).
8. **Blind-rebuild test.** Re-read the completed blueprint without looking at the frames. Could another agent rebuild each scene type's layout, palette, typography, script tone, and timing within a few percent? If any number is missing, go measure it.

---

## 2. Measurement Tool Matrix & Graceful Degradation

| Target Measurement | Tool Command | Fallback & Degradation Rule |
|---|---|---|
| Resolution, aspect, fps, shots, palette, motion curve, loudness, silence, tempo, speech stats | `python scripts/video_evidence.py extract <VIDEO> ev_source` | Always run first. If `--transcribe` unavailable, use `--subs` or OCR captions. |
| 0–3s hook frame strip | `python scripts/video_evidence.py hook <VIDEO> blueprint/hook-0-to-3s.jpg` | Required for every analysis. |
| Annotated scene-type contact sheet | `python scripts/video_evidence.py sheet <VIDEO> blueprint/annotated-scene-types.jpg --scenes ...` | Required for every analysis. |
| On-screen text timeline, `x%`/`y%`, `box_h%`, fg/bg hex | `python scripts/measure.py ocr <VIDEO> ev_source` | **Max 2 retries** (adjust `--psm`, `--fps`, `--min-conf`). If `status != "ok"` or stylized/noisy text fails OCR, crop frames via `video_evidence.py frame --crop` and read visually (`[O]`). |
| Exact hex of a flat region | `python scripts/measure.py color <VIDEO> <TIME> --box W:H:X:Y` | H.264/BT.709 video stays within ~±4 levels on flat interiors; avoid antialiased edges. |
| Universal easing curve (`cubic-bezier`/`spring`/`steps`/`bounce`), duration, delay, overshoot | `python scripts/measure.py ease <VIDEO> <START> --crop W:H:X:Y` | Crop tightly around **one** moving element on a stable background. **Max 2 retries** (refine `--crop`, `START`, or `--mode`). If moving camera/noise causes `low_confidence` or `fallback_required`, inspect `video_evidence.py motion <VIDEO> <START> --frames 12` and estimate visually (`[O]`). |
| Global camera move (static, push-in, pan, tilt, shake) | `python scripts/measure.py camera <VIDEO> -o ev_source/camera.json` | Dissolves or full-frame motion return `unmeasured`; confirm visually from strips (`[O]`). |
| Close-up inspection of letterforms, strokes, icons, UI | `python scripts/video_evidence.py frame <VIDEO> <TIME> --crop W:H:X:Y` | Essential for font cues and shape-language measurement. |
| Consecutive-frame motion strip | `python scripts/video_evidence.py motion <VIDEO> <START> --frames 12` | Even spacing = linear; large early gaps -> small = ease-out; passes target then returns = overshoot/spring; identical pairs = on twos (12fps). |

---

## 3. Multimodal Audio Inspection Protocol

Do **not** assume audio blindness. Check your active runtime capabilities first:
- **Path A — Native multimodal audio available (`native_multimodal`):** Listen directly to the video/audio track. Describe voice timbre, prosody, pacing variations, room acoustics/mic proximity, music genre/instrumentation, ducking behavior, and exact SFX hits. Tag these direct perceptual observations **`[O]`** and combine them with `[M]` acoustic metrics (LUFS, LRA, true peak, silence %, rough BPM).
- **Path B — Audio-blind runtime (`transcript_and_metrics` or `metrics_only`):** Rely strictly on `loudness`, `silence`, `audio_features`, and `speech` metrics (`[M]`) plus transcript/OCR text (`[O]`/`[M]`). Tag any inferred vocal timbre, music genre, or SFX characterization **`[I]`** and note in `source_summary.evidence_notes` that audio was not directly heard.
- **Path C — No audio stream (`silent`):** Mark `audio.has_audio = false`, set audio `verification_targets` to `null`, and note silent delivery.

---

## 4. The 18 Analysis Layers (A–R)

### A. Format & Identity
Capture primary format (mapped to `format-playbooks.md`), secondary formats in hybrids, viewer promise ("learn X in 60s", "feel awe"), target platform, host presence (on-camera person, character, faceless), and series conventions. Synthesize into a one-sentence recipe.

### B. Structure & Pacing
Map every structural beat with `start_pct`, `end_pct`, `role` (`hook`, `setup`, `escalation`, `example`, `climax`, `recap`, `cta`), and `technique`. Record `hook_type`, `retention_devices[]` (open loops, teasers, escalating stakes, pattern interrupts, running gags), and `ending_type`. Cross-check pacing curves (`cuts_per_tenth`, `motion_curve_by_tenth`, `energy_curve_db_by_tenth`, `wpm_curve_per_30s`).

### C. Script & Narration
Capture `pov` (second-person "you", first-person plural, detached third-person), `register` (casual, analytical, hyped, deadpan), `humor_style`, `sentence_cadence` (short punches vs. rolling builds, rhetorical question rate), `formula_slots[]` (e.g., `[bold claim] -> [1-line stake] -> [analogy] -> [example] -> [twist] -> [recap]`), `voice_rules[]` (8–15 actionable writing rules), and `signature_phrases[]`. Include 3–5 **original** sample lines on a completely different topic demonstrating the voice—never copy the source's lines verbatim as templates.

### D. Voice & Vocal Delivery
Specify human vs. synthetic cues (never guess a TTS vendor unless reported), `wpm_while_speaking`, pitch/energy arc, emphasis habits (pause before keyword, volume lift, vocal fry), mic/room acoustics (dry booth, lav, room reverb), and vocal processing. Tag `[O]` if natively heard, `[I]` if inferred from metrics/transcript, `[R]` if user-reported.

### E. Visual Look & Prompt DNA
Capture both **exact measurable values** and **universal prompt vocabulary**:
- **Palette roles** with hex (`bg`, `surface`, `fg`, `muted`, `accent`, `accent2`, optional `warn`/`danger`), brightness, saturation, and `code_syntax_colors` when code appears.
- **Visual style (`visual_style`):**
  - `medium` (e.g., flat vector 2D, 35mm live-action, 3D clay render, paper cut-out, screencast).
  - `lighting` (soft overcast, hard side key + rim, neon practicals, flat even graphic light).
  - `lens_and_dof` (24mm wide, 85mm shallow DOF, orthographic 2D, locked tripod).
  - `color_grade` (lifted matte blacks, teal-orange split, high-key pastel, monochrome + 1 accent).
  - `texture_and_finish` (subtle 4% paper grain, heavy 16mm grain, bloom, vignette, razor-clean digital).
  - `prompt_dna`: reusable `style_prefix` (properties only—never artist or franchise names) and `negative_prompts[]` derived from the anti-style.

### F. Motion & Animation
Measure 3–6 representative animations (entrance, emphasis, exit, transition, camera move, ambient loop). Express every curve using universal standards:
- `cubic-bezier`: `[x1, y1, x2, y2]` + `css: "cubic-bezier(...)"` + `overshoot_pct` (covers standard eases and single-overshoot back curves where `y2 > 1`).
- `spring`: physical `stiffness`, `damping`, `mass`, `overshoot_pct`, `settling_s`, plus `cubic_bezier_approx`.
- `steps`: `count`, `jump_term` (`end | start | both | none`) for frame-quantized or on-twos motion.
- `bounce`: `bounces`, `bounciness`, plus `cubic_bezier_approx` for hard bounce settles.
Also record `frame_rate_feel` (`smooth_native | on_twos_12fps | on_threes_8fps | stop_motion`), typical `delay_s`, `stagger_s`, ambient/idle motion, camera behavior, and scene transitions.

### G. Typography & On-Screen Text
Measure every text role (`display`, `body`, `caption`, `mono`, `label`) via OCR or visual crop: `size_pct_h` (font size ≈ OCR `box_h_pct / 0.85..0.98`), weight, case, line height, letter spacing, color role, stroke/shadow/box treatment, position (`x%`, `y%`), and animation.
- **Epistemic rule:** Font identification from pixels is unreliable. Always provide **2–3 ranked `font_candidates[]`** plus **`distinguishing_cues`** (e.g., "single-story 'a', flat apex on 'A', open aperture on 'e'"), and set `evidence: "I"` unless proven by metadata or source files (`"R"`/`"M"`).

### H. Editing Rhythm
Record `shot_count`, `avg_shot_s`, `median_shot_s`, `cuts_per_min`, `cuts_in_first_15s`, `cuts_per_tenth`, `motion_median_change`, and `motion_static_share_pct`. State explicit cut triggers (sentence boundary, beat, pause removal jump cuts, punch-in zooms, J/L-cuts, pattern-interrupt interval).

### I. Sound Design & Music
Capture `integrated_lufs`, `loudness_range_lu`, `true_peak_dbfs`, `silence_share_pct`, `tempo_bpm` (trust only if `tempo_confidence >= 0.25`), music genre/mood/ducking/relative dB level, and a structured `sfx.cues[]` list: `{ "trigger", "sound", "offset_s" }`.

### J. Technical Delivery
Record resolution, aspect ratio, fps (note VFR if suspected), codec, bitrate, HDR/SDR color transfer, letterboxing/content box, and platform UI safe zones (`safe_area_pct`).

### K. Likely Source Pipeline
List ranked hypotheses for how the source was produced (with observed tells and metadata tags, noting encoder strings reflect export software, not necessarily authoring tools). Always tag `[I]` unless confirmed. Keep this separate from the recommended recreation routes.

### L. Constants vs. Variables
If analyzing multiple videos from one creator/series, separate permanent style DNA from per-video topic variables. If analyzing a **single video**, explicitly note that series-constant claims are hypotheses.

### M. Anti-Style
List 4–10 explicit prohibitions (what the video avoids). Downstream agents use this list as negative prompts and visual guardrails.

### N. Scene Templates & Layout Zones
For every scene type from the census, specify normalized `%` layout zones (`role`, `x_pct`, `y_pct`, `w_pct`, `h_pct`, `align`), ordered `layers[]`, entrance/exit choreography, and duration range.

### O. Shape, Illustration & Asset Construction
Measure and record `shape_language`: `corner_radius_pct_h`, `stroke_width_pct_h`, `shadow_style`, `tones_per_object`, outline rules, icon line weight, and character proportions (e.g., head-to-body ratio, eye style, joint pivots) if characters appear.

### P. Hook Forensics (0–3s)
Record a crisp 3–6 beat timeline for seconds `0.0–3.0` (`t_s`, visual/audio event, evidence tag) plus `first_visual_change_s` and `hook_pattern`.

### Q. Format-Adaptive Layer Triage
Rate every layer in `scene_types[].layers[]` as `code_exact`, `code_approx`, or `external_slot`, then determine the scene-level `recreation_suitability` (`code | ai_video | hybrid | live_or_editor`) and overall `recommended_routes.primary_route`. Never force photoreal/live-action/3D footage into code; keep deterministic elements (text, exact hex, charts, captions, timing) in code or editor overlays.

### R. Generative-Video Tells (Only If Source Is AI-Made)
If the source shows AI generation tells (texture boiling, morphing text, drifting hands/faces, periodic lighting resets every 3–10s), measure the clip length, cut-boundary pattern, subject consistency strategy, and which tells to avoid during recreation.