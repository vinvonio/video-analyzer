# Verification & Fidelity Loop (No Source MP4 Required)

Skill 2 verifies recreations **strictly against the self-contained Blueprint Package** (`style-blueprint.json`'s `verification_targets` + `annotated-scene-types.jpg` + `hook-0-to-3s.jpg`). It never requires access to the original source MP4.

---

## 1. Automated Verification (`scripts/verify.py`)

Run after rendering any code or hybrid recreation:

```bash
python scripts/render.py recreation/project --lint --lint-out recreation/lint.json
python scripts/verify.py blueprint/style-blueprint.json out/recreation.mp4 \
  --lint recreation/lint.json --json recreation/verify.json
```

Optional flags:
- `--subs recreation/captions.srt` — enables speech-pace (`wpm_while_speaking`) verification when speech subtitles exist.
- `--tolerance 1.25` — relaxes numeric thresholds proportionally (e.g., when recreating with AI-generated footage that has inherent palette/motion variance).
- `--strict` — exits with code `2` if any check returns `FAIL`.

### How `verify.py` Grades Targets
`verify.py` reads `verification_targets` from `style-blueprint.json` and **only measures active (non-null) metrics**:

| Check | Blueprint Target Field(s) | Pass / Warn / Fail Logic | Skipped When |
|---|---|---|---|
| Aspect ratio | `aspect` | Exact match -> PASS, else FAIL | `aspect` is `null` |
| Frame rate | `fps`, `fps_tolerance` | `abs(diff) <= tol` -> PASS, else WARN | `fps` is `null` |
| Shot pacing | `avg_shot_s`, `cuts_per_min` | Ratio dev `<= warn` (0.25) PASS, `<= fail` (0.50) WARN, else FAIL | Target is `null` (single-shot / fade-only) |
| Dominant palette | `dominant_colors` | Weighted symmetric CIELAB $\Delta E$ (`<= 10` PASS, `<= 20` WARN) | `dominant_colors` is `null` |
| Background hex | `background_hex` | Edge median CIELAB $\Delta E$ (`<= 6` PASS, `<= 12` WARN) | `background_hex` is `null` (live-action / varied backdrops) |
| Brightness & saturation | `mean_brightness`, `mean_saturation` | Abs diff vs. `*_abs_warn` / `*_abs_fail` | Target is `null` |
| Motion intensity | `motion_median_change`, `motion_static_share_pct` | Ratio (`0.6`/`1.5`) & abs (`20%`/`35%`) | Target is `null` |
| Audio loudness & range | `integrated_lufs`, `loudness_range_lu` | Abs diff (`2.5`/`5.0 LUFS`; `5`/`10 LU`). Missing audio stream when target set -> FAIL | Target is `null` (silent video) |
| Speech WPM | `wpm_while_speaking` | Ratio dev (`0.15`/`0.30`) using `--subs` or embedded subtitles | Target is `null`, or `SKIP` if no subtitle file provided |
| Layout lint | `require_zero_lint_issues` + `--lint` | 0 issues -> PASS, >0 -> FAIL; missing `--lint` when required -> WARN | `require_zero_lint_issues` is `false` |

---

## 2. Mandatory Visual Spot-Check

Numeric metrics catch palette drift, wrong loudness, broken pacing, and overlapping text—they **cannot** verify composition, typography hierarchy, or anti-style discipline on their own.

Always extract stills from the recreation (via `render.py --stills` or `ffmpeg`) at the hook (`0.0–3.0s`) and one frame per scene type, then compare side-by-side against `blueprint/hook-0-to-3s.jpg` and `blueprint/annotated-scene-types.jpg`:
1. **Hook match (0–3s):** Does the first visual movement/text land on the blueprint's opening cadence?
2. **Layout & hierarchy:** Do headlines, charts, badges, and captions occupy the right `%` zones with proper breathing room and safe margins?
3. **Typography & contrast:** Are font weights, case, line heights, and contrast faithful to the blueprint?
4. **Anti-style audit:** Confirm zero violations of `fingerprint.anti_style` (no stray shadows, gradients, watermarks, or off-palette colors).

---

## 3. Remediation Cap (Max 2 Rounds)

1. Fix all **layout lint** errors and **FAIL** rows first (common fixes: adjust `STYLE.theme.palette.bg`, re-tune scene durations, pass `--lufs <target>`, adjust font scale in `STYLE.type`).
2. Re-render and re-run `verify.py`.
3. Stop after at most **2 revision rounds** so you never loop endlessly. Present the final output along with a crisp verification summary (PASS / WARN / FAIL / SKIP counts + any known trade-offs, such as substituted fonts or placeholder SFX).