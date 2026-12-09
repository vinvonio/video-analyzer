# Format-Adaptive Route Selection

Choose the recreation route from the blueprint's `source_summary.format_category`, `scene_types[].layers[]`, `recommended_routes.primary_route`, and the user's constraints (budget, assets on hand, local environment from `env_check.py`).

## 1. The Layer Ownership Rule

**Deterministic precision belongs in code or editor overlays; photorealism, organic texture, and human performance belong in capture or AI generation.**

| Layer Kind (`layers[].route_class`) | Owned By | Why |
|---|---|---|
| `code_exact` (text, captions, charts, diagrams, code windows, exact hex backdrops, lower thirds, progress bars, exact timing/easing) | Code renderer (`engine.js` / Remotion / Manim) or precision NLE templates | Generative video models misspell text, drift hex colors, and cannot obey exact `cubic-bezier` or `spring` timings. |
| `code_approx` (subtle film grain, vignette, soft glow, simple 2.5D/isometric, particle atmosphere) | Code renderer when stylized look is acceptable; AI/NLE when optical realism is critical | State any fidelity gap honestly up front. |
| `external_slot` (real speakers/faces, live-action footage, complex 3D/CGI, painterly/organic illustration, human/TTS voice, music) | User's real recording, licensed stock, or live-verified AI generation tools | Code cannot draw photoreal humans or complex lighting convincingly; never fake these with crude CSS boxes. |

---

## 2. Primary Route Decision Matrix

| Blueprint Format / Dominant Layers | Primary Route | Secondary / Upgrade Option |
|---|---|---|
| Motion graphics, kinetic typography, infographics, data charts, flat 2D vector, audio visualizers | **Route A: Built-in Code Engine (`engine.js`)** — zero install friction, exact blueprint ingestion via `scaffold.py` | **Remotion** (if user wants a reusable React codebase and Node is installed) |
| Math geometry, 3Blue1Brown-style proofs, LaTeX transformations, complex graph animations | **Route B: Manim (Python)** if installed/requested; otherwise **Route A (`engine.js` + SVG/MathML)** | **Motion Canvas** for heavy token-morphing code tutorials |
| Talking head + kinetic captions/callouts, screencasts, faceless stock/AI slideshows, vertical reels with footage | **Route C: Hybrid (Footage/AI Slots + RGBA Code Overlays)** — generate or film footage, composite transparent code overlays via `render.py --composite BASE_VIDEO` | Export `--alpha` ProRes 4444 `.mov` for desktop DaVinci Resolve / Premiere / After Effects |
| Cinematic b-roll montage, AI-native stylized video, stylized 3D without CAD precision | **Route C: AI-Native + Optional Minimal Title/Grade Overlay** — consistency kit + shot-chunked prompt pack + verified video/image/voice/music tools | Traditional stock/filming/Blender guide if user rejects AI aesthetics |
| Authentic live-action documentary, real software UI tutorial, gaming/commentary, precision CAD 3D | **Route D: Capture/Editor-First + Deterministic Overlay Pack** — real screen/camera capture guided by blueprint shot list + optional RGBA code HUD/captions | Desktop NLE setup (DaVinci Resolve / Premiere / Blender) |

---

## 3. When to Switch Away from Built-in `engine.js`

Use `engine.js` by default for code animations, **except** when:
1. **User explicitly requests** Remotion, Manim, Motion Canvas, Lottie, After Effects, or Blender.
2. **True 3D camera & mathematical surfaces** are central (e.g., 3D vector fields, rotating polyhedra, LaTeX equation morphs) -> prefer **Manim** (check `env_check.py`).
3. **Complex AST token-by-token code morphing** across 5+ refactor steps -> prefer **Motion Canvas** or **Remotion** with Shiki Magic Move (verify current setup via live web search).
4. **Live-action / photoreal / complex 3D footage** makes up >60% of the visual identity -> make **AI-Native / Hybrid** or **Real Capture** the primary route, and use `engine.js` strictly as a transparent RGBA overlay layer (or omit code rendering entirely if the video has zero graphic overlays).

Whenever choosing an external code framework (Remotion, Manim, Motion Canvas), preserve the exact same architecture: separate `style` (from `style-blueprint.json`), `content` (new topic), and `scenes`, then verify the rendered MP4 with `scripts/verify.py`.