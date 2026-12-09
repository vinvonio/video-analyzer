# Code Animation Guide (`engine.js`, Recipes, Looks & RGBA Compositing)

Use this guide for **Route A (full code animation)** and **Route C/D transparent RGBA overlays**. All styles come directly from `style-blueprint.json`; never hardcode arbitrary colors, fonts, or easings.

## 1. Project Architecture

```text
recreation/project/
  index.html     browser preview with play/scrub bar (transparent in --alpha/--composite)
  engine.js      deterministic runtime (supports universal cubic-bezier, spring, steps, bounce + RGBA alpha)
  recipes.js     theme-driven scene templates (R.title, R.bullets, R.bars, R.line, R.stat, R.codeWindow, ...)
  style.js       STYLE generated from style-blueprint.json by scaffold.py
  content.js     CONTENT for the new topic (swap this file to change topics)
  scenes.js      reusable scene builders + timeline + audio cues
  assets/        images, audio, voiceover, music, or base footage
  RUN.md         local preview & render commands
```

## 2. Build Procedure

```bash
python scripts/env_check.py --out recreation/env.json
python scripts/scaffold.py recreation/project --blueprint blueprint/style-blueprint.json [--alpha] [--duration 30]
# 1) Write content.js and build ONLY Scene Type 1 in scenes.js first
python scripts/render.py recreation/project --lint --lint-out recreation/lint.json
python scripts/render.py recreation/project --stills 0.5,1.5,2.5 --stills-dir recreation/stills
# 2) Inspect stills side-by-side against blueprint/annotated-scene-types.jpg & hook-0-to-3s.jpg; fix mismatches
# 3) Build remaining scenes, re-run --lint (must be 0 issues), preview, then render final:
python scripts/render.py recreation/project --preview -o recreation/preview.mp4
python scripts/render.py recreation/project -o out/recreation.mp4 --lufs -16
```

**Discipline rules:**
- Build and visually inspect **one scene type first** before writing the full timeline.
- Give every text node a short `name:` so lint output pinpoints issues clearly.
- Keep everything deterministic: no `setTimeout`, `requestAnimationFrame`, CSS transitions/animations, network fetches, or `Math.random()` (use `VideoEngine.rng(seed)`).
- Enforce `blueprint.fingerprint.anti_style` (e.g., if anti-style says "no drop shadows" or "no grain", include zero shadows/grain).

## 3. Universal Blueprint -> `style.js` Mapping

`scaffold.py` converts `style-blueprint.json` automatically:
- `canvas` -> `STYLE.canvas` (`width`, `height`, `fps`, `duration`, `safe`, `transparent`).
- `palette.roles` -> `STYLE.theme.palette` (`bg`, `surface`, `fg`, `muted`, `accent`, `accent2`, `warn`, `danger`); reference colors by role name (`color: 'accent'`).
- `typography.roles` -> `STYLE.theme.fonts` (picks the first installed font from `font_candidates[]`, logging any fallback) and `STYLE.type` (sizes as fractions of frame height, `size_pct_h / 100`).
- `motion.presets` -> `STYLE.theme.motion` preserving universal `curve` objects (`cubic-bezier`, `spring`, `steps`, `bounce`), `dur`, `delay`, `stagger`, and travel fractions.
- `motion.frame_rate_feel` -> `STYLE.canvas.quantizeFps` (`on_twos_12fps` -> `12`, `on_threes_8fps` -> `8`, `smooth_native` -> `null`).
- `audio.integrated_lufs` -> `STYLE.audio.targetLufs`.

## 4. Engine Cheat-Sheet (`engine.js`)

