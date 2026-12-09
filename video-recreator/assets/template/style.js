// STYLE: generated from universal style-blueprint.json by scaffold.py. Tune look values here, not in scenes.js.
const STYLE = {
  schemaVersion: '1.0.0',
  canvas: {
    width: 1920,
    height: 1080,
    fps: 30,
    duration: 17.4,
    safe: { l: 0.05, r: 0.05, t: 0.06, b: 0.08 },
    transparent: false,
    quantizeFps: null,
  },
  theme: {
    palette: {
      bg: '#0B1020',
      surface: '#141B2D',
      fg: '#F8FAFC',
      muted: '#94A3B8',
      accent: '#4ADE80',
      accent2: '#60A5FA',
      warn: '#F59E0B',
      danger: '#F87171',
    },
    fonts: { display: 'Inter', body: 'Inter', mono: 'DejaVu Sans Mono' },
    motion: {
      focal_pop:      { dur: 0.32, delay: 0.0, stagger: 0.08, ease: { type: 'cubic-bezier', bezier: [0.34, 1.50, 0.64, 1.0] }, properties: ['scale', 'opacity'], from: 0.0 },
      headline_enter: { dur: 0.45, delay: 0.0, stagger: 0.07, ease: { type: 'cubic-bezier', bezier: [0.33, 1.0, 0.68, 1.0] }, properties: ['translateY', 'opacity'], travelPct: { x: 0, y: -4.0 } },
      pop:            { dur: 0.32, ease: 'cubic-bezier(0.34, 1.5, 0.64, 1)' },
      riseIn:         { dur: 0.45, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', dist: 0.04 },
      slideInLeft:    { dur: 0.45, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', dist: 0.05 },
      fadeIn:         { dur: 0.40, ease: 'cubic-bezier(0.5, 1, 0.89, 1)' },
    },
    code: {},
  },
  type: { title: 0.085, body: 0.045, caption: 0.052, mono: 0.036 },
  sceneTransition: {
    type: 'fade',
    dur: 0.3,
    ease: { type: 'cubic-bezier', bezier: [0.4, 0.0, 0.2, 1.0] },
  },
  audio: { hasAudio: true, targetLufs: -16, musicGainDb: -18, duck: true },
  antiStyle: [],
};