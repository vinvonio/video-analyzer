// SCENES: scene templates + timeline. Times inside a scene are LOCAL (0 = scene start).
const T = STYLE.theme, W = STYLE.canvas.width, H = STYLE.canvas.height;
const DUR = STYLE.canvas.duration || 17.4;
const V = createVideo({ ...STYLE.canvas, duration: DUR, theme: T });
const sz = k => (STYLE.type[k] || 0.05) * H;
const trIn = STYLE.sceneTransition ? STYLE.sceneTransition.type : 'fade';
const trOut = trIn === 'cut' ? 'cut' : 'fade';
const trDur = STYLE.sceneTransition ? STYLE.sceneTransition.dur : 0.3;
const trEase = STYLE.sceneTransition ? STYLE.sceneTransition.ease : undefined;

// Allocate scene durations proportionally to STYLE.canvas.duration
const d1 = +(DUR * 0.15).toFixed(2);
const d2 = +(DUR * 0.30).toFixed(2);
const d3 = +(DUR * 0.29).toFixed(2);
const d4 = +(DUR - d1 - d2 - d3).toFixed(2);

// ---- Scene 1: hook (staggered focal pop + accent rule) ---------------------------------------
V.scene({ name: 'hook', dur: d1, out: trOut, transDur: trDur, transEase: trEase }, S => {
  const w = S.words(CONTENT.hook, {
    x: W * 0.11, y: H * 0.42, w: W * 0.78,
    size: sz('title'), weight: 800, font: 'display', align: 'center', name: 'hook',
  });
  S.stagger(w.words, (T.motion && T.motion.focal_pop) ? 'focal_pop' : 'pop', { at: 0.15, gap: 0.12 });
  w.words.forEach((_, i) => S.sfx('pop', 0.15 + i * 0.12, -6));
  const bar = S.box({ x: W / 2, y: H * 0.58, w: W * 0.12, h: 8, bg: 'accent', radius: 4, anchor: 'c', name: 'underline' });
  S.anim(bar, { reveal: [0, 1] }, { at: 0.85, dur: 0.45, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' });
});

// ---- Scene 2: bullets + bar chart + stat counter ---------------------------------------------
V.scene({ name: 'chart', dur: d2, in: trIn, out: trOut, transDur: trDur, transEase: trEase }, S => {
  const title = S.text(CONTENT.chart.title, { x: W * 0.08, y: H * 0.10, size: sz('body') * 1.3, weight: 700, font: 'display', name: 'chart-title' });
  S.preset(title, (T.motion && T.motion.headline_enter) ? 'headline_enter' : 'riseIn', { at: 0.1 });
  R.bullets(S, CONTENT.points, { x: W * 0.08, y: H * 0.27, size: STYLE.type.body, gap: H * 0.13, at: 0.45, every: 0.35 });
  R.bars(S, {
    labels: CONTENT.chart.labels, values: CONTENT.chart.values, unit: CONTENT.chart.unit,
    x: W * 0.52, y: H * 0.86, w: W * 0.40, h: H * 0.54, at: 0.95,
  });
  R.stat(S, {
    value: CONTENT.stat.value, suffix: CONTENT.stat.suffix, label: CONTENT.stat.label,
    x: W * 0.92, y: H * 0.14, size: STYLE.type.title * 1.05, align: 'right', at: 1.05, dur: 1.3,
  });
  S.anim(S.cam, { scale: [1, 1.04] }, { at: 0, dur: d2, ease: 'linear' });
});

// ---- Scene 3: code window with line focus ----------------------------------------------------
V.scene({ name: 'code', dur: d3, in: trIn, out: trOut, transDur: trDur, transEase: trEase }, S => {
  R.codeWindow(S, CONTENT.code, {
    x: W / 2, y: H * 0.48, w: W * 0.62, size: STYLE.type.mono * 1.3,
    lang: 'py', lineNumbers: true, at: 0.1, every: 0.4, focus: [2, 3], focusAt: Math.max(0.5, Math.min(d3 - 1.2, 2.9)),
  });
  const cap = S.text('Four lines. One habit.', { x: W / 2, y: H * 0.88, anchor: 'c', align: 'center', size: sz('body'), color: 'muted', name: 'code-caption' });
  S.preset(cap, 'fadeIn', { at: 1.1 });
});

// ---- Scene 4: outro + global word-by-word captions -------------------------------------------
const t4Start = d1 + d2 + d3;
V.scene({ name: 'outro', dur: d4, in: trIn, transDur: trDur, transEase: trEase }, S => {
  const t = S.text(CONTENT.outro, { x: W / 2, y: H * 0.40, anchor: 'c', size: sz('title') * 1.15, weight: 800, font: 'display', align: 'center', name: 'outro' });
  S.preset(t, (T.motion && T.motion.focal_pop) ? 'focal_pop' : 'pop', { at: 0.2 });
  S.sfx('ding', 0.3, -8);
  const arc = S.path(`M ${W / 2 - 150} ${H * 0.55} Q ${W / 2} ${H * 0.60} ${W / 2 + 150} ${H * 0.55}`, { stroke: 'accent', width: 10, name: 'outro-arc' });
  S.preset(arc, 'drawOn', { at: 0.65, dur: 0.65 });
});

V.captions(
  [{
    start: t4Start + 0.3,
    end: DUR - 0.3,
    words: CONTENT.captionWords.map((w, i) => ({ t: t4Start + 0.4 + i * 0.45, w })),
  }],
  { size: sz('caption'), active: 'accent', pop: 1.12, y: H * 0.78, weight: 800 },
);

// Audio hooks: uncomment once real files exist in assets/
// V.voice('assets/voice.mp3', { at: 0.2 });
// V.music('assets/bed.mp3', { gain: STYLE.audio.musicGainDb ?? -18, duck: STYLE.audio.duck });