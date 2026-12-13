/* engine.js (Skill 2: video-recreator) - deterministic, zero-dependency animation runtime.
 *
 * CONTRACT (read by render.py):
 *   window.__meta  = { width, height, fps, duration, transparent }
 *   window.__seek(t)  sets the ENTIRE frame for time t (seconds), synchronously & deterministically.
 *   window.__ready    Promise resolved when fonts & images are loaded
 *   window.__audio    [{ kind:'sfx'|'voice'|'music', src|name, at, gain, ... }]
 *   window.__lint(ts) layout diagnostics at sample times
 *
 * Supports ALL universal curve objects from style-blueprint.json v1.0.0:
 *   - { type: 'cubic-bezier', bezier: [x1,y1,x2,y2] }  or  'cubic-bezier(x1, y1, x2, y2)'
 *   - { type: 'spring', stiffness, damping, mass, overshoot_pct, settling_s }
 *   - { type: 'steps', count, jump_term }  or  'steps(6, end)'
 *   - { type: 'bounce', bounces, bounciness }
 * Plus true RGBA transparent stage mode (transparent: true or window.__ALPHA__).
 */
(function (global) {
  'use strict';

  /* ------------------------------------------------------------------ math + universal easing */
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, t) => a + (b - a) * t;

  function bezier(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
    const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const X = t => ((ax * t + bx) * t + cx) * t;
    const Y = t => ((ay * t + by) * t + cy) * t;
    const dX = t => (3 * ax * t + 2 * bx) * t + cx;
    return p => {
      if (p <= 0) return 0;
      if (p >= 1) return 1;
      let t = p;
      for (let i = 0; i < 8; i++) {
        const e = X(t) - p;
        if (Math.abs(e) < 1e-6) return Y(t);
        const d = dX(t);
        if (Math.abs(d) < 1e-6) break;
        t -= e / d;
      }
      let lo = 0, hi = 1;
      t = p;
      for (let i = 0; i < 40; i++) {
        const x = X(t);
        if (Math.abs(x - p) < 1e-6) break;
        if (x < p) lo = t; else hi = t;
        t = (lo + hi) / 2;
      }
      return Y(t);
    };
  }

  const backOut = s => p => 1 + (s + 1) * Math.pow(p - 1, 3) + s * Math.pow(p - 1, 2);
  const backIn = s => p => (s + 1) * p * p * p - s * p * p;
  const backInOut = s => {
    const c = s * 1.525;
    return p => p < 0.5
      ? (Math.pow(2 * p, 2) * ((c + 1) * 2 * p - c)) / 2
      : (Math.pow(2 * p - 2, 2) * ((c + 1) * (p * 2 - 2) + c) + 2) / 2;
  };

  function backForOvershoot(os) {
    let lo = 0, hi = 30;
    for (let i = 0; i < 60; i++) {
      const m = (lo + hi) / 2;
      (4 * m * m * m / (27 * (m + 1) * (m + 1)) < os) ? lo = m : hi = m;
    }
    return (lo + hi) / 2;
  }

  function springFromOvershoot(os) {
    if (os <= 0.0005) return p => 1 - Math.pow(1 - clamp(p), 4);
    const L = Math.log(os);
    const z = -L / Math.sqrt(Math.PI * Math.PI + L * L);
    const wd = Math.sqrt(1 - z * z);
    const Ts = 5.3 / z;
    const x = tau => 1 - Math.exp(-z * tau) * (Math.cos(wd * tau) + (z / wd) * Math.sin(wd * tau));
    const resid = 1 - x(Ts);
    return p => {
      const q = clamp(p);
      return x(q * Ts) + resid * q * q * (3 - 2 * q);
    };
  }

  function springFromPhysics(k, c, m = 1.0, settlingS = null) {
    const wn = Math.sqrt(Math.max(1e-3, k / Math.max(1e-3, m)));
    const z = c / (2 * Math.sqrt(Math.max(1e-3, k * m)));
    const T = settlingS && settlingS > 0 ? settlingS : (z < 1 ? 5.3 / Math.max(z * wn, 0.2) : 6.0 / wn);
    let evalAt;
    if (z < 0.999) {
      const wd = wn * Math.sqrt(1 - z * z);
      evalAt = t => 1 - Math.exp(-z * wn * t) * (Math.cos(wd * t) + (z * wn / wd) * Math.sin(wd * t));
    } else if (Math.abs(z - 1) <= 0.001) {
      evalAt = t => 1 - Math.exp(-wn * t) * (1 + wn * t);
    } else {
      const r1 = -wn * (z - Math.sqrt(z * z - 1));
      const r2 = -wn * (z + Math.sqrt(z * z - 1));
      evalAt = t => 1 - (r2 * Math.exp(r1 * t) - r1 * Math.exp(r2 * t)) / (r2 - r1);
    }
    const resid = 1 - evalAt(T);
    return p => {
      const q = clamp(p);
      return evalAt(q * T) + resid * q * q * (3 - 2 * q);
    };
  }

  function stepsEase(count, jumpTerm = 'end') {
    const n = Math.max(1, Math.round(count || 1));
    const jt = String(jumpTerm || 'end').toLowerCase().replace(/^jump-/, '');
    return p => {
      const q = clamp(p);
      if (q >= 1) return 1;
      if (jt === 'start') return Math.min(1, (Math.floor(q * n) + 1) / n);
      if (jt === 'both') return Math.min(1, (Math.floor(q * n) + 1) / (n + 1));
      if (jt === 'none') return n === 1 ? 0 : Math.floor(q * n) / (n - 1);
      return Math.floor(q * n) / n; // 'end'
    };
  }

  function makeBounce(bounces = 4, bounciness = 0.75) {
    const nB = Math.max(1, Math.round(bounces));
    const b = clamp(bounciness, 0, 1);
    if (nB === 4 && Math.abs(b - 0.75) < 1e-6) {
      return p => {
        p = clamp(p);
        const n = 7.5625, d = 2.75;
        if (p < 1 / d) return n * p * p;
        if (p < 2 / d) return n * (p -= 1.5 / d) * p + 0.75;
        if (p < 2.5 / d) return n * (p -= 2.25 / d) * p + 0.9375;
        return n * (p -= 2.625 / d) * p + 0.984375;
      };
    }
    // Monotone restitution mapping through (0 -> 0.15, 0.75 -> 0.50 [Penner], 1.0 -> 0.85)
    const r = b <= 0.75 ? (0.15 + (0.35 / 0.75) * b) : (0.50 + 1.4 * (b - 0.75));
    const widths = [1];
    for (let i = 1; i < nB; i++) widths.push(2 * Math.pow(r, i));
    const total = widths.reduce((a, b_) => a + b_, 0);
    const segs = [];
    let cur = 0;
    for (let i = 0; i < nB; i++) {
      const w = widths[i] / total;
      const amp = i === 0 ? 1 : Math.pow(r, 2 * i);
      segs.push({ t0: cur, t1: cur + w, w, amp, first: i === 0 });
      cur += w;
    }
    return p => {
      const q = clamp(p);
      if (q >= 1) return 1;
      for (const s of segs) {
        if (q <= s.t1) {
          if (s.first) { const u = q / s.w; return u * u; }
          const u = (q - s.t0) / s.w - 0.5;
          return 1 - s.amp * (1 - 4 * u * u);
        }
      }
      return 1;
    };
  }

  const outBounce = makeBounce(4, 0.75);
  const EASE = {
    linear: p => p,
    inQuad: p => p * p,
    outQuad: p => 1 - (1 - p) * (1 - p),
    inOutQuad: p => p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2,
    inCubic: p => p ** 3,
    outCubic: p => 1 - Math.pow(1 - p, 3),
    inOutCubic: p => p < 0.5 ? 4 * p ** 3 : 1 - Math.pow(-2 * p + 2, 3) / 2,
    inQuart: p => p ** 4,
    outQuart: p => 1 - Math.pow(1 - p, 4),
    inOutQuart: p => p < 0.5 ? 8 * p ** 4 : 1 - Math.pow(-2 * p + 2, 4) / 2,
    inQuint: p => p ** 5,
    outQuint: p => 1 - Math.pow(1 - p, 5),
    inOutQuint: p => p < 0.5 ? 16 * p ** 5 : 1 - Math.pow(-2 * p + 2, 5) / 2,
    inExpo: p => p === 0 ? 0 : Math.pow(2, 10 * p - 10),
    outExpo: p => p === 1 ? 1 : 1 - Math.pow(2, -10 * p),
    inOutExpo: p => p === 0 ? 0 : p === 1 ? 1 : p < 0.5 ? Math.pow(2, 20 * p - 10) / 2 : (2 - Math.pow(2, -20 * p + 10)) / 2,
    inSine: p => 1 - Math.cos(p * Math.PI / 2),
    outSine: p => Math.sin(p * Math.PI / 2),
    inOutSine: p => -(Math.cos(Math.PI * p) - 1) / 2,
    outBounce,
    inBounce: p => 1 - outBounce(1 - p),
    outElastic: p => p === 0 ? 0 : p === 1 ? 1 : Math.pow(2, -10 * p) * Math.sin((p * 10 - 0.75) * (2 * Math.PI) / 3) + 1,
    css: bezier(0.25, 0.1, 0.25, 1),
    ease: bezier(0.25, 0.1, 0.25, 1),
    easeIn: bezier(0.42, 0, 1, 1),
    easeOut: bezier(0, 0, 0.58, 1),
    easeInOut: bezier(0.42, 0, 0.58, 1),
  };

  /**
   * Resolve any ease spec:
   *  - Universal curve object: { type:'cubic-bezier'|'spring'|'steps'|'bounce', ... }
   *  - CSS strings: 'cubic-bezier(0.34, 1.5, 0.64, 1)', 'steps(6, end)', 'linear'
   *  - Legacy strings: 'outCubic', 'outBack:1.7', 'bezier:.2,.8,.2,1', 'spring:0.08'
   *  - 4-number array [x1,y1,x2,y2] or function
   */
  function getEase(spec) {
    if (typeof spec === 'function') return spec;
    if (Array.isArray(spec)) return bezier(...spec);
    if (spec == null) return EASE.outCubic;

    if (typeof spec === 'object') {
      const t = spec.type;
      if (t === 'cubic-bezier') {
        if (Array.isArray(spec.bezier) && spec.bezier.length === 4) return bezier(...spec.bezier);
        if (spec.css) return getEase(spec.css);
        return EASE.outCubic;
      }
      if (t === 'spring') {
        if (spec.stiffness != null && spec.damping != null) {
          return springFromPhysics(spec.stiffness, spec.damping, spec.mass || 1.0, spec.settling_s || null);
        }
        return springFromOvershoot((spec.overshoot_pct != null ? spec.overshoot_pct : 10) / 100);
      }
      if (t === 'steps') {
        return stepsEase(spec.count || 4, spec.jump_term || 'end');
      }
      if (t === 'bounce') {
        return makeBounce(spec.bounces || 4, spec.bounciness !== undefined ? spec.bounciness : 0.75);
      }
      if (spec.curve) return getEase(spec.curve);
      throw new Error('Unknown curve object: ' + JSON.stringify(spec));
    }

    const s = String(spec).trim();
    let m = s.match(/^cubic-bezier\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)$/i);
    if (m) return bezier(+m[1], +m[2], +m[3], +m[4]);
    m = s.match(/^steps\(\s*(\d+)\s*(?:,\s*([a-z-]+)\s*)?\)$/i);
    if (m) return stepsEase(+m[1], m[2] || 'end');

    const [name, arg] = s.split(':');
    const nums = (arg || '').split(',').map(Number);
    if (name === 'bezier') return bezier(...nums);
    if (name === 'spring') return springFromOvershoot(arg === undefined ? 0.1 : nums[0]);
    if (name === 'outBack') return backOut(arg === undefined ? 1.70158 : nums[0]);
    if (name === 'inBack') return backIn(arg === undefined ? 1.70158 : nums[0]);
    if (name === 'inOutBack') return backInOut(arg === undefined ? 1.70158 : nums[0]);
    if (name === 'bounce') return makeBounce(nums[0] || 4, nums[1] !== undefined && !isNaN(nums[1]) ? nums[1] : 0.75);
    if (EASE[name]) return EASE[name];
    throw new Error('Unknown ease "' + spec + '". Use cubic-bezier(...), steps(n, end), curve objects, or named eases.');
  }

  /* ------------------------------------------------------------------ color */
  function parseColor(c) {
    if (typeof c !== 'string') return null;
    c = c.trim();
    if (c === 'transparent') return [0, 0, 0, 0];
    let m = c.match(/^#([0-9a-f]{3,8})$/i);
    if (m) {
      let h = m[1];
      if (h.length === 3 || h.length === 4) h = h.split('').map(x => x + x).join('');
      const n = parseInt(h.slice(0, 6), 16);
      return [(n >> 16) & 255, (n >> 8) & 255, n & 255, h.length === 8 ? parseInt(h.slice(6), 16) / 255 : 1];
    }
    m = c.match(/^rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.]+))?\s*\)$/i);
    if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
    return null;
  }
  const isColor = v => typeof v === 'string' && parseColor(v) !== null;
  function lerpColor(a, b, t) {
    const A = parseColor(a), B = parseColor(b);
    if (!A || !B) return t < 0.5 ? a : b;
    const r = A.map((x, i) => lerp(x, B[i], t));
    return 'rgba(' + Math.round(r[0]) + ',' + Math.round(r[1]) + ',' + Math.round(r[2]) + ',' + r[3].toFixed(3) + ')';
  }
  const interp = (a, b, e) => (typeof a === 'number' && typeof b === 'number')
    ? lerp(a, b, e) : (isColor(a) && isColor(b)) ? lerpColor(a, b, e) : (e < 1 ? a : b);

  function rng(seed) {
    let a = seed >>> 0;
    return () => {
      a |= 0;
      a = a + 0x6D2B79F5 | 0;
      let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }

  /* ------------------------------------------------------------------ built-in motion presets */
  const DEFAULT_MOTION = {
    fadeIn:       { dur: 0.40, ease: 'cubic-bezier(0.5, 1, 0.89, 1)' },
    fadeOut:      { dur: 0.30, ease: 'cubic-bezier(0.11, 0, 0.5, 0)' },
    pop:          { dur: 0.32, ease: 'cubic-bezier(0.34, 1.5, 0.64, 1)' },
    popOut:       { dur: 0.22, ease: 'cubic-bezier(0.36, 0, 0.66, -0.56)' },
    riseIn:       { dur: 0.45, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', dist: 0.04 },
    dropIn:       { dur: 0.45, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', dist: 0.04 },
    slideInLeft:  { dur: 0.45, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', dist: 0.06 },
    slideInRight: { dur: 0.45, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', dist: 0.06 },
    scaleIn:      { dur: 0.40, ease: 'cubic-bezier(0.33, 1, 0.68, 1)', from: 0.9 },
    wipeIn:       { dur: 0.50, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' },
    drawOn:       { dur: 0.80, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' },
    typeOn:       { cps: 30 },
  };

  /* ------------------------------------------------------------------ Node */
  const BASE = { x: 0, y: 0, scale: 1, sx: 1, sy: 1, rot: 0, rotX: 0, rotY: 0, opacity: 1, blur: 0, reveal: 1, revealY: 1, draw: 1 };
  const ANCHOR = { tl: [0, 0], tc: [50, 0], tr: [100, 0], l: [0, 50], c: [50, 50], r: [100, 50], bl: [0, 100], bc: [50, 100], br: [100, 100] };

  class Node {
    constructor(scope, el, o = {}) {
      this.scope = scope;
      this.video = scope.video;
      this.el = el;
      this.name = o.name || '';
      this.base = Object.assign({}, BASE);
      for (const k of ['x', 'y', 'scale', 'sx', 'sy', 'rot', 'rotX', 'rotY', 'opacity', 'blur', 'reveal', 'revealY', 'draw']) {
        if (o[k] !== undefined) this.base[k] = o[k];
      }
      if (o.color !== undefined) this.base.color = scope.col(o.color);
      if (o.bg !== undefined) this.base.bg = scope.col(o.bg);
      this.tracks = {};
      this.windows = null;
      this.anchor = ANCHOR[o.anchor || 'tl'] || ANCHOR.tl;
      this.origin = o.origin || null;
      this.kind = o.kind || 'box';
      this.fullText = null;
      this.geoms = null;
      this.onFrame = null;
      this.persp = o.persp || 0;
      this.overlapOK = !!o.overlapOK;
      this.lintIgnore = !!o.lintIgnore;
      this.dirty = true;
      this.children = [];
      this.parentNode = o._parent || null;
      this.video.nodes.push(this);
      if (!o.bound) {
        el.style.position = 'absolute';
        el.style.left = '0px';
        el.style.top = '0px';
      }
      if (this.origin) el.style.transformOrigin = this.origin;
    }
    set(props) { for (const k in props) this.base[k] = props[k]; this.dirty = true; return this; }
    anim(props, o) { this.scope.anim(this, props, o); return this; }
    preset(name, o) { this.scope.preset(this, name, o); return this; }
    show(a, b) { (this.windows = this.windows || []).push([a, b === undefined ? Infinity : b]); return this; }
    on(fn) { this.onFrame = fn; return this; }
    box(o) { return this.scope._make('box', [o], this.el, this); }
    text(s, o) { return this.scope._make('text', [s, o], this.el, this); }
    words(s, o) { return this.scope._make('words', [s, o], this.el, this); }
    svg(m, o) { return this.scope._make('svg', [m, o], this.el, this); }
    path(d, o) { return this.scope._make('path', [d, o], this.el, this); }
    img(s, o) { return this.scope._make('img', [s, o], this.el, this); }
    group(o) { return this.scope._make('group', [o], this.el, this); }
    code(s, o) { return this.scope._make('code', [s, o], this.el, this); }
    canvas(o) { return this.scope._make('canvas', [o], this.el, this); }
    q(sel, o) { const e = this.el.querySelector(sel); if (!e) throw new Error('no element matches ' + sel); return this.scope.bind(e, o); }
    qa(sel, o) { return Array.from(this.el.querySelectorAll(sel)).map(e => this.scope.bind(e, o)); }
    _resolve() {
      for (const p in this.tracks) {
        const segs = this.tracks[p];
        segs.sort((a, b) => a.start - b.start);
        let prev = this.base[p];
        if (prev === undefined && p === 'chars') prev = 0;
        for (const s of segs) {
          if (s.from === undefined) s.from = prev === undefined ? s.to : prev;
          prev = s.to;
        }
      }
      this.dirty = false;
    }
    val(p, t) {
      const segs = this.tracks[p];
      if (!segs) return this.base[p];
      if (t < segs[0].start) return segs[0].from;
      let seg = segs[0];
      for (let i = 0; i < segs.length; i++) {
        if (segs[i].start <= t) seg = segs[i]; else break;
      }
      const q = seg.dur <= 0 ? 1 : clamp((t - seg.start) / seg.dur);
      return interp(seg.from, seg.to, seg.ease(q));
    }
    visibleAt(t) { if (!this.windows) return true; return this.windows.some(w => t >= w[0] && t < w[1]); }
    render(t) {
      if (this.dirty) this._resolve();
      const el = this.el, st = el.style;
      if (!this.visibleAt(t)) { st.visibility = 'hidden'; return; }
      if (st.visibility === 'hidden' && !this.keepHidden) st.visibility = '';
      const v = p => this.val(p, t);
      const s = v('scale'), sx = v('sx') * s, sy = v('sy') * s;
      let tr = 'translate(' + v('x') + 'px,' + v('y') + 'px)';
      if (this.anchor[0] || this.anchor[1]) tr += ' translate(' + (-this.anchor[0]) + '%,' + (-this.anchor[1]) + '%)';
      const r = v('rot'); if (r) tr += ' rotate(' + r + 'deg)';
      const rx = v('rotX'), ry = v('rotY');
      if (rx || ry) tr = 'perspective(' + (this.persp || 1400) + 'px) ' + tr + ' rotateX(' + rx + 'deg) rotateY(' + ry + 'deg)';
      if (sx !== 1 || sy !== 1) tr += ' scale(' + sx + ',' + sy + ')';
      st.transform = tr;
      st.opacity = v('opacity');
      const b = v('blur');
      st.filter = b > 0.01 ? 'blur(' + b + 'px)' : '';
      const rv = v('reveal'), rY = v('revealY');
      st.clipPath = (rv < 1 || rY < 1) ? 'inset(0 ' + ((1 - rv) * 100) + '% ' + ((1 - rY) * 100) + '% 0)' : '';
      if ('draw' in this.tracks || this.base.draw !== 1) {
        const d = v('draw'), gs = this.geoms || (el.getTotalLength ? [el] : []);
        for (const g of gs) {
          const L = g.__len || (g.__len = g.getTotalLength());
          g.style.strokeDasharray = L;
          g.style.strokeDashoffset = L * (1 - d);
        }
      }
      if (this.fullText !== null && ('chars' in this.tracks)) {
        const full = this.fullText, n = Math.max(0, Math.min(full.length, Math.floor(v('chars') + 1e-6)));
        const blink = this.caret ? (n < full.length || Math.floor(t * 2) % 2 === 0) : false;
        this.typed.textContent = full.slice(0, n) + (blink ? this.caret : '');
        this.rest.textContent = full.slice(n);
      }
      if ('color' in this.tracks) st.color = v('color');
      if ('bg' in this.tracks) st.background = v('bg');
      if (this.counter && ('count' in this.tracks || this.base.count !== undefined)) el.textContent = this.counter(v('count'));
      for (const p in this.tracks) {
        const c = p.charAt(0);
        if (c !== '@' && c !== '$') continue;
        const val = v(p), name = p.slice(1);
        if (c === '@') el.setAttribute(name, val);
        else el.style[name] = typeof val === 'number' ? val + 'px' : val;
      }
      for (const p in this.base) {
        const c = p.charAt(0);
        if ((c === '@' || c === '$') && !(p in this.tracks)) {
          const val = this.base[p], name = p.slice(1);
          if (c === '@') el.setAttribute(name, val);
          else el.style[name] = typeof val === 'number' ? val + 'px' : val;
        }
      }
      if (this.onFrame) this.onFrame(t, this);
    }
  }

  /* ------------------------------------------------------------------ syntax highlighter */
  const KW = {
    py: 'def class return if elif else for while in not and or import from as with try except finally raise yield lambda pass break continue None True False is async await',
    js: 'const let var function return if else for while of in new class extends import from export default async await try catch finally throw typeof null true false undefined this switch case break continue',
  };
  function highlight(line, lang, T) {
    const kw = new Set((KW[lang] || KW.js).split(' ')), out = [];
    let i = 0;
    const push = (s, c) => out.push([s, c]);
    while (i < line.length) {
      const rest = line.slice(i);
      let m;
      if ((lang === 'py' && (m = rest.match(/^#.*/))) || (lang !== 'py' && (m = rest.match(/^\/\/.*/)))) { push(m[0], T.comment); i += m[0].length; }
      else if ((m = rest.match(/^("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)/))) { push(m[0], T.string); i += m[0].length; }
      else if ((m = rest.match(/^\d+(\.\d+)?/))) { push(m[0], T.number); i += m[0].length; }
      else if ((m = rest.match(/^[A-Za-z_$][\w$]*/))) {
        const w = m[0], next = line[i + w.length];
        push(w, kw.has(w) ? T.keyword : next === '(' ? T.function : /^[A-Z]/.test(w) ? T.type : T.text);
        i += w.length;
      } else {
        push(rest[0], /[{}()[\],.:;=+\-*/<>!&|]/.test(rest[0]) ? T.punct : T.text);
        i += 1;
      }
    }
    return out;
  }
  const CODE_THEME = { text: '#E6EDF3', keyword: '#FF7B72', string: '#A5D6FF', number: '#79C0FF', comment: '#8B949E', function: '#D2A8FF', type: '#FFA657', punct: '#C9D1D9', lineno: '#6E7681', bg: '#0D1117' };

  /* ------------------------------------------------------------------ Scope */
  class Scope {
    constructor(video, t0, rootEl, parentScope) {
      this.video = video;
      this.t0 = t0;
      this.root = rootEl;
      this.parent = parentScope || null;
      this.W = video.W;
      this.H = video.H;
      this.theme = video.theme;
    }
    col(c) { return this.video.col(c); }
    font(f) { return this.video.font(f); }
    anim(node, props, o = {}) {
      const start = this.t0 + (o.at || 0) + (o.delay || 0);
      const dur = o.dur === undefined ? 0.5 : o.dur;
      const ease = getEase(o.ease);
      for (const p in props) {
        const rs = x => typeof x === 'string' ? this.col(x) : x;
        const v = props[p];
        const from = Array.isArray(v) ? rs(v[0]) : undefined;
        const to = Array.isArray(v) ? rs(v[1]) : rs(v);
        (node.tracks[p] = node.tracks[p] || []).push({ start, dur, from, to, ease });
      }
      node.dirty = true;
      return node;
    }
    preset(node, name, o = {}) {
      const custom = this.theme.motion && this.theme.motion[name];
      if (!DEFAULT_MOTION[name] && !custom) throw new Error('Unknown motion preset "' + name + '"');
      const M = Object.assign({}, DEFAULT_MOTION[name] || {}, custom || {}, o);
      const a = { at: M.at || 0, delay: M.delay || 0, dur: M.dur, ease: o.ease || o.curve || M.ease || M.curve };
      const b = node.base;
      const dW = (M.dist || 0) * this.W, dH = (M.dist || 0) * this.H;
      switch (name) {
        case 'fadeIn': this.anim(node, { opacity: [0, b.opacity] }, a); break;
        case 'fadeOut': this.anim(node, { opacity: [b.opacity, 0] }, a); break;
        case 'pop': this.anim(node, { scale: [M.from === undefined ? 0 : M.from, b.scale], opacity: [0, b.opacity] }, a); break;
        case 'popOut': this.anim(node, { scale: [b.scale, 0], opacity: [b.opacity, 0] }, a); break;
        case 'riseIn': this.anim(node, { y: [b.y + dH, b.y], opacity: [0, b.opacity] }, a); break;
        case 'dropIn': this.anim(node, { y: [b.y - dH, b.y], opacity: [0, b.opacity] }, a); break;
        case 'slideInLeft': this.anim(node, { x: [b.x - dW, b.x], opacity: [0, b.opacity] }, a); break;
        case 'slideInRight': this.anim(node, { x: [b.x + dW, b.x], opacity: [0, b.opacity] }, a); break;
        case 'scaleIn': this.anim(node, { scale: [M.from === undefined ? 0.9 : M.from, b.scale], opacity: [0, b.opacity] }, a); break;
        case 'wipeIn': this.anim(node, { reveal: [0, 1] }, a); break;
        case 'drawOn': this.anim(node, { draw: [0, 1] }, a); break;
        case 'typeOn': {
          if (node.fullText === null) throw new Error('typeOn needs a text node');
          const n = node.fullText.length;
          this.anim(node, { chars: [0, n] }, { at: a.at, delay: a.delay, dur: M.dur || n / (M.cps || 30), ease: 'linear' });
          break;
        }
        default: {
          // Supports both { from:{...}, to:{...} } and universal blueprint presets ({ properties, travelPct, from })
          const props = {};
          if (M.from && typeof M.from === 'object') {
            const f = M.from, t = M.to || {};
            for (const k of new Set([...Object.keys(f), ...Object.keys(t)])) {
              props[k] = [f[k] !== undefined ? f[k] : b[k], t[k] !== undefined ? t[k] : b[k]];
            }
          } else {
            const list = Array.isArray(M.properties) ? M.properties : [];
            const tp = M.travelPct || {};
            if (list.includes('opacity') || list.length === 0) props.opacity = [0, b.opacity];
            if (list.includes('scale') || typeof M.from === 'number') props.scale = [typeof M.from === 'number' ? M.from : 0, b.scale];
            if (list.includes('translateX') || tp.x) props.x = [b.x - ((tp.x || 0) / 100) * this.W, b.x];
            if (list.includes('translateY') || tp.y) props.y = [b.y - ((tp.y || 0) / 100) * this.H, b.y];
            if (list.includes('reveal') || list.includes('clip')) props.reveal = [0, 1];
            if (list.includes('draw')) props.draw = [0, 1];
          }
          this.anim(node, props, a);
        }
      }
      return node;
    }
    stagger(nodes, name, o = {}) {
      const custom = this.theme.motion && this.theme.motion[name];
      const gap = o.gap !== undefined ? o.gap : (custom && custom.stagger !== undefined ? custom.stagger : 0.07);
      nodes.forEach((n, i) => this.preset(n, name, Object.assign({}, o, { at: (o.at || 0) + i * gap })));
      return nodes;
    }
    on(fn) { this.video._frameHooks.push(t => { const l = t - this.t0; if (l >= -1e-9) fn(l, t); }); }
    sfx(name, at = 0, gain) { this.video.sfx(name, this.t0 + at, gain); }

    _make(kind, args, parentEl, parentNode) {
      const V = this.video, doc = document;
      let el, node;
      const o = Object.assign({}, (args[kind === 'text' || kind === 'words' || kind === 'svg' || kind === 'path' || kind === 'img' || kind === 'code' ? 1 : 0]) || {});
      o._parent = parentNode || this.cam || null;
      const px = v => typeof v === 'number' ? v + 'px' : v;
      const common = (e, opts) => {
        if (opts.w !== undefined) e.style.width = px(opts.w);
        if (opts.h !== undefined) e.style.height = px(opts.h);
        if (opts.bg) e.style.background = this.col(opts.bg);
        if (opts.grad) e.style.background = opts.grad;
        if (opts.radius !== undefined) e.style.borderRadius = px(opts.radius);
        // Fixed token regex: supports palette role names with digits/hyphens like accent2
        if (opts.border) e.style.border = opts.border.replace(/(#[0-9a-fA-F]{3,8}|\b[a-zA-Z][\w-]*\b)$/, m => this.col(m));
        if (opts.shadow) e.style.boxShadow = opts.shadow;
        if (opts.pad !== undefined) e.style.padding = px(opts.pad);
        if (opts.css) Object.assign(e.style, opts.css);
      };
      const fontCss = (e, opts) => {
        e.style.fontFamily = this.font(opts.font || 'body');
        e.style.fontSize = px(opts.size || 48);
        e.style.fontWeight = opts.weight || 400;
        e.style.color = this.col(opts.color || 'fg');
        e.style.lineHeight = opts.lh || 1.15;
        e.style.textAlign = opts.align || 'left';
        if (opts.ls !== undefined) e.style.letterSpacing = px(opts.ls);
        if (opts.italic) e.style.fontStyle = 'italic';
        if (opts.upper) e.style.textTransform = 'uppercase';
        if (opts.textShadow) e.style.textShadow = opts.textShadow;
        if (opts.stroke) {
          e.style.webkitTextStroke = opts.stroke[0] + 'px ' + this.col(opts.stroke[1]);
          e.style.paintOrder = 'stroke fill';
        }
        e.style.whiteSpace = opts.w !== undefined ? 'pre-wrap' : 'pre';
      };

      if (kind === 'group') {
        el = doc.createElement('div');
        node = new Node(this, el, Object.assign({ kind }, o));
        el.style.width = '0px';
        el.style.height = '0px';
      } else if (kind === 'box') {
        el = doc.createElement('div');
        common(el, o);
        node = new Node(this, el, Object.assign({ kind }, o));
      } else if (kind === 'text') {
        el = doc.createElement('div');
        fontCss(el, o);
        common(el, o);
        const str = String(args[0]);
        const typed = doc.createElement('span'), rest = doc.createElement('span');
        rest.style.visibility = 'hidden';
        typed.textContent = str;
        el.appendChild(typed);
        el.appendChild(rest);
        node = new Node(this, el, Object.assign({ kind, anchor: 'tl' }, o));
        node.fullText = str;
        node.typed = typed;
        node.rest = rest;
        node.caret = o.caret ? (o.caret === true ? '\u258C' : o.caret) : null;
        V._texts.push(node);
      } else if (kind === 'words') {
        el = doc.createElement('div');
        fontCss(el, o);
        common(el, o);
        el.style.whiteSpace = 'normal';
        el.style.display = 'flex';
        el.style.flexWrap = 'wrap';
        el.style.justifyContent = { center: 'center', right: 'flex-end', left: 'flex-start' }[o.align || 'left'];
        el.style.columnGap = px(o.gap === undefined ? (o.size || 48) * 0.28 : o.gap);
        if (o.w === undefined) el.style.width = px(V.W * 0.8);
        node = new Node(this, el, Object.assign({ kind, anchor: 'tl' }, o));
        node.words = [];
        String(args[0]).split(/\s+/).filter(Boolean).forEach(w => {
          const s = doc.createElement('span');
          s.textContent = w;
          s.style.display = 'inline-block';
          s.style.whiteSpace = 'pre';
          el.appendChild(s);
          const n = new Node(this, s, { kind: 'word', name: (o.name || 'words') + ':' + w, lintIgnore: true, _parent: node });
          n.el.style.position = 'relative';
          n.el.style.left = '';
          n.el.style.top = '';
          node.words.push(n);
        });
        V._texts.push(node);
      } else if (kind === 'svg') {
        el = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
        el.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
        el.style.overflow = 'visible';
        if (o.w !== undefined) el.setAttribute('width', o.w);
        if (o.h !== undefined) el.setAttribute('height', o.h);
        if (o.viewBox) el.setAttribute('viewBox', o.viewBox);
        if (o.w === undefined) { el.setAttribute('width', 1); el.setAttribute('height', 1); }
        el.innerHTML = args[0];
        node = new Node(this, el, Object.assign({ kind, origin: o.origin || '0 0' }, o));
        node.geoms = Array.from(el.querySelectorAll('path,line,polyline,polygon,circle,ellipse,rect'));
      } else if (kind === 'path') {
        el = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
        el.setAttribute('width', 1);
        el.setAttribute('height', 1);
        el.style.overflow = 'visible';
        const p = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
        p.setAttribute('d', args[0]);
        p.setAttribute('fill', o.fill ? this.col(o.fill) : 'none');
        p.setAttribute('stroke', this.col(o.stroke || 'fg'));
        p.setAttribute('stroke-width', o.width || 4);
        p.setAttribute('stroke-linecap', o.cap || 'round');
        p.setAttribute('stroke-linejoin', o.join || 'round');
        el.appendChild(p);
        node = new Node(this, el, Object.assign({ kind, origin: o.origin || '0 0' }, o));
        node.geoms = [p];
      } else if (kind === 'img') {
        el = doc.createElement('img');
        el.style.objectFit = o.fit || 'cover';
        common(el, o);
        el.draggable = false;
        V._loading.push(new Promise(res => { el.onload = res; el.onerror = () => { console.warn('image failed: ' + args[0]); res(); }; }));
        el.src = args[0];
        node = new Node(this, el, Object.assign({ kind }, o));
      } else if (kind === 'code') {
        const T = Object.assign({}, CODE_THEME, V.theme.code || {}, o.theme || {});
        const lines = String(args[0]).replace(/\n$/, '').split('\n');
        const lang = o.lang || 'py';
        el = doc.createElement('div');
        el.style.fontFamily = this.font(o.font || 'mono');
        el.style.fontSize = px(o.size || 34);
        el.style.lineHeight = o.lh || 1.5;
        el.style.whiteSpace = 'pre';
        el.style.background = T.bg;
        el.style.padding = px(o.pad === undefined ? 36 : o.pad);
        el.style.borderRadius = px(o.radius === undefined ? 18 : o.radius);
        el.style.color = T.text;
        el.style.boxShadow = o.shadow !== undefined ? o.shadow : '0 20px 60px rgba(0,0,0,.45)';
        if (o.w !== undefined) el.style.width = px(o.w);
        node = new Node(this, el, Object.assign({ kind }, o));
        node.lines = [];
        lines.forEach((ln, i) => {
          const row = doc.createElement('div');
          row.style.display = 'flex';
          row.style.position = 'relative';
          if (o.lineNumbers) {
            const n = doc.createElement('span');
            n.textContent = String(i + 1).padStart(String(lines.length).length, ' ') + '  ';
            n.style.color = T.lineno;
            row.appendChild(n);
          }
          const body = doc.createElement('span');
          highlight(ln, lang, T).forEach(([s, c]) => {
            const sp = doc.createElement('span');
            sp.textContent = s;
            sp.style.color = c;
            body.appendChild(sp);
          });
          if (!ln) body.textContent = ' ';
          row.appendChild(body);
          el.appendChild(row);
          const lnode = new Node(this, row, { kind: 'codeline', name: 'line' + (i + 1), lintIgnore: true, _parent: node });
          lnode.el.style.position = 'relative';
          node.lines.push(lnode);
        });
        node.fullText = null;
      } else if (kind === 'canvas') {
        el = doc.createElement('canvas');
        el.width = o.w || V.W;
        el.height = o.h || V.H;
        el.style.width = px(el.width);
        el.style.height = px(el.height);
        common(el, Object.assign({}, o, { w: undefined, h: undefined }));
        node = new Node(this, el, Object.assign({ kind }, o));
        const ctx = el.getContext('2d'), draw = o.draw, t0 = this.t0;
        node.onFrame = t => { ctx.clearRect(0, 0, el.width, el.height); if (draw) draw(ctx, t - t0, el.width, el.height); };
      } else {
        throw new Error('unknown node kind ' + kind);
      }

      (parentEl || this.root).appendChild(el);
      if (parentNode) parentNode.children.push(node);
      if (o.anchor && kind !== 'group') node.anchor = ANCHOR[o.anchor] || node.anchor;
      return node;
    }
    box(o) { return this._make('box', [o]); }
    text(s, o) { return this._make('text', [s, o]); }
    words(s, o) { return this._make('words', [s, o]); }
    svg(m, o) { return this._make('svg', [m, o]); }
    path(d, o) { return this._make('path', [d, o]); }
    img(s, o) { return this._make('img', [s, o]); }
    group(o) { return this._make('group', [o]); }
    code(s, o) { return this._make('code', [s, o]); }
    canvas(o) { return this._make('canvas', [o]); }
    bind(el, o = {}) { return new Node(this, el, Object.assign({ kind: 'bound', bound: true, lintIgnore: true }, o)); }
    counter(o = {}) {
      const f = o.fmt || {}, dec = f.decimals || 0;
      const fmt = v => (f.prefix || '') + (f.sep === false ? v.toFixed(dec) : Number(v.toFixed(dec)).toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec })) + (f.suffix || '');
      const n = this.text(fmt(o.from || 0), o);
      n.counter = fmt;
      n.base.count = o.from || 0;
      return n;
    }
  }

  /* ------------------------------------------------------------------ Video */
  class Video extends Scope {
    constructor(o) {
      const W = o.width || 1920, H = o.height || 1080;
      const transparent = !!(o.transparent || global.__ALPHA__);
      const stage = document.createElement('div');
      stage.id = 'stage';
      super({ W, H, theme: o.theme || {}, nodes: [], _texts: [], _loading: [], _frameHooks: [] }, 0, stage, null);
      this.video = this;
      this.W = W;
      this.H = H;
      this.fps = o.fps || 30;
      this.duration = o.duration || 10;
      this.transparent = transparent;
      this.quantizeFps = o.quantizeFps || null;
      this.theme = o.theme || {};
      this.nodes = [];
      this._texts = [];
      this._loading = [];
      this._frameHooks = [];
      this.scenes = [];
      this.audio = [];
      this.stage = stage;
      this.safe = o.safe || { l: 0.04, r: 0.04, t: 0.04, b: 0.04 };
      this._cursor = 0;
      this.rng = rng;

      document.documentElement.style.background = transparent ? 'transparent' : '#000';
      document.body.style.margin = '0';
      document.body.style.overflow = 'hidden';
      document.body.style.background = transparent
        ? (global.__RENDER__ ? 'transparent' : 'repeating-conic-gradient(#262a34 0% 25%, #1c1f28 0% 50%) 50% / 24px 24px')
        : '#000';

      const bgFill = transparent ? 'transparent' : this.col(o.background || 'bg');
      stage.style.cssText = 'position:absolute;left:0;top:0;width:' + W + 'px;height:' + H + 'px;overflow:hidden;transform-origin:0 0;background:' + bgFill;
      document.body.appendChild(stage);
      this.bgEl = stage;

      global.__meta = { width: W, height: H, fps: this.fps, duration: this.duration, transparent };
      global.__audio = this.audio;
      global.__seek = t => this.seek(t);
      global.__lint = ts => this.lint(ts);
      global.__ready = Promise.all([document.fonts ? document.fonts.ready : null, new Promise(r => setTimeout(r, 0))]).then(() => Promise.all(this._loading));
      this._fit();
      window.addEventListener('resize', () => this._fit());
      this._setupPlayer();
    }
    col(c) { if (c == null) return c; const p = this.theme.palette || {}; return Object.prototype.hasOwnProperty.call(p, c) ? p[c] : c; }
    font(f) {
      const F = this.theme.fonts || {};
      const name = Object.prototype.hasOwnProperty.call(F, f) ? F[f] : f;
      const quoted = /[,]/.test(name) ? name : '"' + name + '"';
      if (f === 'mono' || /mono|code|consolas|courier|menlo/i.test(name)) {
        return quoted + ', "JetBrains Mono", "Consolas", "DejaVu Sans Mono", monospace';
      }
      if (f === 'serif') {
        return quoted + ', "Georgia", "DejaVu Serif", serif';
      }
      return quoted + ', "Inter", "DejaVu Sans", sans-serif';
    }
    _fit() {
      const k = Math.min(innerWidth / this.W, innerHeight / this.H);
      this.k = k;
      this.stage.style.transform = 'scale(' + k + ')';
      if (!global.__RENDER__) {
        this.stage.style.left = (innerWidth - this.W * k) / 2 + 'px';
        this.stage.style.top = (innerHeight - this.H * k) / 2 + 'px';
      }
    }
    scene(o, fn) {
      const at = o.at !== undefined ? o.at : this._cursor;
      const dur = o.dur;
      const root = document.createElement('div');
      root.style.cssText = 'position:absolute;left:0;top:0;width:' + this.W + 'px;height:' + this.H + 'px;overflow:hidden;';
      if (o.bg && !this.transparent) root.style.background = this.col(o.bg);
      const cam = document.createElement('div');
      cam.style.cssText = 'position:absolute;left:0;top:0;width:' + this.W + 'px;height:' + this.H + 'px;transform-origin:50% 50%;';
      root.appendChild(cam);
      this.stage.appendChild(root);

      const S = new Scope(this, at, cam, this);
      S.name = o.name || ('scene' + this.scenes.length);
      S.dur = dur;
      S.at = at;
      S.rootNode = new Node(S, root, { kind: 'scene', name: S.name });
      S.rootNode.lintIgnore = true;
      S.cam = new Node(S, cam, { kind: 'camera', name: S.name + ':camera', origin: '50% 50%', _parent: S.rootNode });
      S.cam.lintIgnore = true;
      S.rootNode.windows = [[at, at + dur]];

      const td = o.transDur === undefined ? 0.3 : o.transDur;
      const te = o.transEase || 'cubic-bezier(0.33, 1, 0.68, 1)';
      const T = {
        fade: n => this.anim(n, { opacity: [0, 1] }, { at, dur: td, ease: o.transEase || 'cubic-bezier(0.5, 1, 0.89, 1)' }),
        slideLeft: n => this.anim(n, { x: [this.W * 0.08, 0], opacity: [0, 1] }, { at, dur: td, ease: te }),
        slideRight: n => this.anim(n, { x: [-this.W * 0.08, 0], opacity: [0, 1] }, { at, dur: td, ease: te }),
        slideUp: n => this.anim(n, { y: [this.H * 0.08, 0], opacity: [0, 1] }, { at, dur: td, ease: te }),
        zoomIn: n => this.anim(n, { scale: [1.12, 1], opacity: [0, 1] }, { at, dur: td, ease: te }),
        wipe: n => this.anim(n, { reveal: [0, 1] }, { at, dur: td, ease: o.transEase || 'cubic-bezier(0.65, 0, 0.35, 1)' }),
      };
      const TO = {
        fade: n => this.anim(n, { opacity: [1, 0] }, { at: at + dur - td, dur: td, ease: 'cubic-bezier(0.11, 0, 0.5, 0)' }),
        zoomOut: n => this.anim(n, { scale: [1, 0.92], opacity: [1, 0] }, { at: at + dur - td, dur: td, ease: 'cubic-bezier(0.32, 0, 0.67, 0)' }),
      };
      if (o.in && o.in !== 'cut') { if (!T[o.in]) throw new Error('unknown scene transition in:' + o.in); T[o.in](S.rootNode); }
      if (o.out && o.out !== 'cut') { if (!TO[o.out]) throw new Error('unknown scene transition out:' + o.out); TO[o.out](S.rootNode); }
      this.scenes.push(S);
      this._cursor = at + dur - (o.overlap || 0);
      global.__scenes = this.scenes.map(x => ({ name: x.name, at: x.at, dur: x.dur }));
      if (fn) fn(S);
      return S;
    }
    sfx(name, at, gain) { this.audio.push({ kind: 'sfx', name, at, gain: gain || 0 }); }
    voice(src, o = {}) { this.audio.push(Object.assign({ kind: 'voice', src, at: 0, gain: 0 }, o)); }
    music(src, o = {}) { this.audio.push(Object.assign({ kind: 'music', src, at: 0, gain: -18, duck: true }, o)); }
    captions(chunks, o = {}) {
      const size = o.size || this.H * 0.055;
      const y = o.y === undefined ? this.H * 0.78 : o.y;
      const popEase = o.popEase || (this.theme.motion && (this.theme.motion.focal_pop || this.theme.motion.pop) ? (this.theme.motion.focal_pop || this.theme.motion.pop).ease : 'cubic-bezier(0.34, 1.5, 0.64, 1)');
      chunks.forEach((c, ci) => {
        const tokens = c.words.map(w => String(w.w || '').trim()).filter(Boolean);
        if (!tokens.length) return;
        const g = this._make('group', [{ x: this.W / 2, y, name: 'caption' + ci }], this.stage);
        g.windows = [[c.start, c.end]];
        const maxW = o.maxW || this.W * 0.8;
        const row = this._make('words', [tokens.join(' '), {
          size, weight: o.weight || 800, font: o.font || 'display', color: o.color || 'fg', align: 'center',
          w: maxW, upper: o.upper, bg: o.bg, pad: o.pad, radius: o.radius,
          textShadow: o.textShadow !== undefined ? o.textShadow : '0 4px 16px rgba(0,0,0,.55)',
          stroke: o.stroke, name: 'caption-text' + ci, x: 0, y: 0, anchor: 'tc',
        }], g.el, g);
        row.windows = null;
        row.base.x = -maxW / 2;
        row.anchor = [0, 0];
        let wi = 0;
        c.words.forEach((w, i) => {
          const subCount = String(w.w || '').trim().split(/\s+/).filter(Boolean).length;
          const next = i + 1 < c.words.length ? c.words[i + 1].t : c.end;
          const span = Math.max(0.02, next - w.t);
          const colorIn = Math.min(0.06, span * 0.4);
          for (let k = 0; k < subCount && wi < row.words.length; k++, wi++) {
            const n = row.words[wi];
            if (o.active) {
              this.anim(n, { color: [this.col(o.color || 'fg'), this.col(o.active)] }, { at: w.t, dur: colorIn, ease: 'linear' });
              this.anim(n, { color: [this.col(o.active), this.col(o.color || 'fg')] }, { at: next, dur: 0.01, ease: 'linear' });
            }
            if (o.pop) {
              const pIn = Math.min(0.10, span * 0.45);
              const pOut = Math.min(0.10, span * 0.45);
              this.anim(n, { scale: [1, o.pop] }, { at: w.t, dur: pIn, ease: popEase });
              this.anim(n, { scale: [o.pop, 1] }, { at: Math.max(next - pOut, w.t + pIn), dur: pOut, ease: 'cubic-bezier(0.5, 1, 0.89, 1)' });
            }
          }
        });
      });
    }
    seek(t) {
      const qt = this.quantizeFps ? Math.floor(t * this.quantizeFps + 1e-6) / this.quantizeFps : t;
      for (const n of this.nodes) n.render(qt);
      for (const h of this._frameHooks) h(qt);
      return null;
    }
    lint(ts) {
      const issues = [], sc = this.k || 1, W = this.W, H = this.H, S = this.safe;
      const stageRect = this.stage.getBoundingClientRect();
      for (const t of ts) {
        const qt = this.quantizeFps ? Math.floor(t * this.quantizeFps + 1e-6) / this.quantizeFps : t;
        this.seek(t);
        const boxes = [];
        for (const n of this._texts) {
          if (n.lintIgnore) continue;
          let e = n.el, op = 1, hidden = false;
          while (e && e !== this.stage) {
            const cs = getComputedStyle(e);
            if (cs.visibility === 'hidden' || cs.display === 'none') { hidden = true; break; }
            op *= parseFloat(cs.opacity);
            e = e.parentElement;
          }
          if (hidden || op < 0.35) continue;
          // Compute cumulative node + ancestor scale (handles scale === 0 properly without || 1 bug)
          let effScale = 1;
          let cur = n;
          while (cur) {
            const sv = cur.val ? cur.val('scale', qt) : 1;
            const sy = cur.val ? cur.val('sy', qt) : 1;
            effScale *= (sv === undefined ? 1 : sv) * (sy === undefined ? 1 : sy);
            cur = cur.parentNode;
          }
          if (Math.abs(effScale) < 0.05) continue;
          const r = n.el.getBoundingClientRect();
          if (r.width < 1 || r.height < 1) continue;
          const b = { x: (r.left - stageRect.left) / sc, y: (r.top - stageRect.top) / sc, w: r.width / sc, h: r.height / sc };
          const name = n.name || (n.fullText || '').slice(0, 24);
          const sizePx = parseFloat(getComputedStyle(n.el).fontSize) * Math.abs(effScale);
          if (b.w * b.h > 0 && (b.x < -1 || b.y < -1 || b.x + b.w > W + 1 || b.y + b.h > H + 1)) {
            issues.push({ t, type: 'off-canvas', node: name, box: b });
          } else if (b.x < W * S.l - 1 || b.y < H * S.t - 1 || b.x + b.w > W * (1 - S.r) + 1 || b.y + b.h > H * (1 - S.b) + 1) {
            issues.push({ t, type: 'outside-safe-area', node: name, box: b });
          }
          if (sizePx < H * 0.02) issues.push({ t, type: 'tiny-text', node: name, px: Math.round(sizePx) });
          boxes.push({ n, b, name });
        }
        for (let i = 0; i < boxes.length; i++) {
          for (let j = i + 1; j < boxes.length; j++) {
            const A = boxes[i], B = boxes[j];
            if (A.n.overlapOK || B.n.overlapOK) continue;
            if (A.n.el.contains(B.n.el) || B.n.el.contains(A.n.el)) continue;
            const ix = Math.max(0, Math.min(A.b.x + A.b.w, B.b.x + B.b.w) - Math.max(A.b.x, B.b.x));
            const iy = Math.max(0, Math.min(A.b.y + A.b.h, B.b.y + B.b.h) - Math.max(A.b.y, B.b.y));
            const frac = (ix * iy) / Math.min(A.b.w * A.b.h, B.b.w * B.b.h);
            if (frac > 0.2) issues.push({ t, type: 'text-overlap', node: A.name + ' x ' + B.name, overlap_pct: Math.round(frac * 100) });
          }
        }
      }
      return issues;
    }
    _setupPlayer() {
      if (global.__RENDER__) return;
      const bar = document.createElement('div');
      bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;display:flex;gap:12px;align-items:center;padding:10px 16px;background:rgba(0,0,0,.65);color:#fff;font:14px sans-serif;z-index:9999';
      const btn = document.createElement('button'), rg = document.createElement('input'), lab = document.createElement('span');
      btn.textContent = 'Pause';
      rg.type = 'range'; rg.min = 0; rg.max = 1000; rg.value = 0; rg.style.flex = '1';
      bar.append(btn, rg, lab);
      document.body.appendChild(bar);
      let playing = true, t = 0, last = performance.now();
      const draw = () => { this.seek(t); rg.value = (t / this.duration) * 1000; lab.textContent = t.toFixed(2) + ' / ' + this.duration.toFixed(2) + ' s'; };
      btn.onclick = () => { playing = !playing; btn.textContent = playing ? 'Pause' : 'Play'; last = performance.now(); };
      rg.oninput = () => { t = (rg.value / 1000) * this.duration; playing = false; btn.textContent = 'Play'; draw(); };
      const loop = now => { if (playing) { t += (now - last) / 1000; if (t >= this.duration) t = 0; draw(); } last = now; requestAnimationFrame(loop); };
      global.__ready.then(() => { draw(); requestAnimationFrame(loop); });
    }
  }

  const DEFAULT_THEME = {
    palette: { bg: '#0B1020', surface: '#141B2D', fg: '#F8FAFC', muted: '#94A3B8', accent: '#4ADE80', accent2: '#60A5FA', warn: '#F59E0B', danger: '#F87171' },
    fonts: { display: 'Inter', body: 'Inter', mono: 'DejaVu Sans Mono' },
    motion: {},
    code: {},
  };

  global.createVideo = o => {
    o = Object.assign({}, o);
    const th = o.theme || {};
    o.theme = Object.assign({}, DEFAULT_THEME, th, {
      palette: Object.assign({}, DEFAULT_THEME.palette, th.palette),
      fonts: Object.assign({}, DEFAULT_THEME.fonts, th.fonts),
      motion: Object.assign({}, th.motion),
    });
    return new Video(o);
  };

  global.VideoEngine = {
    EASE, getEase, bezier, backForOvershoot, spring: springFromOvershoot, springFromPhysics,
    stepsEase, makeBounce, lerp, clamp, rng, parseColor, lerpColor, DEFAULT_MOTION, CODE_THEME,
  };
})(window);