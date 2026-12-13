# Contributing to video-analyzer

Thank you for your interest in contributing! This repository contains two complementary skills and CLI toolkits: [`video-style-blueprint`](./video-style-blueprint/) and [`video-recreator`](./video-recreator/).

## Architectural Invariants

Please keep these core design rules intact when submitting changes:

1. **Universal blueprint portability:** `style-blueprint.json` and `style-blueprint.md` must remain tool-agnostic (`v1.0.0`). Never introduce engine-specific syntax (such as `engine.js` APIs or CSS framework names) into blueprint schemas or analysis outputs.
2. **Deterministic rendering (`engine.js`):** All frame state in `video-recreator/assets/engine.js` and `recipes.js` must be driven synchronously by `window.__seek(t)`. Do not introduce `requestAnimationFrame`, `setTimeout`, CSS transitions/animations, or `Math.random()` into render logic (use `VideoEngine.rng(seed)`).
3. **True RGBA transparency:** Overlays must preserve real alpha channels (`omit_background` + `--composite` or `--alpha`), never green-screen chroma-keying.
4. **FFmpeg 4.3+ compatibility:** Audio and video filter chains in `render.py`, `video_evidence.py`, `measure.py`, and `verify.py` should remain compatible with FFmpeg 4.3+ (for example, avoid assuming newer `amix` flags without feature detection).
5. **Graceful degradation & null-safe verification:** Optional tools (`cv2`, `tesseract`, `faster-whisper`, `playwright`) must fail clearly with actionable messages or structured fallbacks, and `verify.py` must cleanly skip `null` entries in `verification_targets`.

## Local Setup

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
playwright install chromium
```

Check your environment before testing changes:

```bash
python video-style-blueprint/scripts/env_check.py
python video-recreator/scripts/env_check.py
```

## Verification Before Opening a PR

Run these checks locally before pushing:

```bash
# Python syntax check
python -m py_compile video-style-blueprint/scripts/*.py video-recreator/scripts/*.py

# JavaScript syntax check (requires Node.js)
node --check video-recreator/assets/engine.js
node --check video-recreator/assets/recipes.js
node --check video-recreator/assets/template/content.js
node --check video-recreator/assets/template/style.js
node --check video-recreator/assets/template/scenes.js
```

If you modified rendering, scaffolding, or templates, also run a smoke test in a temporary directory (do not commit generated `ev_source/`, `blueprint/`, `recreation/`, `out/`, or media files):

```bash
python video-recreator/scripts/scaffold.py recreation/smoke
python video-recreator/scripts/render.py recreation/smoke --lint --strict
python video-recreator/scripts/render.py recreation/smoke --stills 0.5,2.0 --stills-dir recreation/stills
```

## Commit & Pull Request Guidelines

- Use clear, descriptive commit messages (Conventional Commits such as `feat:`, `fix:`, `docs:`, `chore:` are encouraged).
- Keep skill `SKILL.md` files, `references/`, and `README.md` in sync whenever you change CLI flags, schema fields, or workflows.
- Complete the pull request template checklist and include sample command output when reporting fixes.