```js
const V = createVideo({ ...STYLE.canvas, theme: STYLE.theme });
V.scene({ name, at?, dur, in?, out?, transDur?, bg?, overlap? }, S => { ... });
// Local times inside S (0 = scene start). Positions in design pixels; use W * pct / 100, H * pct / 100.

// Nodes (all accept x, y, opacity, scale, sx, sy, rot, rotX, rotY, anchor:'tl|tc|tr|l|c|r|bl|bc|br', name, ...)
S.text(str, { x, y, size, weight, font:'display|body|mono', color, align, anchor, w, lh, ls, upper, italic, bg, pad, radius, textShadow, stroke:[px,color], caret, css, name })
S.words(str, { ...textOpts })          // .words[] animatable per word (stagger / karaoke)
S.box({ x, y, w, h, bg, grad, radius, border:'3px solid accent2', shadow, anchor, css, name })
S.path(d, { stroke, width, fill, cap, join, name })
S.svg(markup, { x, y, w, h, viewBox, name }) // + node.q('rect') / node.qa('path') for '@attr' animation
S.img(src, { w, h, fit, name })
S.group({ x, y, name })                // children: g.text, g.box, g.svg, ...
S.code(str, { lang:'py|js', lineNumbers, size, w, theme, name })  // .lines[] animatable per line
S.canvas({ w, h, draw:(ctx, localT, w, h) => {}, name })
S.counter({ from, fmt:{ prefix, suffix, decimals, sep }, name })

// Universal easing support in S.anim(node, props, { at, dur, ease, delay }):
//   - Universal curve object directly from STYLE.theme.motion[k].curve:
//       { type: 'cubic-bezier', bezier: [0.34, 1.5, 0.64, 1] }
//       { type: 'spring', stiffness: 280, damping: 18, mass: 1.0 }  (or overshoot_pct)
//       { type: 'steps', count: 6, jump_term: 'end' }
//       { type: 'bounce', bounces: 4, bounciness: 0.75 }
//   - CSS strings: 'cubic-bezier(0.22, 1, 0.36, 1)', 'steps(6, end)', 'linear'
//   - Named presets: S.preset(node, 'headline_enter', { at: 0.2 }), S.stagger(nodes, 'focal_pop', { at: 0.2, gap: 0.08 })
//   - Scene camera: S.cam (animate x, y, scale, rot)
//   - Global captions: V.captions([{ start, end, words: [{ t, w }] }], { size, y, color, active, pop, upper, bg })
//   - Audio cues: S.sfx('pop', localAt, gainDb), V.voice('assets/voice.mp3', { at: 0.3 }), V.music('assets/bed.mp3', { gain: -18, duck: true })
```

## 5. Built-In Scene Recipes (`recipes.js`)

All recipes inherit theme colors, fonts, and motion presets (`STYLE.theme.motion`) automatically:
- `R.title(S, text, { sub, x, y, size, align, at, underline, preset })`
- `R.bullets(S, items, { x, y, size, gap, at, every, bullet: 'dot'|'num'|'none', preset })`
- `R.bars(S, { labels, values, x, y, w, h, at, highlight, valueLabels, unit, ease })`
- `R.line(S, { values, x, y, w, h, at, dur, dots, width })`
- `R.stat(S, { value, from, suffix, prefix, decimals, label, x, y, size, at, dur, align })`
- `R.codeWindow(S, lines, { x, y, w, size, lang, lineNumbers, at, every, focus, focusAt })`
- `R.lowerThird(S, { title, sub, at, dur, x, y })`
- `R.kinetic(S, text, { x, y, size, every, at, hi, upper, ease })`
- `R.compare(S, left, right, { at, every })`
- `R.flow(S, steps, { y, at, every })`
- `R.progress(V, { h, color })` *(call on `V`, not `S`)*

## 6. Finishing Looks Cookbook (Apply Only When Blueprint Calls for Them)

