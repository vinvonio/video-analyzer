# Recreation Playbook & Live Tool Verification Rules

Use this reference in Step 5 of `SKILL.md` to write Section 9 (**Recreation Playbook**) of `style-blueprint.md` and populate `recommended_routes` in `style-blueprint.json`.

---

## 1. Mandatory Output Order

Always structure Section 9 of `style-blueprint.md` in this **exact two-part hierarchy**:

### Part 1: AI-First Recreation Routes
Recommend the route that actually fits the analyzed video's format (never force live-action/cinematic/3D into a custom JS canvas as the spine). Clearly separate:
- **Deterministic layers** (readable text, exact hex colors, charts, captions, timing, easing, layout) -> built in code (HTML/CSS/SVG, Remotion, Manim, Motion Canvas) or precision editor templates so text never misspells and timing stays exact.
- **Generative layers** (photoreal scenes, b-roll, painterly art, characters, voice, music) -> built with live-verified AI tools driven by `visual_style.prompt_dna`, `audio`, and `script` from the blueprint.
- Include: recommended primary stack, one lower-cost/simpler AI fallback if relevant, exact workflow steps in plain language, estimated cost/time, and key fidelity risks.

### Part 2: Other Options (Non-AI / Traditional)
Always split into **two explicit tiers** with realistic **time, cost, and skill tradeoffs**:

1. **Fast / Beginner**
   - Accessible consumer tools (e.g., CapCut, Canva, Keynote/PowerPoint, Screen Studio, Loom, curated stock footage/music, smartphone + clip-on mic).
   - State honestly what matches easily and what gets approximated (e.g., preset easings instead of exact bezier curves).
   - Give realistic estimates: setup time, per-video production time, approximate software/stock cost, skill level (`Beginner`).
2. **Pro / Full Control**
   - Industry production tools and physical capture rigs matched to the format (e.g., DaVinci Resolve, Premiere Pro + After Effects, Blender/Cinema 4D, Toon Boom/Moho, mirrorless camera + 3-point lighting + XLR mic).
   - State why a pro chooses it (pixel-level control, authentic performance, zero AI artifacts, full copyright clarity).
   - Give realistic estimates: learning curve/skill level (`Intermediate` / `Advanced`), per-video production time, software/gear cost.

---

## 2. Format-to-Primary-Route Matrix

| Dominant Video Format | Default AI-First Primary Route | Why |
|---|---|---|
| Motion graphics, kinetic typography, infographics, charts, code/math explainers, flat 2D vector, audio visualizers | **`code_animation`** (LLM-written code via HTML/SVG engine, Remotion, Manim, or Motion Canvas + AI TTS/music if needed) | Deterministic hex, crisp text, exact universal easing curves, instant topic swaps, near-zero per-render cost. |
| Talking head + heavy captions/callouts, screencasts, faceless slideshows, illustrated 2D cut-outs, vertical reels with footage | **`hybrid_ai_plus_code_overlays`** (AI stills/clips/avatar or real recording for footage slots + deterministic code or editor overlays for captions/HUD/charts) | Combines visual richness with exact typography, branding, and timing. |
| AI-native video, cinematic b-roll montages, stylized 3D/CGI without CAD precision | **`ai_native`** (verified image-to-video / text-to-video with reference consistency kit + editor/code finishing for titles & grade) | Matches the visual medium natively; chunk shots to verified clip limits. |
| Authentic live-action documentary, real software product demos, gaming/commentary, precision CAD 3D | **`editor_or_live_production`** (real capture + AI helpers for transcription, captions, voice cleanup, or b-roll fills) | Real footage or exact product UI cannot be faked convincingly by generative video. |

---

## 3. Mandatory Live Web Verification Protocol

AI video, image, voice, and music tools change pricing, clip limits, and capabilities monthly. **Never state a tool's price, clip length, resolution, aspect ratio, or commercial terms from memory.**

For every AI tool category you recommend in Part 1:
1. **Run a live web search** (e.g., `<category> official pricing limits <current year>`).
2. **Inspect at least one official source** (official docs, pricing page, or terms of service) for each tool you recommend. Treat third-party blog comparisons as directional only—never cite them as authoritative specs.
3. **Record these verified fields next to every recommended tool:**
   - What role/slot it fills
   - Current key limits (max clip duration, resolution, aspect ratios, reference-image/consistency controls)
   - Commercial rights / watermark / free-vs-paid pricing snapshot
   - **Source URL** + **`verified on YYYY-MM-DD`** (today's date)
4. **Conflict / uncertainty handling:** If official docs omit a limit or conflict with reports, mark that specific claim `[?]` (unverified) and recommend a 3-asset pilot before committing to a full batch.
5. **Offline / no-search fallback:** If web search is unavailable in the current environment, **do not invent or recall product names/limits**. State clearly that live verification could not run, and provide capability categories + concrete selection criteria (e.g., "choose an image-to-video tool supporting 9:16 output, ≥5s clips, and start-frame conditioning") so the user or downstream agent can verify when online.

---

## 4. Rights, Ethics & Platform Disclosure Guardrails

Always include brief, practical guardrails when relevant to the format:
- **Originality:** Recreate the *style mechanics* (palette, pacing, layout, motion, voice cadence)—never copy the source creator's script, logo, characters, or use source frames as image-to-image prompts to reproduce copyrighted art/likenesses.
- **Voice & likeness:** Never clone a real person's voice or face without explicit consent; use licensed stock voices, original recordings, or consented avatars.
- **Music & stock licensing:** Never rip the source video's music track; note commercial licensing requirements for generated or stock audio.
- **AI disclosure:** Flag that YouTube, TikTok, Instagram, and ad platforms maintain active disclosure policies for realistic altered/AI-generated people and scenes—advise checking current platform rules before publishing.