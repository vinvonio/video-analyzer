# Universal Blueprint Package Specification (v1.0.0)

Skill 1 (`video-style-blueprint`) always produces a **4-file self-contained package** inside `./blueprint/` (or the user's requested workspace output folder):

1. `style-blueprint.json` — Machine-readable universal style contract + embedded `verification_targets`.
2. `style-blueprint.md` — Human- and agent-readable creative specification + live-verified recreation playbook.
3. `annotated-scene-types.jpg` — Annotated contact sheet showing one labeled representative frame per scene type (`S1`, `S2`, ...).
4. `hook-0-to-3s.jpg` — Dense 0.0s–3.0s frame strip documenting the opening hook forensics.

---

## Non-Negotiable Portability Rules

- **Zero proprietary syntax:** Never write engine-specific tokens (`outBack:1.7`, `R.title`, `S.anim`, `V.captions`, `STYLE.theme`) anywhere in `style-blueprint.json` or `style-blueprint.md`.
- **Normalized coordinates:** All layout positions, sizes, radii, and strokes use percentages of frame width (`x_pct`, `w_pct`) or frame height (`y_pct`, `h_pct`, `size_pct_h`, `corner_radius_pct_h`, `stroke_width_pct_h`).
- **Universal motion curves:** Every `curve` object uses one of 4 universal discriminated types:
  - `{"type": "cubic-bezier", "bezier": [x1, y1, x2, y2], "css": "cubic-bezier(...)", "overshoot_pct": 0.0}`
  - `{"type": "spring", "stiffness": 280, "damping": 18, "mass": 1.0, "overshoot_pct": 14.0, "settling_s": 0.65, "cubic_bezier_approx": [0.22, 1.59, 0.36, 1.0]}`
  - `{"type": "steps", "count": 6, "jump_term": "end", "css": "steps(6, end)"}`
  - `{"type": "bounce", "bounces": 4, "bounciness": 0.75, "cubic_bezier_approx": [0.22, 1.25, 0.36, 1.0]}`
- **Epistemic honesty for typography:** Use ranked `font_candidates[]` + `distinguishing_cues`; default `evidence` to `"I"` unless proven from file metadata or source files.
- **Nullable `verification_targets`:** Any metric not meaningful for the video's format (e.g., `background_hex` on varied live-action b-roll, `wpm_while_speaking` on music-only clips, `integrated_lufs` on silent clips, `cuts_per_min` on single-take videos) **must be set to `null`** so downstream verifiers skip that check cleanly.

---

## Complete `style-blueprint.json` Schema (v1.0.0)

```json
{
  "schema_version": "1.0.0",
  "generated_at": "YYYY-MM-DD",
  "blueprint_artifacts": {
    "markdown_guide": "style-blueprint.md",
    "contact_sheet": "annotated-scene-types.jpg",
    "hook_strip": "hook-0-to-3s.jpg"
  },
  "source_summary": {
    "label": "Short descriptive title of analyzed video",
    "format_category": "motion_graphics | kinetic_typography | code_explainer | math_diagram | talking_head | screencast_tutorial | documentary_essay | short_form_reel | product_demo | 3d_cgi | ai_native | cinematic_broll | lyric_visualizer | gaming_commentary | hybrid_mixed",
    "secondary_formats": [],
    "one_sentence_recipe": "Single-sentence synthesis of format, visuals, pacing, voice, and sound",
    "duration_s": 42.5,
    "single_video_caveat": true,
    "audio_analysis_mode": "native_multimodal | transcript_and_metrics | metrics_only | silent",
    "evidence_notes": "Record any CV/OCR fallbacks, missing tools, or measurement caveats"
  },
  "fingerprint": {
    "defining_signatures": [
      { "trait": "Concrete defining creative/technical move", "evidence": "M" }
    ],
    "anti_style": [
      "Explicit thing the video conspicuously avoids"
    ],
    "production_tells": [
      { "observation": "Observed tell", "likely_pipeline": "Hypothesis", "evidence": "I" }
    ]
  },
  "canvas": {
    "width": 1920,
    "height": 1080,
    "aspect": "16:9",
    "fps": 30,
    "variable_fps_suspected": false,
    "safe_area_pct": { "left": 5.0, "right": 5.0, "top": 6.0, "bottom": 8.0 },
    "content_box_pct": { "x": 0.0, "y": 0.0, "w": 100.0, "h": 100.0 },
    "letterboxed": false,
    "evidence": "M"
  },
  "structure": {
    "hook_type": "bold_claim | cold_open_result | question | visual_spectacle | pattern_break | cliffhanger",
    "ending_type": "payoff | summary_recap | twist | cta | loop_back | abrupt_cut",
    "retention_devices": ["open_loop", "escalating_examples", "visual_reset_per_section"],
    "beats": [
      {
        "name": "Hook",
        "start_pct": 0.0,
        "end_pct": 7.0,
        "role": "hook",
        "technique": "Immediate kinetic claim + stat reveal within 1.2s",
        "evidence": "O"
      }
    ]
  },
  "script": {
    "present": true,
    "pov": "second_person_you | first_person_singular | first_person_plural | detached_third | none",
    "register": "casual_conversational | analytical | hyped | deadpan | poetic | instructional",
    "humor_style": "none | dry_understatement | self_deprecating | absurdist | meme_reference",
    "sentence_cadence": "Short punchy clauses (~10-12 words) alternating with single-line rhetorical questions",
    "formula_slots": [
      "[bold counterintuitive claim]",
      "[1-line real-world stake]",
      "[concrete example with number]",
      "[tight takeaway line]"
    ],
    "voice_rules": [
      "Open directly on the claim with zero greeting or throat-clearing",
      "Use concrete numbers instead of vague adjectives"
    ],
    "signature_phrases": ["Wait—here's the catch"],
    "evidence": "O"
  },
  "palette": {
    "theme_mode": "dark | light | mid-tone | varied_live_action",
    "roles": {
      "bg":      { "hex": "#0B1020", "usage": "Primary canvas backdrop", "evidence": "M" },
      "surface": { "hex": "#141B2D", "usage": "Cards, panels, code window", "evidence": "M" },
      "fg":      { "hex": "#F8FAFC", "usage": "Primary headlines and body text", "evidence": "M" },
      "muted":   { "hex": "#94A3B8", "usage": "Subtitles, axis ticks, secondary labels", "evidence": "M" },
      "accent":  { "hex": "#4ADE80", "usage": "Focal numbers, active words, highlight bar", "evidence": "M" },
      "accent2": { "hex": "#60A5FA", "usage": "Secondary chart series or supporting badges", "evidence": "M" },
      "warn":    { "hex": "#F59E0B", "usage": "Optional caution highlight", "evidence": "O" },
      "danger":  { "hex": "#F87171", "usage": "Optional error/negative highlight", "evidence": "O" }
    },
    "dominant_colors": [
      { "hex": "#0B1020", "share_pct": 64.2 }
    ],
    "edge_background_hex": "#0B1020",
    "mean_brightness": 0.14,
    "mean_saturation": 0.28,
    "code_syntax_colors": null
  },
  "visual_style": {
    "medium": "Flat 2D vector motion graphics",
    "lighting": "Flat even graphic illumination, no directional cast shadows",
    "lens_and_dof": "Orthographic 2D canvas, infinite sharpness",
    "color_grade": "High-contrast cool navy shadows with clean neutral whites and single neon accent",
    "texture_and_finish": {
      "grain": "none | subtle_4pct | heavy_film",
      "vignette": "none | subtle | strong",
      "glow_or_bloom": "none | soft_accent_glow | heavy_bloom",
      "notes": "Clean vector edges, zero texture noise"
    },
    "shape_language": {
      "corner_radius_pct_h": 1.6,
      "stroke_width_pct_h": 0.35,
      "shadow_style": "none | soft_drop | hard_offset",
      "tones_per_object": 2,
      "outline_rule": "No outlines on cards; 0.35%h rounded-cap strokes on chart lines"
    },
    "prompt_dna": {
      "style_prefix": "Flat vector 2D graphic style, no outlines, two tones per object, dark navy #0B1020 background, crisp white #F8FAFC and neon green #4ADE80 accents, flat even lighting, clean vector edges, 16:9",
      "negative_prompts": ["no text", "no watermarks", "no photorealistic skin", "no 3D bevels", "no film grain"]
    },
    "evidence": "O"
  },
  "typography": {
    "roles": {
      "display": {
        "font_candidates": ["Inter", "Plus Jakarta Sans", "DM Sans"],
        "fallback_category": "geometric-sans | humanist-sans | grotesque-sans | serif | slab-serif | monospace | display",
        "distinguishing_cues": "Double-story 'a', tall x-height, geometric circular 'o', tight tracking",
        "weight": 800,
        "size_pct_h": 8.5,
        "line_height": 1.12,
        "letter_spacing_em": -0.02,
        "uppercase": false,
        "color_role": "fg",
        "stroke_or_shadow": "none",
        "evidence": "I"
      }
    }
  },
  "motion": {
    "global_feel": "Snappy cubic deceleration with 8% overshoot on focal badges; zero idle wobble",
    "frame_rate_feel": "smooth_native | on_twos_12fps | on_threes_8fps | stop_motion",
    "camera_behavior": {
      "dominant_mode": "static | slow_push_in | pan | tilt | handheld | mixed",
      "typical_zoom_pct_per_sec": 0.8,
      "evidence": "M"
    },
    "presets": {
      "headline_enter": {
        "description": "Rises 4% of frame height while fading in with smooth deceleration",
        "properties": ["translateY", "opacity"],
        "travel_pct": { "x": 0.0, "y": -4.0 },
        "duration_s": 0.45,
        "delay_s": 0.0,
        "stagger_s": 0.07,
        "curve": {
          "type": "cubic-bezier",
          "bezier": [0.22, 1.0, 0.36, 1.0],
          "css": "cubic-bezier(0.22, 1, 0.36, 1)",
          "overshoot_pct": 0.0
        },
        "evidence": "M"
      },
      "focal_pop": {
        "description": "Scales from 0% to 100% with light 8% overshoot",
        "properties": ["scale", "opacity"],
        "scale_from": 0.0,
        "duration_s": 0.32,
        "delay_s": 0.0,
        "stagger_s": 0.08,
        "curve": {
          "type": "cubic-bezier",
          "bezier": [0.34, 1.50, 0.64, 1.0],
          "css": "cubic-bezier(0.34, 1.5, 0.64, 1)",
          "overshoot_pct": 8.0
        },
        "evidence": "M"
      }
    },
    "scene_transitions": {
      "primary": "hard_cut | cross_dissolve | slide_left | slide_right | slide_up | zoom_in | wipe",
      "duration_s": 0.25,
      "curve": {
        "type": "cubic-bezier",
        "bezier": [0.4, 0.0, 0.2, 1.0],
        "css": "cubic-bezier(0.4, 0, 0.2, 1)",
        "overshoot_pct": 0.0
      },
      "evidence": "O"
    }
  },
  "rhythm": {
    "shot_count": 14,
    "avg_shot_s": 3.04,
    "median_shot_s": 2.75,
    "cuts_per_min": 18.4,
    "cuts_in_first_15s": 5,
    "cuts_per_tenth": [2, 2, 1, 2, 1, 1, 1, 1, 1, 1],
    "motion_median_change": 0.018,
    "motion_static_share_pct": 12.5,
    "cut_rules": [
      "Hard cut on sentence boundaries during narrative setup",
      "Hold 4-6s on data charts while animating individual bars"
    ],
    "hook_forensics_0_to_3s": {
      "first_visual_change_s": 0.15,
      "hook_pattern": "Immediate full-frame kinetic claim + accent rule reveal by 1.2s",
      "visual_beats": [
        { "t_s": 0.0, "event": "Dark navy canvas opens with word-by-word headline", "evidence": "O" }
      ]
    }
  },
  "scene_types": [
    {
      "id": "S1_Hook",
      "name": "Kinetic Title Hook",
      "share_pct": 18.0,
      "occurrences": 2,
      "avg_duration_s": 2.6,
      "keyframe_ref": "annotated-scene-types.jpg#S1_Hook",
      "recreation_suitability": "code | ai_video | hybrid | live_or_editor",
      "layers": [
        { "name": "canvas_bg", "kind": "background", "route_class": "code_exact", "notes": "Flat #0B1020 fill" },
        { "name": "headline_words", "kind": "text", "route_class": "code_exact", "notes": "Display 8.5%h, staggered focal_pop" },
        { "name": "accent_rule", "kind": "graphic", "route_class": "code_exact", "notes": "Horizontal wipe reveal at 0.9s" }
      ],
      "layout_zones": [
        { "role": "headline", "x_pct": 10.0, "y_pct": 38.0, "w_pct": 80.0, "h_pct": 22.0, "align": "center" },
        { "role": "accent_rule", "x_pct": 44.0, "y_pct": 63.0, "w_pct": 12.0, "h_pct": 0.8, "align": "center" }
      ],
      "motion_presets_used": ["focal_pop", "headline_enter"],
      "camera": "static",
      "notes": "Max 5 words; reserve accent color for final punch word"
    }
  ],
  "audio": {
    "has_audio": true,
    "analysis_mode": "native_multimodal | transcript_and_metrics | metrics_only | silent",
    "integrated_lufs": -15.8,
    "loudness_range_lu": 6.4,
    "true_peak_dbfs": -1.1,
    "silence_share_pct": 4.2,
    "tempo_bpm": 112.0,
    "tempo_confidence": 0.41,
    "voice": {
      "present": true,
      "wpm_while_speaking": 158,
      "avg_sentence_words": 11.4,
      "tone_and_delivery": "Crisp, conversational, close-mic dry studio sound with tight breath edits",
      "evidence": "O"
    },
    "music": {
      "present": true,
      "genre_and_mood": "Minimal lo-fi synth pulse, low-passed under speech",
      "relative_level_db_under_voice": -18,
      "ducking": true,
      "evidence": "O"
    },
    "sfx": {
      "present": true,
      "density": "light | moderate | heavy",
      "cues": [
        { "trigger": "keyword_word_pop", "sound": "soft muted pop", "offset_s": 0.0 },
        { "trigger": "chart_enter", "sound": "airy short whoosh", "offset_s": -0.05 }
      ],
      "evidence": "O"
    }
  },
  "recommended_routes": {
    "primary_route": "code_animation | ai_native | hybrid_ai_plus_code_overlays | editor_or_live_production",
    "deterministic_layers": ["titles", "charts", "captions", "hex_palette", "timing"],
    "generative_or_filmed_layers": [],
    "ai_first_summary": "Summary of the recommended AI-First route (verified tools detailed in style-blueprint.md)",
    "non_ai_fast_summary": "Fast / Beginner traditional route summary",
    "non_ai_pro_summary": "Pro / Full Control traditional route summary"
  },
  "verification_targets": {
    "aspect": "16:9",
    "fps": 30,
    "fps_tolerance": 1.0,
    "avg_shot_s": 3.04,
    "cuts_per_min": 18.4,
    "pacing_ratio_warn": 0.25,
    "pacing_ratio_fail": 0.50,
    "dominant_colors": [
      { "hex": "#0B1020", "share_pct": 64.2 }
    ],
    "background_hex": "#0B1020",
    "palette_de_warn": 10.0,
    "palette_de_fail": 20.0,
    "background_de_warn": 6.0,
    "background_de_fail": 12.0,
    "mean_brightness": 0.14,
    "brightness_abs_warn": 0.07,
    "brightness_abs_fail": 0.15,
    "mean_saturation": 0.28,
    "saturation_abs_warn": 0.08,
    "saturation_abs_fail": 0.16,
    "motion_median_change": 0.018,
    "motion_static_share_pct": 12.5,
    "integrated_lufs": -15.8,
    "lufs_abs_warn": 2.5,
    "lufs_abs_fail": 5.0,
    "loudness_range_lu": 6.4,
    "wpm_while_speaking": 158,
    "require_zero_lint_issues": true
  }
}
```

### Nullable `verification_targets` Rules
Set a field in `verification_targets` to `null` whenever checking it would produce false failures:
- `avg_shot_s`, `cuts_per_min` -> `null` for single-shot videos or pure continuous fades with `< 3` hard cuts.
- `background_hex` -> `null` for varied live-action, cinematic b-roll, or multi-location footage with no constant backdrop.
- `dominant_colors` -> `null` only if the style explicitly varies palette per topic (rare; usually keep).
- `integrated_lufs`, `loudness_range_lu` -> `null` for silent videos.
- `wpm_while_speaking` -> `null` for music-only, silent, or non-narrated videos.
- `require_zero_lint_issues` -> `false` for non-code routes.

---

## `style-blueprint.md` Section Order

Write `blueprint/style-blueprint.md` with these exact sections:
1. **Executive Fingerprint** (one-sentence recipe, 3–7 signature moves with evidence tags, anti-style list, single-video caveat if applicable).
2. **Technical & Canvas Spec** (resolution, aspect, fps, safe margins, duration, audio mode).
3. **Hook Forensics (0–3s)** (beat table referencing `hook-0-to-3s.jpg`).
4. **Structure, Rhythm & Script Voice** (beat sheet %, cut rules, script formula slots, voice rules, 3–5 original sample lines on a different topic).
5. **Visual System & Prompt DNA** (palette roles table, typography table with ranked candidates + cues `[I]`, visual style, shape language, reusable `style_prefix` + `negative_prompts`).
6. **Motion & Camera Spec** (universal `cubic-bezier` / `spring` / `steps` / `bounce` table with durations, delays, staggers, overshoot %, frame-rate feel, camera behavior, transitions).
7. **Scene-Type Census & Layer Stacks** (per scene type referencing `annotated-scene-types.jpg#ID`, `%` layout zones, ordered `layers[]` with `code_exact | code_approx | external_slot`).
8. **Audio, Voice & SFX Spec** (mix targets, voice delivery brief, music brief, structured SFX cue table).
9. **Recreation Playbook** (strictly ordered per `references/recreation-routing.md`: **1. AI-First Recreation Routes**, **2. Other Options — Non-AI / Traditional** split into *Fast / Beginner* and *Pro / Full Control*).
10. **Verification & Self-Check Targets** (summary of active vs. `null` targets and visual checks).