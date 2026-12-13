/* recipes.js (Skill 2: video-recreator) - tested scene templates built on engine.js.
 * Load AFTER engine.js and style.js. All colors, fonts, and easing curves read from STYLE.theme.
 */
(function (global) {
  'use strict';
  const R = {};
  const fs = (S, f) => f * S.H;
  const themeEase = (S, names, fallback) => {
    const m = (S.theme && S.theme.motion) || {};
    for (const k of names) {
      if (m[k] && (m[k].ease || m[k].curve)) return m[k].ease || m[k].curve;
    }
    return fallback;
  };
  const themePreset = (S, names, fallback) => {
    const m = (S.theme && S.theme.motion) || {};
    for (const k of names) {
      if (m[k]) return k;
    }
    return fallback;
  };

  /** Big title (+ optional subtitle and accent underline). o: {x,y,w,size,sub,at,align,color,underline,preset,gap} */
  R.title = (S, text, o = {}) => {
    const x = o.x === undefined ? S.W / 2 : o.x;
    const y = o.y === undefined ? S.H * 0.45 : o.y;
    const al = o.align || 'center';
    const w = o.w || S.W * 0.8;
    const sz = fs(S, o.size || 0.085);
    const wordsX = al === 'center' ? x - w / 2 : al === 'right' ? x - w : x;
    const subAnchor = al === 'center' ? 'tc' : al === 'right' ? 'tr' : 'tl';

    const t = S.words(text, {
      x: wordsX, y, w, size: sz, weight: o.weight || 800,
      font: 'display', color: o.color || 'fg', align: al, name: 'title',
    });
    S.stagger(t.words, o.preset || themePreset(S, ['headline_enter', 'riseIn'], 'riseIn'), { at: o.at || 0.1, gap: o.gap === undefined ? 0.07 : o.gap });
    const out = { title: t };
    const lines = o.lines || 1;
    if (o.sub) {
      const s = S.text(o.sub, {
        x, y: y + sz * 1.62 * lines, anchor: subAnchor, align: al,
        size: fs(S, o.subSize || 0.042), color: 'muted', name: 'subtitle',
      });
      S.preset(s, 'fadeIn', { at: (o.at || 0.1) + 0.5 });
      out.sub = s;
    }
    if (o.underline !== false) {
      const u = S.box({
        x, y: y + sz * 1.3 * lines, w: o.underlineW || 220, h: 8,
        bg: 'accent', radius: 4, anchor: subAnchor, name: 'underline',
      });
      S.anim(u, { reveal: [0, 1] }, { at: (o.at || 0.1) + 0.6, dur: 0.5, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' });
      out.underline = u;
    }
    return out;
  };

  /** Staggered bullet list. items: strings. o: {x,y,size,gap,at,every,bullet:'dot'|'num'|'none',preset} */
  R.bullets = (S, items, o = {}) => {
    const x = o.x === undefined ? S.W * 0.1 : o.x;
    const y0 = o.y === undefined ? S.H * 0.3 : o.y;
    const sz = fs(S, o.size || 0.048);
    const gap = o.gap || sz * 2.1;
    const nodes = [];
    items.forEach((it, i) => {
      const y = y0 + i * gap;
      const at = (o.at || 0.3) + i * (o.every || 0.4);
      let lead = 0;
      if (o.bullet !== 'none') {
        if (o.bullet === 'num') {
          const n = S.text(String(i + 1), { x, y, size: sz, weight: 800, color: 'accent', name: 'num' + i });
          S.preset(n, themePreset(S, ['focal_pop', 'pop'], 'pop'), { at });
          lead = sz * 1.1;
          nodes.push(n);
        } else {
          const d = S.box({ x, y: y + sz * 0.35, w: sz * 0.45, h: sz * 0.45, bg: 'accent', radius: sz, name: 'dot' + i });
          S.preset(d, themePreset(S, ['focal_pop', 'pop'], 'pop'), { at });
          lead = sz * 1.1;
          nodes.push(d);
        }
      }
      const t = S.text(it, { x: x + lead, y, size: sz, weight: 600, name: 'item' + i });
      S.preset(t, o.preset || 'slideInLeft', { at });
      S.sfx('tick', at, -6);
      nodes.push(t);
    });
    return nodes;
  };

  /** Bar chart. o: {labels, values, x,y,w,h (y = baseline), at, highlight, unit, ease, valueLabels} */
  R.bars = (S, o) => {
    const { labels, values } = o;
    const n = values.length;
    const x0 = o.x === undefined ? S.W * 0.5 : o.x;
    const base = o.y === undefined ? S.H * 0.85 : o.y;
    const W = o.w || S.W * 0.42;
    const Hh = o.h || S.H * 0.55;
    const max = Math.max(1e-6, (o.max || Math.max(...values)) * 1.1);
    const bw = (W / n) * 0.62;
    const hi = o.highlight === undefined ? n - 1 : o.highlight;
    const at = o.at || 0.6;
    const barEase = o.ease || themeEase(S, ['focal_pop', 'pop'], 'cubic-bezier(0.34, 1.38, 0.64, 1)');
    const out = { bars: [], labels: [] };

    const axis = S.path(`M ${x0} ${base} L ${x0 + W} ${base}`, { stroke: 'muted', width: 3, name: 'axis' });
    S.preset(axis, 'drawOn', { at: Math.max(0, at - 0.3), dur: 0.6 });
    values.forEach((v, i) => {
      const x = x0 + i * (W / n) + (W / n - bw) / 2;
      const h = Math.max(1, (v / max) * Hh);
      const col = S.col(i === hi ? 'accent' : 'accent2');
      const g = S.svg(`<rect x="${x}" y="${base - 1}" width="${bw}" height="1" rx="${Math.min(12, bw / 4)}" fill="${col}"/>`, { name: 'bar' + i });
      S.anim(g.q('rect'), { '@height': [1, h], '@y': [base - 1, base - h] }, { at: at + i * 0.12, dur: 0.7, ease: barEase });
      out.bars.push(g);
      if (labels) {
        const l = S.text(labels[i], { x: x + bw / 2, y: base + 14, size: fs(S, 0.026), color: 'muted', anchor: 'tc', align: 'center', name: 'barlabel' + i });
        S.preset(l, 'fadeIn', { at: at + i * 0.12 });
        out.labels.push(l);
      }
      if (o.valueLabels) {
        const vl = S.text(v + (o.unit || ''), { x: x + bw / 2, y: base - h - 14, size: fs(S, 0.028), weight: 700, anchor: 'bc', align: 'center', name: 'barvalue' + i });
        S.preset(vl, 'fadeIn', { at: at + i * 0.12 + 0.5 });
      }
    });
    S.sfx('whoosh', at, -9);
    return out;
  };

  /** Line chart drawn on (handles flat/constant datasets without NaN). o: {values, x,y,w,h, at, dur, dots} */
  R.line = (S, o) => {
    const v = o.values, n = v.length;
    const x0 = o.x === undefined ? S.W * 0.5 : o.x;
    const base = o.y === undefined ? S.H * 0.85 : o.y;
    const W = o.w || S.W * 0.42;
    const Hh = o.h || S.H * 0.5;
    let mn = Math.min(0, ...v);
    let mx = Math.max(...v) * 1.1;
    if (Math.abs(mx - mn) < 1e-6) { mn -= 1; mx += 1; }
    const span = mx - mn;
    const denom = Math.max(1, n - 1);
    const pts = v.map((val, i) => [x0 + (i * W) / denom, base - ((val - mn) / span) * Hh]);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + ' ' + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const axis = S.path(`M ${x0} ${base} L ${x0 + W} ${base}`, { stroke: 'muted', width: 3, name: 'axis' });
    S.preset(axis, 'drawOn', { at: Math.max(0, (o.at || 0.3) - 0.1), dur: 0.5 });
    const line = S.path(d, { stroke: 'accent', width: o.width || 8, name: 'line' });
    S.anim(line, { draw: [0, 1] }, { at: o.at || 0.3, dur: o.dur || 1.4, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' });
    if (o.dots !== false) {
      pts.forEach((p, i) => {
        const dot = S.box({ x: p[0], y: p[1], w: 22, h: 22, bg: 'accent', radius: 11, anchor: 'c', name: 'dot' + i });
        S.preset(dot, themePreset(S, ['focal_pop', 'pop'], 'pop'), { at: (o.at || 0.3) + ((o.dur || 1.4) * i) / denom });
      });
    }
    return { line, pts };
  };

  /** Big counting number with caption. */
  R.stat = (S, o) => {
    const x = o.x === undefined ? S.W / 2 : o.x;
    const y = o.y === undefined ? S.H * 0.4 : o.y;
    const sz = fs(S, o.size || 0.16);
    const al = o.align || 'center';
    const num = S.counter({
      x, y, anchor: al === 'center' ? 'c' : al === 'right' ? 'r' : 'l',
      size: sz, weight: 800, color: 'accent', align: al, font: 'display',
      fmt: { suffix: o.suffix || '', prefix: o.prefix || '', decimals: o.decimals || 0 },
      from: o.from || 0, name: 'stat',
    });
    S.anim(num, { count: [o.from || 0, o.value] }, { at: o.at || 0.2, dur: o.dur || 1.4, ease: 'cubic-bezier(0.33, 1, 0.68, 1)' });
    S.preset(num, 'fadeIn', { at: o.at || 0.2 });
    const out = { num };
    if (o.label) {
      const l = S.text(o.label, {
        x, y: y + sz * 0.75, anchor: al === 'center' ? 'tc' : al === 'right' ? 'tr' : 'tl',
        align: al, size: fs(S, 0.036), color: 'muted', name: 'statlabel',
      });
      S.preset(l, 'fadeIn', { at: (o.at || 0.2) + 0.4 });
      out.label = l;
    }
    return out;
  };

  /** Code window with line-by-line reveal and optional focus dimming. */
  R.codeWindow = (S, lines, o = {}) => {
    const code = S.code(lines.join('\n'), {
      x: o.x === undefined ? S.W / 2 : o.x, y: o.y === undefined ? S.H / 2 : o.y, anchor: 'c',
      w: o.w || S.W * 0.62, size: fs(S, o.size || 0.05), lang: o.lang || 'py',
      lineNumbers: o.lineNumbers !== false, name: 'code',
    });
    S.preset(code, 'scaleIn', { at: o.at || 0.1 });
    code.lines.forEach((ln, i) => {
      S.anim(ln, { opacity: [0, 1] }, { at: (o.at || 0.1) + 0.5 + i * (o.every || 0.45), dur: 0.25, ease: 'cubic-bezier(0.5, 1, 0.89, 1)' });
    });
    S.sfx('click', (o.at || 0.1) + 0.5, -10);
    if (o.focus) {
      const fAt = o.focusAt || (o.at || 0.1) + 0.5 + lines.length * (o.every || 0.45) + 0.4;
      code.lines.forEach((ln, i) => {
        if (!o.focus.includes(i)) S.anim(ln, { opacity: o.dim === undefined ? 0.25 : o.dim }, { at: fAt, dur: 0.4, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' });
      });
    }
    return code;
  };

  /** Lower third (name tag). */
  R.lowerThird = (S, o) => {
    const x = o.x === undefined ? S.W * 0.06 : o.x;
    const y = o.y === undefined ? S.H * 0.8 : o.y;
    const sz = fs(S, 0.044);
    const at = o.at || 0.3, dur = o.dur || 3;
    const bar = S.box({ x, y, w: 10, h: sz * 2.5, bg: 'accent', radius: 5, name: 'lt-bar' });
    S.anim(bar, { revealY: [0, 1] }, { at, dur: 0.3, ease: 'cubic-bezier(0.33, 1, 0.68, 1)' });
    const t = S.text(o.title, { x: x + 28, y: y - 2, size: sz, weight: 800, font: 'display', name: 'lt-title' });
    S.anim(t, { x: [x - 2, x + 28], opacity: [0, 1] }, { at: at + 0.1, dur: 0.4, ease: 'cubic-bezier(0.33, 1, 0.68, 1)' });
    const out = { bar, t };
    if (o.sub) {
      const s = S.text(o.sub, { x: x + 28, y: y + sz * 1.3, size: sz * 0.66, color: 'muted', name: 'lt-sub' });
      S.anim(s, { x: [x - 2, x + 28], opacity: [0, 1] }, { at: at + 0.2, dur: 0.4, ease: 'cubic-bezier(0.33, 1, 0.68, 1)' });
      out.s = s;
    }
    [bar, t, out.s].filter(Boolean).forEach(n => S.anim(n, { opacity: 0 }, { at: at + dur, dur: 0.3, ease: 'cubic-bezier(0.11, 0, 0.5, 0)' }));
    return out;
  };

  /** Kinetic text: each word slams in using theme pop ease. */
  R.kinetic = (S, text, o = {}) => {
    const kw = o.w || S.W * 0.82;
    const w = S.words(text, {
      x: (o.x === undefined ? S.W / 2 : o.x) - kw / 2, y: o.y === undefined ? S.H * 0.4 : o.y,
      w: kw, size: fs(S, o.size || 0.11), weight: 900, font: 'display', align: 'center',
      upper: o.upper !== false, name: 'kinetic', ls: -1,
    });
    const hi = (o.hi || []).map(s => s.toLowerCase());
    const slamEase = o.ease || themeEase(S, ['focal_pop', 'pop'], 'cubic-bezier(0.34, 1.45, 0.64, 1)');
    w.words.forEach((n, i) => {
      const at = (o.at || 0.1) + i * (o.every || 0.22);
      S.anim(n, { scale: [1.45, 1], opacity: [0, 1] }, { at, dur: 0.22, ease: slamEase });
      if (hi.includes(n.el.textContent.toLowerCase().replace(/[^a-z0-9]/g, ''))) n.el.style.color = S.col('accent');
      S.sfx('pop', at, -8);
    });
    return w;
  };

  /** Two-column comparison. */
  R.compare = (S, left, right, o = {}) => {
    const W = S.W, H = S.H, at = o.at || 0.2, every = o.every || 0.35, sz = fs(S, 0.042), out = [];
    const div = S.box({ x: W / 2 - 2, y: H * 0.18, w: 4, h: H * 0.64, bg: 'muted', opacity: 0.5, name: 'divider' });
    S.anim(div, { revealY: [0, 1] }, { at, dur: 0.6, ease: 'cubic-bezier(0.65, 0, 0.35, 1)' });
    [[left, W * 0.25, 'accent2'], [right, W * 0.75, 'accent']].forEach(([col, cx, role], k) => {
      const h = S.text(col.title, { x: cx, y: H * 0.2, anchor: 'tc', align: 'center', size: sz * 1.4, weight: 800, font: 'display', color: role, name: 'cmp-head' + k });
      S.preset(h, themePreset(S, ['headline_enter', 'riseIn'], 'riseIn'), { at: at + 0.2 + k * 0.15 });
      out.push(h);
      col.items.forEach((it, i) => {
        const t = S.text(it, { x: cx, y: H * 0.36 + i * sz * 2.1, anchor: 'tc', align: 'center', size: sz, name: `cmp${k}-${i}` });
        S.preset(t, k ? 'slideInRight' : 'slideInLeft', { at: at + 0.6 + i * every + k * 0.1 });
        out.push(t);
      });
    });
    return out;
  };

  /** Process flow: boxes connected by draw-on arrows. */
  R.flow = (S, steps, o = {}) => {
    const n = steps.length, W = S.W;
    const bw = Math.min(W * 0.22, (W * 0.86) / n - 60);
    const bh = fs(S, 0.12);
    const y = o.y === undefined ? S.H * 0.45 : o.y;
    const at = o.at || 0.2, every = o.every || 0.55;
    const gapx = (W * 0.86 - n * bw) / (n - 1 || 1);
    const x0 = W * 0.07, out = [];
    steps.forEach((s, i) => {
      const x = x0 + i * (bw + gapx);
      const b = S.box({ x, y, w: bw, h: bh, bg: i === n - 1 ? 'accent' : 'accent2', radius: 18, opacity: 1, name: 'step' + i });
      S.preset(b, themePreset(S, ['focal_pop', 'pop'], 'pop'), { at: at + i * every });
      const t = S.text(s, { x: x + bw / 2, y: y + bh / 2, anchor: 'c', align: 'center', w: bw - 30, size: fs(S, 0.032), weight: 700, color: 'bg', name: 'steptxt' + i });
      S.preset(t, 'fadeIn', { at: at + i * every + 0.15 });
      out.push(b, t);
      if (i < n - 1) {
        const ax = x + bw + 12, ay = y + bh / 2;
        const a = S.path(`M ${ax} ${ay} L ${ax + gapx - 34} ${ay} M ${ax + gapx - 50} ${ay - 14} L ${ax + gapx - 34} ${ay} L ${ax + gapx - 50} ${ay + 14}`, { stroke: 'muted', width: 6, name: 'arrow' + i });
        S.preset(a, 'drawOn', { at: at + i * every + 0.3, dur: 0.4 });
        out.push(a);
      }
    });
    return out;
  };

  /** Bottom progress bar across the full video (call on V, not S). */
  R.progress = (V, o = {}) => {
    const bar = V.box({ x: 0, y: V.H - (o.h || 8), w: V.W, h: o.h || 8, bg: o.color || 'accent', name: 'progress' });
    bar.lintIgnore = true;
    V.anim(bar, { sx: [0.0001, 1] }, { at: 0, dur: V.duration, ease: 'linear' });
    bar.el.style.transformOrigin = '0 50%';
    return bar;
  };

  global.R = R;
})(window);