```js
// Soft text glow
S.text('GLOW', { x: W/2, y: H*0.4, anchor: 'c', size: H*0.1, weight: 900, color: 'accent',
  textShadow: '0 0 18px #4ADE80, 0 0 48px rgba(74,222,128,.55)', name: 'glow' });

// Gradient text
S.text('Gradient', { x: W/2, y: H*0.5, anchor: 'c', size: H*0.1, weight: 900, name: 'grad',
  css: { background: 'linear-gradient(90deg,#60A5FA,#F472B6)', webkitBackgroundClip: 'text',
         backgroundClip: 'text', webkitTextFillColor: 'transparent' } });

// MathML equation (use a math font installed on the system)
const eq = S.text('', { x: W/2, y: H*0.5, anchor: 'c', size: H*0.08, name: 'math' });
eq.typed.innerHTML = '<math display="block"><mrow><mi>E</mi><mo>=</mo><mi>m</mi><msup><mi>c</mi><mn>2</mn></msup></mrow></math>';

// 3D card flip
const card = S.box({ x: W/2, y: H/2, w: W*0.22, h: H*0.24, bg: 'accent2', radius: 20, anchor: 'c', persp: 900 });
S.anim(card, { rotY: [0, 180] }, { at: 0.3, dur: 1.2, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' });

// Deterministic handheld micro-drift (never Math.random)
S.on(t => S.cam.set({ x: Math.sin(t*37)*3 + Math.sin(t*23)*2, y: Math.cos(t*29)*3, rot: Math.sin(t*17)*0.2 }));

// Subtle vignette overlay
S.box({ x: 0, y: 0, w: W, h: H, lintIgnore: true,
  css: { background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 55%, rgba(0,0,0,.55) 100%)' } });

// Deterministic seeded film grain (pass opacity as node option, NOT in css)
S.canvas({ x: 0, y: 0, w: 480, h: 270, opacity: 0.05, lintIgnore: true,
  css: { width: W + 'px', height: H + 'px', mixBlendMode: 'overlay' },
  draw: (ctx, t, w, h) => {
    const id = ctx.createImageData(w, h), r = VideoEngine.rng(Math.floor(t * 24) + 1);
    for (let i = 0; i < id.data.length; i += 4) {
      const v = r() * 255; id.data[i] = id.data[i+1] = id.data[i+2] = v; id.data[i+3] = 255;
    }
    ctx.putImageData(id, 0, 0);
  }
});

// Clipped image slot with Ken Burns push-in
const frame = S.box({ x: W*0.62, y: H*0.18, w: W*0.32, h: H*0.56, radius: 16, css: { overflow: 'hidden' } });
const im = frame.img('assets/s02_hero.png', { w: W*0.32, h: H*0.56 });
S.anim(im, { scale: [1, 1.12], x: [0, -24] }, { at: 0, dur: S.dur, ease: 'linear' });

// Audio-reactive element (precompute curve: python scripts/audio_curve.py assets/music.mp3 curve.js)
S.on(t => {
  const i = Math.min(Math.floor(t * AUDIO_CURVE.fps), AUDIO_CURVE.low.length - 1);
  badge.set({ scale: 1 + 0.12 * AUDIO_CURVE.low[i] });
});

// Frame-rate feel ("animating on twos" at 12fps) — engine reads STYLE.canvas.quantizeFps automatically,
// or set manually: createVideo({ ..., quantizeFps: 12 })
```

## 7. True RGBA Alpha Overlays & Compositing (Zero Green-Screen)

Never paint `#00FF00` chroma-key boxes. Scaffold the overlay project with `--alpha` (sets `STYLE.canvas.transparent = true` so the stage background is `rgba(0,0,0,0)`), then pick the right render mode:

1. **Recommended default for non-experts — Single-pass `--composite`:**
   ```bash
   python scripts/render.py recreation/project --composite assets/footage.mp4 -o out/final.mp4 --lufs -16
   ```
   Playwright captures transparent RGBA PNG frames and pipes them directly into ffmpeg's `overlay` filter on top of `assets/footage.mp4`—clean antialiased edges, zero green-spill halo, zero huge intermediate files. **Audio handling:** `--composite` preserves `BASE_VIDEO`'s original audio track and automatically mixes it with any code-defined `S.sfx` / `V.music` / `V.voice` cues (use `--mute-base-audio` if you want to replace the base video's sound completely).
2. **Desktop NLE export — Transparent ProRes 4444 `.mov`:**
   ```bash
   python scripts/render.py recreation/project --alpha -o out/overlay.mov
   ```
   Uses `prores_ks -profile:v 4444 -alpha_bits 16` with clean `yuva444p10le` alpha preservation. Works natively in **DaVinci Resolve, Adobe Premiere Pro, After Effects, Final Cut Pro, and CapCut Desktop**.
   *Important NLE caveat:* **CapCut Mobile and CapCut Web often flatten or strip ProRes 4444 alpha.** If the user edits in CapCut Mobile/Web, use `--composite BASE_VIDEO` instead of exporting a separate alpha file.
3. **Web / VP9 alpha or PNG sequence:**
   ```bash
   python scripts/render.py recreation/project --alpha --alpha-format webm -o out/overlay.webm
   python scripts/render.py recreation/project --alpha --alpha-format png -o out/overlay_frames/
   ```

## 8. Timing, Voice & Audio Sync

- Drive scene durations from the blueprint's beat sheet. If the new topic has slightly more or less copy, adjust the **hold duration**, not the entrance easing/stagger.
- When a real voiceover file exists, probe its duration with `ffprobe` and align scene `dur`s to sentence boundaries so captions and visual reveals stay locked to speech.
- Use `V.music(..., { gain: -18, duck: true })` alongside `V.voice(...)`; `render.py` applies sidechain ducking (`--duck-db`, default `14`) and normalizes the final mix to `--lufs`.