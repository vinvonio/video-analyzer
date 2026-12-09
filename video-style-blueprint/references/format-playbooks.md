---

### 4. `video-style-blueprint/references/format-playbooks.md`

```markdown
# Format Playbooks (13 Formats — Format-Adaptive Routing)

After viewing the contact sheets, identify the primary format (and secondary formats for hybrids) and read **only the matching section(s)**.
Unlike code-first dogma, **match the primary route to the format**: keep deterministic elements (readable text, exact hex colors, charts, captions, timing) in code or editor overlays, while routing photoreal, live-action, talking-head, cinematic, or complex 3D layers to their natural production method (AI-native/hybrid, real capture, or 3D/NLE tools).

## Contents
1. Talking head, vlog, interview, podcast clip
2. Live-action cinematic, documentary, commercial, b-roll montage
3. 2D animation (flat vector, cut-out, frame-by-frame, whiteboard, stick figure, motion comic)
4. 3D animation and CGI
5. Motion graphics, kinetic typography, infographic, data visualization
6. Code animation and technical or math explainers
7. Screencast, software tutorial, product demo
8. Slideshow narration, faceless stock-footage, listicle, compilation
9. Short-form vertical video
10. AI-generated and AI-assisted video, virtual presenters
11. Gaming, reaction and commentary
12. Lyric video, music video, audio visualizer
13. Other (stop motion, time-lapse, hybrids)

---

## 1. Talking Head, Vlog, Interview, Podcast Clip
**Recognize:** Person speaks to camera or guest; real rooms or studio sets.
**Also capture:** Shot size (MCU/close-up), headroom, eye line, lens feel (shallow DOF vs. wide), camera count/angles, lighting setup (key side, fill, rim/practicals, color temperature), set dressing, wardrobe palette, eye contact vs. off-camera, gesture energy, jump-cut density (pause removal), punch-in zoom cadence, lower thirds & caption style, b-roll insert rules, audio chain (lav/shotgun/XLR, room dryness). Describe people generically (role, attire, demeanor); never identify real individuals.
**Typical pitfalls:** Describing the person instead of the filming/editing grammar; missing tight pause-removal jump cuts that drive the rhythm.
**Format-Adaptive Routing:**
- **Primary route:** `hybrid_ai_plus_code_overlays` or `editor_or_live_production`.
- **Deterministic layers (`code_exact` / editor):** Word-by-word captions, lower thirds, progress bar, punch-in zoom timing, keyword callouts, b-roll frames.
- **External layers (`external_slot`):** Real camera shoot (best authenticity) or verified AI presenter/avatar tool (check consent & platform disclosure rules); AI or stock b-roll inserts.
- **Non-AI:** *Fast/Beginner:* Smartphone + clip-on mic + CapCut auto-captions/jump-cut removal. *Pro:* Mirrorless 35–50mm f/1.8 + softbox key + XLR dynamic mic + DaVinci Resolve/Premiere.

## 2. Live-Action Cinematic, Documentary, Commercial, B-Roll Montage
**Recognize:** Composed shots, deliberate lighting, camera movement, layered sound design, often no on-camera speaker.
**Also capture:** Shot-size mix (wide, medium, close, insert), camera movement vocabulary (gimbal glide, drone, slider, handheld, locked-off), focal length feel, aspect (e.g., 2.39:1 bars), measurable color grade (black lift, saturation, shadow/highlight tint), grain, speed ramps & slow-motion share, match cuts, music-driven cut points, foley/ambience/riser layers, shot-list logic ("establishing wide -> detail insert -> human -> reveal").
**Typical pitfalls:** Calling every graded look "cinematic" without measuring black level, saturation, and shadow/highlight tint.
**Format-Adaptive Routing:**
- **Primary route:** `ai_native` (for AI-generated cinematic b-roll) or `editor_or_live_production` (for filmed/stock); `hybrid_ai_plus_code_overlays` when titles/grade overlays are layered over clips.
- **Deterministic layers:** Title cards, letterbox bars, clean lower thirds, timing/cut structure.
- **External layers:** Filmed footage, stock cinema clips, or verified image-to-video / text-to-video shots chunked to verified clip limits with a locked `style_prefix` and reference stills.
- **Non-AI:** *Fast/Beginner:* Curated stock (Artgrid/Storyblocks/Pexels) + CapCut LUTs. *Pro:* Real shoot (gimbal/ND filters/LOG profile) + DaVinci Resolve color grading & Fairlight sound design.

## 3. 2D Animation (Flat Vector, Cut-Out, Frame-by-Frame, Whiteboard, Stick Figure, Motion Comic)
**Recognize & subtype:** Flat vector geometric explainer; puppet/cut-out rig with pivoting limbs; hand-drawn frame-by-frame; anime-style limited animation; whiteboard doodle with draw-on strokes; stick-figure minimalist; motion comic (panned stills); paper-cut collage.
**Also capture:** Character construction (head-to-body ratio, eye style, outline vs. outline-free, joint pivots), shading model (flat, 2-tone cel, gradient, textured), line quality (uniform vector vs. variable brush wobble), animation principles (squash/stretch, anticipation, overshoot, holds), frame-rate feel (smooth 24/30fps vs. on-twos 12fps), lip-sync style (none, flap mouth, phoneme), scene-library reuse, whiteboard draw-on speed and hand visibility.
**Typical pitfalls:** Summarizing story plot instead of drawing/construction rules; missing heavy scene/pose reuse.
**Format-Adaptive Routing:**
- **Primary route:** `code_animation` for flat vector, whiteboard draw-on, geometric cut-out, and stick figure; `hybrid_ai_plus_code_overlays` for painterly, motion-comic, or illustrated character-sheet styles (AI-generated art + code cut-out/parallax animation).
- **Non-AI:** *Fast/Beginner:* Canva / Vyond / VideoScribe templates. *Pro:* After Effects + Duik/RubberHose, Moho, Toon Boom Harmony, or Procreate Dreams / Blender Grease Pencil.

## 4. 3D Animation and CGI
**Recognize:** Rendered 3D depth, lighting, and virtual camera (stylized toon, low-poly, isometric diorama, realistic product viz, abstract 3D loops, 2.5D parallax).
**Also capture:** Modeling style (low-poly, bevelled/clay, photoreal CAD), materials (matte, glossy, glass, subsurface), lighting (3-point studio, HDRI, directional soft shadow), render traits (ambient occlusion, DOF, bloom, motion blur, toon outline), camera path (orbit, dolly, focal length), backdrop (infinite cove vs. environment), procedural vs. physics motion.
**Format-Adaptive Routing:**
- **Primary route:** `ai_native` / `hybrid_ai_plus_code_overlays` (AI 3D-asset or image-to-video hero shots + deterministic UI/text overlays) OR `editor_or_live_production` (Blender/Cinema 4D for exact CAD/product accuracy). Code CSS-3D / WebGL (`code_approx`) only fits stylized 2.5D/isometric or simple abstract loops.
- **Non-AI:** *Fast/Beginner:* Spline / Canva 3D assets / stock 3D loops. *Pro:* Blender (Cycles/Eevee + Python automation), Cinema 4D + Redshift/Octane, Unreal Engine.

## 5. Motion Graphics, Kinetic Typography, Infographic, Data Visualization
**Recognize:** Shapes, icons, text, and charts animate cleanly without live footage or characters.
**Also capture:** Grid/margin system (`%` coordinates), icon style (line/filled/duotone, stroke width `%h`), chart conventions (axes, bar radii, label placement, highlight technique, count-up numbers), word/line text choreography, shape morphs, stagger intervals, beat sync to music, strict color roles.
**Typical pitfalls:** Saying "clean and modern" instead of giving exact margins, type scale `%h`, and universal easing curves.
**Format-Adaptive Routing:**
- **Primary route:** `code_animation` (sweet spot—near-pixel deterministic match in HTML/CSS/SVG/Canvas, Remotion, or Motion Canvas).
- **Non-AI:** *Fast/Beginner:* Canva, CapCut templates, Keynote/PowerPoint Magic Move. *Pro:* Adobe After Effects (data-driven MOGRTs), Cavalry, Rive.

## 6. Code Animation and Technical / Math Explainers
**Recognize:** Code blocks, terminals, diagrams, equations, or data structures animated on a clean canvas.
**Also capture (code):** Editor chrome (shown/hidden, window controls, tabs, line numbers), measured syntax hexes (`bg`, `text`, `keyword`, `string`, `number`, `comment`, `function`), monospace cues and size `%h`, line count/padding/radius, reveal method (typewriter CPS, line-by-line, token morph), focus direction (dimming inactive lines, highlight box, zoom, callout arrows), terminal/output layout, keystroke SFX.
**Also capture (math/algorithms):** Stroke widths, fill opacity, semantic color-coding per variable, construction order (axes -> curves -> labels), LaTeX/MathML equation styling, node/edge/pointer state highlights, thinking pauses.
**Typical pitfalls:** Reading the code logic instead of capturing presentation rules; missing focus-dimming choreography; guessing syntax theme names instead of measuring hexes.
**Format-Adaptive Routing:**
- **Primary route:** `code_animation` (built-in HTML/SVG engine, Manim for math/geometry, Remotion or Motion Canvas for complex token-morphing code explainers).
- **Non-AI:** *Fast/Beginner:* Screen recording + Screen Studio / Keynote Magic Move / Carbon+CapCut. *Pro:* After Effects + Shiki/code plugins, or native Manim/Motion Canvas code.

## 7. Screencast, Software Tutorial, Product Demo
**Recognize:** Real software UI recorded with cursor and clicks visible.
**Also capture:** UI zoom/scaling for legibility, cursor styling (size, click ripples, smoothing), auto-zoom/pan behavior, window framing (gradient/wallpaper backdrop, shadow, corner radius), callouts (boxes, arrows, step badges, PII blur), speed-ups on wait states, facecam bubble geometry (`x%`, `y%`, shape, size).
**Typical pitfalls:** Ignoring backdrop framing and auto-zoom easing, which carry most of the polished feel.
**Format-Adaptive Routing:**
- **Primary route:** `hybrid_ai_plus_code_overlays` or `editor_or_live_production` (real screen capture is required for authentic product UI; code or editor overlays add callouts, step badges, captions, and intros; HTML mock UIs fit generic concept demos).
- **Non-AI:** *Fast/Beginner:* Screen Studio / FocuSee / Loom + CapCut. *Pro:* OBS Studio + DaVinci Resolve / After Effects custom callouts.

## 8. Slideshow Narration, Faceless Stock-Footage, Listicle, Compilation
**Recognize:** Still images, stock clips, or slides under voiceover.
**Also capture:** Visual source type (stock, AI stills, screenshots, memes), word-to-visual matching logic (literal vs. metaphorical), image treatment (Ken Burns zoom speed/direction, color tint, vignette), slide/ranking template (number badges, source attribution), transitions, clip duration rule (fixed vs. beat-matched).
**Typical pitfalls:** Listing clip subjects instead of capturing the repeating template and treatment rules.
**Format-Adaptive Routing:**
- **Primary route:** `hybrid_ai_plus_code_overlays` (verified AI image/video generation for slots with locked `style_prefix` + deterministic code or editor template for Ken Burns, badges, captions, transitions, and voice/music mix).
- **Non-AI:** *Fast/Beginner:* Stock library (Pexels/Storyblocks) + Canva/CapCut + voice recording. *Pro:* Premiere/Resolve template timelines + curated stock + studio VO.

## 9. Short-Form Vertical Video (Reels / Shorts / TikTok)
**Recognize:** 9:16 vertical, typically under 90s, immediate 0–2s hook, heavy kinetic captions.
**Also capture:** Platform UI safe zones (top header, bottom caption/description bar, right action column), 0–2s hook pattern, caption architecture (words per chunk, `y%` placement, active-word color/scale pop, stroke/shadow), cut cadence (often <2s), loop-seamless ending, pattern interrupts, sticker/emoji pops, green-screen/reaction framing.
**Typical pitfalls:** Judging vertical cut cadence against 16:9 standards; ignoring right/bottom platform UI obstruction zones.
**Format-Adaptive Routing:**
- **Primary route:** Depends on background layer—`code_animation` for faceless kinetic/infographic reels; `hybrid_ai_plus_code_overlays` for talking-head or AI b-roll reels (keep captions, progress bar, and hook cards deterministic).
- **Non-AI:** *Fast/Beginner:* CapCut Mobile/Desktop (auto-captions, trend pacing). *Pro:* Premiere/Resolve vertical timeline + custom MOGRTs.

## 10. AI-Generated & AI-Assisted Video, Virtual Presenters
**Recognize:** Short stitched clips (3–10s), subtle texture boiling or detail drift across cuts, stylized hyper-consistent painterly/cinematic look, or avatar presenter with tight lip-sync and restrained body motion.
**Also capture:** Individual clip length, cut-boundary rhythm, subject consistency method (reference sheets, start/end frames), promptable camera moves (slow push-in, orbit), grade/lighting keywords, audio separation (TTS + generated music), avatar framing.
**Format-Adaptive Routing:**
- **Primary route:** `ai_native` (matching tool class, chunked to verified clip limits, consistency reference sheet, hard cuts at clip boundaries) + deterministic overlays for text/captions/branding so text never garbles. Always flag platform AI-disclosure rules.
- **Non-AI:** *Fast/Beginner:* Stock montage + real voiceover in CapCut. *Pro:* Traditional live-action/3D/2D production (dramatically higher cost/time—state tradeoff candidly).

## 11. Gaming, Reaction & Commentary
**Recognize:** Gameplay or source video combined with commentator overlay.
**Also capture:** Layout geometry (facecam `x%`/`y%`/`w%`/`h%`, border/frame style, gameplay crop), commentary energy & humor cadence, highlight cut density, zoom punches, meme cutaways, alert/counter/chat overlays, game-audio vs. mic mix balance. Never reproduce third-party copyrighted gameplay/assets—replicate only the layout and editing grammar.
**Format-Adaptive Routing:**
- **Primary route:** `editor_or_live_production` or `hybrid_ai_plus_code_overlays` (authentic gameplay/commentator capture + deterministic overlay templates for frames, alerts, captions, stat counters).
- **Non-AI:** *Fast/Beginner:* OBS capture + CapCut edits. *Pro:* Multi-track OBS recording + Premiere/Resolve with custom reaction macros & audio ducking.

## 12. Lyric Video, Music Video, Audio Visualizer
**Recognize:** Music is the primary track driving all visual timing.
**Also capture:** Lyric sync granularity (line vs. word vs. karaoke fill), typography motion, backdrop style (loop, footage, shader), visualizer geometry (bars, waveform, radial, particles), frequency band driving reactivity (sub-bass vs. vocals/highs), measure/downbeat cut alignment, palette shifts by song section.
**Format-Adaptive Routing:**
- **Primary route:** `code_animation` for lyric videos and audio-reactive visualizers (deterministic frame-synced audio envelope + typography/canvas); `hybrid_ai_plus_code_overlays` or `ai_native` when paired with generated/filmed narrative backdrops.
- **Non-AI:** *Fast/Beginner:* CapCut lyric templates / Vizzy / Canva. *Pro:* After Effects (Audio Spectrum / Sound Keys) or TouchDesigner / Blender audio drivers.

## 13. Other (Stop Motion, Time-Lapse, Hybrids)
- **Stop motion / claymation:** Measure effective frame rate (often 8–12 fps -> `frame_rate_feel: "on_threes_8fps"` or `"on_twos_12fps"`), handmade texture, lighting flicker, micro-jitter. Route: real stop-motion shoot (`editor_or_live_production`) or AI clay-style stills animated on twos (`hybrid_ai_plus_code_overlays`).
- **Time-lapse / hyperlapse:** Capture interval feel, exposure ramp, camera path. Route: real capture or verified AI video for stylized stand-ins.
- **Hybrids:** Split timeline into format segments, assign each scene type its own `recreation_suitability` and `layers[]`, and document exact transition cues between formats (e.g., talking head -> full-screen animated chart on chapter transitions).