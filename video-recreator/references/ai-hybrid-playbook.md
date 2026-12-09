# AI-Native & Hybrid Recreation Playbook

Use this playbook for **Route C** (live-action, talking heads, cinematic b-roll, painterly 2D, stylized 3D, AI-native clips, and faceless slideshows) whenever `scene_types[].layers[]` contains `external_slot` layers.

The user should never have to guess what tool to pick or how to write prompts. Research live, choose the best-fit route (plus one budget fallback if relevant), write every copy-paste prompt from the blueprint's `visual_style.prompt_dna`, and explain assembly in plain language.

---

## 1. Mandatory Live Tool Verification

AI generation tools change clip limits, resolution, reference controls, and pricing monthly. **Never recommend a tool or state limits from memory.**
1. Search the live web for each needed slot category (e.g., `image-to-video tool reference consistency pricing limits <year>`, `AI voice TTS commercial rights pricing <year>`).
2. Open at least one **official page** (docs, pricing, or terms) per tool you recommend. Treat comparison blogs as directional only.
3. Record beside every recommended tool:
   - Slot role filled
   - Verified limits: max clip duration, max resolution, supported aspect ratios, style/character reference controls
   - Commercial license / watermark / cost snapshot
   - **Source URL** + **`verified on YYYY-MM-DD`**
4. If web search is unavailable, provide **capability categories + exact selection criteria** without naming unverified specs, and state plainly that live verification could not run.

---

## 2. Slot-to-Route Mapping

| Slot Type | Preferred AI / Capture Route | Deterministic Pairing | Primary Risk |
|---|---|---|---|
| Still illustration / backdrop / prop | Text-to-image with locked `style_prefix` + `negative_prompts` | Place via `S.img` + Ken Burns / parallax in code, or in NLE | Style drift between stills; unwanted garbled text |
| Recurring character | Generate approved character sheet first -> reference-conditioned stills or cut-out SVG/PNG rig | Animate pivots, entrances, and camera in code | Face/outfit drift across shots |
| Short motion clip / cinematic b-roll | **Image-to-video from approved stills** (highest visual control), or text-to-video | Composite transparent code titles/captions/grade via `render.py --composite` | Clip-length cap, lighting reset across cuts, hand/physics glitches |
| Talking head / presenter | User's own camera recording (best authenticity) OR verified AI avatar tool | Overlay word-pop captions, lower thirds, and punch-in framing | Uncanny lip-sync; mandatory AI disclosure policies |
| Voiceover | Verified TTS driven by `audio.voice` + `script` delivery spec, OR user read sheet | Sync scenes & `V.captions` to final WAV/MP3 timestamps | Flat prosody; never clone a real voice without explicit consent |
| Music bed | Verified AI music tool or licensed stock library from `audio.music` brief | Duck under voice (`duck: true`), match `integrated_lufs` | Commercial licensing; abrupt loop seams |
| UI / transition SFX | Built-in `scripts/make_sfx.py` placeholders (`pop`, `click`, `tick`, `whoosh`, `riser`, `impact`, `ding`, `blip`) or licensed SFX | Trigger deterministically via `S.sfx(name, at, gainDb)` | Built-ins are clean synth placeholders, not foley |

---

## 3. Consistency Kit (Before Batching)

1. **Lock the `style_prefix` verbatim** from `blueprint.visual_style.prompt_dna.style_prefix` (medium, composition, exact hex palette roles, lighting, lens/DOF, texture/finish, aspect ratio). Prompt strictly by **visual properties**, never by living artist names, franchises, or source-video screenshots of copyrighted characters/people.
2. **Lock `negative_prompts`** from `blueprint.fingerprint.anti_style` + standard clean-slot guards (`no text, no lettering, no watermarks, no extra limbs`). Always request **"blank sign / empty screen / no text"** wherever readable typography will be overlaid in code or an editor.
3. **Generate a Reference Board first:** Create and approve 1 hero still per recurring character, environment, or lighting look. Pass that approved still as the style/character reference (or start frame for image-to-video) for every subsequent shot in that scene type.
4. **Mask seams structurally:** Place hard cuts, whip transitions, or deterministic title cards at generative clip boundaries so lighting/subject resets stay invisible.
5. **Unify drift in finishing:** Apply a subtle consistent color grade/vignette/grain overlay in code (`--composite`) or the editor across all clips.

---

## 4. Shot-Chunked Copy-Paste Prompt Pack

Check the verified clip-length limit (e.g., 5s or 10s) of the chosen video generator. Split every blueprint beat/shot longer than that limit into clean generation units:
- Shots exceeding the clip cap -> split into **two angles cut on a beat**, **still + Ken Burns drift**, or a **seamless loop**.
- Keep **one camera action per prompt**—never ask a video model to perform a scene cut inside one generation.
- Provide a ready-to-paste table plus generation budget estimate (`units × ~2-3 retries`):

| Shot ID | Scene / Time | Route | Ready-to-Paste Prompt (`style_prefix` + subject + framing + motion) | Negative Prompt | Aspect / Length | Ref Asset | Fallback if Gen Fails |
|---|---|---|---|---|---|---|---|

---

## 5. Pilot First, Then Batch

Never burn a user's credits generating 20 shots blindly:
1. Pick the **single hardest slot** (most distinctive texture, lighting, or recurring subject) and generate **3 pilot variants**.
2. Inspect against `annotated-scene-types.jpg` (check palette alignment, lighting, framing, texture, and anti-style compliance).
3. If the pilot misses key style traits, revise `style_prefix` / reference image / tool once. If it still misses after 1 retry, switch to the fallback route (e.g., approved still + code Ken Burns/parallax instead of text-to-video).
4. Only proceed to batch generation once the pilot passes. Maintain a brief **Prompt Revision Log** noting what changed and why.

---

## 6. Voice, Music & SFX Production Briefs

- **Narration & Delivery Sheet (`recreation/narration.md`):** Full script on the new topic written to `blueprint.script` rules and `blueprint.structure.beats`, timed to `wpm_while_speaking`, with explicit pause markers (`[0.4s pause]`), stressed words (`**word**`), energy arc, and pronunciation notes (usable directly by a TTS studio or human narrator).
- **Music Brief:** Genre, mood arc, target BPM (when reliable), instrumentation, loop requirement, relative dB under voice, ducking depth (`14 dB` default), and final LUFS target. Explicitly note never to reuse the source video's music.
- **SFX Cue Sheet:** Mapped directly from `blueprint.audio.sfx.cues[]` (`trigger`, `sound`, `offset_s`).

---

## 7. Assembly & Overlay Compositing

1. Save approved external assets cleanly under `recreation/project/assets/` (`s01_bg.png`, `v02_broll.mp4`, `voice.mp3`, `bed.mp3`).
2. For hybrid projects with text/captions/charts/branding over footage:
   - Scaffold the transparent overlay layer: `python scripts/scaffold.py recreation/project --blueprint blueprint/style-blueprint.json --alpha`
   - Composite directly over the assembled base footage in one pass (preserving and mixing base audio):
     `python scripts/render.py recreation/project --composite assets/base_footage.mp4 -o out/recreation.mp4 --lufs <target>`
   - Or export a ProRes 4444 alpha overlay (`--alpha -o out/overlay.mov`) for desktop NLE assembly (DaVinci Resolve / Premiere / After Effects / CapCut Desktop).
3. Always remind the user to verify commercial license terms for generated assets and platform AI-disclosure policies before publishing.