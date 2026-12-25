'use strict';
/*
 * Puzzle Shorts canvas engine.
 *
 * window.renderFrame(ms) draws one frame and returns it as a PNG data URL.  It
 * is a pure function of the time and the payload: no clock, no animation
 * frame callbacks, and every random number comes from a generator seeded by
 * the script.  Rendering the same script twice gives the same pixels.
 *
 * Layout (1080 x 1920).  All text stays inside the safe area, which leaves
 * room for the apps' own buttons and caption bar:
 *   header 224-292 | headline 318-566 | stage 596-1246 | captions / countdown 1276-1536
 * Formats with LOOK.head 'below' swap the two middle zones: stage 318-968, headline 998-1246.
 * Below the safe area (y > 1540) there is no text, only the footer: a drawn band whose top
 * edge is a progress rail, so the part the apps cover with their own controls looks finished.
 */
const W = 1080, H = 1920;
const SAFE = { l: 90, r: 990, t: 220, b: 1540 };
const ZONE = { headTop: 318, headBot: 566, stageTop: 596, stageBot: 1246, botTop: 1276, botBot: 1536 };
const STAGE_CY = (ZONE.stageTop + ZONE.stageBot) / 2;
const BOT_CY = (ZONE.botTop + ZONE.botBot) / 2;
const HEAD_H = ZONE.headBot - ZONE.headTop, FOOT_Y = 1578;

const C = {
  bg0: '#090C12', bg1: '#131A27', panel: '#1B2436', panelHi: '#26324A',
  paper: '#F6F1E7', ink: '#0A0D13', white: '#FFFFFF', mute: '#93A0B8',
  amber: '#FFB81C', coral: '#FF5C5C', mint: '#34E5A8', sky: '#5B9BFF', violet: '#B197FC',
};
const ACCENT = {
  sequence: C.amber, matchstick: C.coral, odd_one_out: C.sky,
  logic: C.violet, grid: C.mint, balance: C.amber,
};
/*
 * What differs from format to format besides the scene itself, so that two videos side by
 * side in a feed do not look like one template: the background colour and its texture, the
 * colour of the cards, and where the headline sits (above the stage, or below it and centred).
 */
const LOOK = {
  sequence: { bg: ['#090C12', '#131A27'], panel: '#1B2436', tex: 'rules', head: 'top' },
  matchstick: { bg: ['#130A0B', '#26140F'], panel: '#35211B', tex: 'planks', head: 'below' },
  odd_one_out: { bg: ['#06101D', '#0D2039'], panel: '#17294A', tex: 'dots', head: 'top' },
  logic: { bg: ['#0D0919', '#1C1433'], panel: '#291E46', tex: 'bricks', head: 'below' },
  grid: { bg: ['#06120F', '#0D2621'], panel: '#15332C', tex: 'squares', head: 'top' },
  balance: { bg: ['#100E08', '#231D10'], panel: '#322A19', tex: 'hatch', head: 'below' },
};
const FORMAT_LABEL = {
  sequence: 'SEQUENCE', matchstick: 'MATCHSTICKS', odd_one_out: 'ODD ONE OUT',
  logic: 'LOGIC', grid: 'PATTERN', balance: 'BALANCE',
};
const SCENES = {};

let cv, g;                 // canvas and its 2D context
let P, T, S, V, ph;        // payload, timeline, script, verifier details, phases
let accent, scene, look, bgLayer, glyphs, rng, headline;
let audit = null;          // a list while window.auditFrame() runs, else null
let shown = null;          // a list while window.probeFrame() runs, else null

// ---------------------------------------------------------------- maths
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const prog = (t, t0, dur) => clamp((t - t0) / dur);
const E = {
  in3: (x) => x * x * x,
  out3: (x) => 1 - Math.pow(1 - x, 3),
  out5: (x) => 1 - Math.pow(1 - x, 5),
  inOut: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
  outBack: (x) => 1 + 2.70158 * Math.pow(x - 1, 3) + 1.70158 * Math.pow(x - 1, 2),
  spring: (x) => (x >= 1 ? 1 : 1 - Math.exp(-7 * x) * Math.cos(11 * x)),
};
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function hexA(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}
function mixHex(h1, h2, t) {
  const a = parseInt(h1.slice(1), 16), b = parseInt(h2.slice(1), 16);
  const ch = (s) => Math.round(lerp((a >> s) & 255, (b >> s) & 255, t));
  return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
}
const stepT = (k) => (T.steps[String(k)] === undefined ? Infinity : T.steps[String(k)]);
const cue = (name) => T.cues[name] || null;
/**
 * Intro progress of element i.  Frame 0 is what a feed shows before playback and what can
 * become the thumbnail, so the stagger is capped: at t = 0 every element is at least 95% in.
 */
const introP = (t, i, gap = 0.045) => prog(t + 0.26 - Math.min(0.12, i * gap), 0, 0.42);

// ---------------------------------------------------------------- drawing helpers
const font = (weight, px, num) => `${weight} ${px}px ${num ? 'PSN' : 'PS'}`;
function tw(str, weight, px, num, ls) {
  g.font = font(weight, px, num);
  g.letterSpacing = (ls || 0) + 'px';
  const w = g.measureText(str).width;
  g.letterSpacing = '0px';
  return w;
}
function fitPx(str, weight, px, maxW, num, ls) {
  const w = tw(str, weight, px, num, ls);
  return w <= maxW ? px : Math.floor(px * maxW / w);
}
function txt(str, x, y, o = {}) {
  g.font = font(o.w || 800, o.px || 48, o.num);
  g.letterSpacing = (o.ls || 0) + 'px';
  g.textAlign = o.align || 'left';
  g.textBaseline = o.base || 'alphabetic';
  g.fillStyle = o.color || C.white;
  g.fillText(str, x, y);
  if (audit && g.globalAlpha > 0.05) noteText(str, x, y);
  if (shown && g.globalAlpha * colorAlpha(g.fillStyle) > 0.95) shown.push(str);
  g.letterSpacing = '0px';
}
/** Alpha of a fill colour as the canvas reports it ('#rrggbb' or 'rgba(r, g, b, a)'). */
function colorAlpha(css) {
  const m = /^rgba\([^)]*,\s*([\d.]+)\)$/.exec(css);
  return m ? parseFloat(m[1]) : 1;
}
/** Safe-area audit: record any visible text whose box leaves the safe area. */
function noteText(str, x, y) {
  const m = g.measureText(str), tf = g.getTransform();
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const px of [x - m.actualBoundingBoxLeft, x + m.actualBoundingBoxRight]) {
    for (const py of [y - m.actualBoundingBoxAscent, y + m.actualBoundingBoxDescent]) {
      const q = tf.transformPoint(new DOMPoint(px, py));
      x0 = Math.min(x0, q.x); x1 = Math.max(x1, q.x); y0 = Math.min(y0, q.y); y1 = Math.max(y1, q.y);
    }
  }
  const slack = 4;   // heavy capitals overhang their origin by a few pixels
  if (x0 < SAFE.l - slack || x1 > SAFE.r + slack || y0 < SAFE.t - slack || y1 > SAFE.b + slack) {
    audit.push({ text: str, box: [x0, y0, x1, y1].map(Math.round) });
  }
}
function rr(x, y, w, h, r) {
  g.beginPath();
  g.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2));
}
function fillRR(x, y, w, h, r, color) { rr(x, y, w, h, r); g.fillStyle = color; g.fill(); }
function strokeRR(x, y, w, h, r, color, lw = 2) {
  rr(x, y, w, h, r); g.strokeStyle = color; g.lineWidth = lw; g.stroke();
}
/** Card with a hard offset shadow: the channel's "cut paper" look. */
function card(x, y, w, h, r, fill, o = {}) {
  fillRR(x, y + (o.drop === undefined ? 10 : o.drop), w, h, r, o.shadow || 'rgba(0,0,0,0.38)');
  fillRR(x, y, w, h, r, fill);
  if (o.stroke) strokeRR(x, y, w, h, r, o.stroke, o.lw || 2);
}
function withT(cx, cy, scale, rot, alpha, fn) {
  if (alpha <= 0.002 || scale <= 0.002) return;
  g.save();
  g.translate(cx, cy);
  if (rot) g.rotate(rot);
  if (scale !== 1) g.scale(scale, scale);
  g.globalAlpha *= clamp(alpha);
  fn();
  g.restore();
}
function line(x0, y0, x1, y1, color, lw, cap = 'round') {
  g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1);
  g.strokeStyle = color; g.lineWidth = lw; g.lineCap = cap; g.stroke();
}
function circle(x, y, r, color) { g.beginPath(); g.arc(x, y, Math.max(0, r), 0, Math.PI * 2); g.fillStyle = color; g.fill(); }
function ring(x, y, r, color, lw) { g.beginPath(); g.arc(x, y, Math.max(0, r), 0, Math.PI * 2); g.strokeStyle = color; g.lineWidth = lw; g.stroke(); }
/** Check mark drawn from 0 to p. */
function checkMark(cx, cy, s, color, p = 1, lw) {
  const pts = [[-0.46, 0.02], [-0.12, 0.36], [0.5, -0.34]];
  g.beginPath(); g.moveTo(cx + pts[0][0] * s, cy + pts[0][1] * s);
  const a = clamp(p * 2), b = clamp(p * 2 - 1);
  g.lineTo(cx + lerp(pts[0][0], pts[1][0], a) * s, cy + lerp(pts[0][1], pts[1][1], a) * s);
  if (b > 0) g.lineTo(cx + lerp(pts[1][0], pts[2][0], b) * s, cy + lerp(pts[1][1], pts[2][1], b) * s);
  g.strokeStyle = color; g.lineWidth = lw || s * 0.2; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke();
}
function crossMark(cx, cy, s, color, p = 1, lw) {
  const a = clamp(p * 2), b = clamp(p * 2 - 1), h = s * 0.4;
  line(cx - h, cy - h, cx - h + 2 * h * a, cy - h + 2 * h * a, color, lw || s * 0.2);
  if (b > 0) line(cx + h, cy - h, cx + h - 2 * h * b, cy - h + 2 * h * b, color, lw || s * 0.2);
}
/** Curved arrow from A to B, bulging by `lift` px, drawn from 0 to p. */
function arcArrow(x0, y0, x1, y1, lift, color, p, lw = 7) {
  if (p <= 0) return;
  const mx = (x0 + x1) / 2, my = (y0 + y1) / 2 - lift;
  const pt = (u) => [(1 - u) * (1 - u) * x0 + 2 * (1 - u) * u * mx + u * u * x1,
    (1 - u) * (1 - u) * y0 + 2 * (1 - u) * u * my + u * u * y1];
  g.beginPath(); g.moveTo(x0, y0);
  const n = 24;
  for (let i = 1; i <= n; i++) { const q = pt(p * i / n); g.lineTo(q[0], q[1]); }
  g.strokeStyle = color; g.lineWidth = lw; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke();
  if (p > 0.92) {
    const [ex, ey] = pt(1), [bx, by] = pt(0.86);
    const ang = Math.atan2(ey - by, ex - bx), s = lw * 2.6, k = (p - 0.92) / 0.08;
    g.beginPath();
    g.moveTo(ex + Math.cos(ang) * s * 0.5 * k, ey + Math.sin(ang) * s * 0.5 * k);
    g.lineTo(ex + Math.cos(ang + 2.5) * s * k, ey + Math.sin(ang + 2.5) * s * k);
    g.lineTo(ex + Math.cos(ang - 2.5) * s * k, ey + Math.sin(ang - 2.5) * s * k);
    g.closePath(); g.fillStyle = color; g.fill();
  }
}
/** Small rounded label; returns its width. */
function pill(str, cx, cy, o = {}) {
  const px = o.px || 34, padX = o.padX || 18, h = o.h || px * 1.5;
  const w = tw(str, o.w || 800, px, o.num !== false, o.ls) + padX * 2;
  fillRR(cx - w / 2, cy - h / 2, w, h, h / 2, o.bg || C.panel);
  if (o.stroke) strokeRR(cx - w / 2, cy - h / 2, w, h, h / 2, o.stroke, 2);
  txt(str, cx, cy + px * 0.04, { w: o.w || 800, px, color: o.color || C.white, align: 'center', base: 'middle', num: o.num !== false, ls: o.ls });
  return w;
}
/** The channel mark: a 2 x 2 grid whose last cell is the found piece. */
function drawMark(x, y, s) {
  const c = s * 0.44, gap = s * 0.12, r = s * 0.11;
  [[0, 0, C.paper], [1, 0, C.paper], [0, 1, C.paper], [1, 1, C.amber]].forEach(([i, j, col]) => {
    fillRR(x + i * (c + gap), y + j * (c + gap), c, c, r, col);
  });
}

// ---------------------------------------------------------------- setup
async function initPlayer(payload, fonts) {
  P = payload; T = payload.timeline; S = payload.script; V = payload.verify.details; ph = T.phases;
  cv = document.getElementById('stage');
  g = cv.getContext('2d');
  for (const [weight, b64] of Object.entries(fonts)) {
    const bytes = Uint8Array.from(atob(b64), (ch) => ch.charCodeAt(0));
    for (const [family, feature] of [['PS', 'normal'], ['PSN', '"tnum"']]) {
      const face = new FontFace(family, bytes.buffer.slice(0), { weight, featureSettings: feature });
      await face.load();
      document.fonts.add(face);
    }
  }
  accent = ACCENT[S.format];
  scene = SCENES[S.format];
  if (!scene || !LOOK[S.format]) throw new Error('no scene for format ' + S.format);
  const below = LOOK[S.format].head === 'below';
  look = Object.assign({}, LOOK[S.format], {
    below, headTop: below ? ZONE.stageBot - HEAD_H : ZONE.headTop,
    stageDy: below ? ZONE.headTop - ZONE.stageTop : 0,
  });
  C.bg0 = look.bg[0]; C.bg1 = look.bg[1]; C.panel = look.panel;
  rng = mulberry32(S.seed);
  buildBackground();
  headline = parseHeadline(S.headline);
  if (scene.init) scene.init();
  return true;
}
window.initPlayer = initPlayer;
window.renderFrame = function (ms) {
  drawFrame(ms / 1000);
  return cv.toDataURL('image/png');
};
/** Draws the frame and returns every piece of text that left the safe area. */
window.auditFrame = function (ms) {
  audit = [];
  drawFrame(ms / 1000);
  const found = audit;
  audit = null;
  return found;
};
/**
 * For tests: the text drawn at full opacity in this frame, and the numbers the scene
 * exposes (the balance scene: how far each beam is tilted).
 */
window.probeFrame = function (ms) {
  shown = [];
  drawFrame(ms / 1000);
  const text = shown;
  shown = null;
  return { text, scene: scene.probe ? scene.probe(ms / 1000) : null };
};

// ---------------------------------------------------------------- background
/** The faint pattern behind everything: ledger rules, squared paper, dots, bricks, planks or hatching. */
function drawTexture(b, kind, alpha) {
  b.save();
  b.strokeStyle = `rgba(255,255,255,${alpha})`; b.fillStyle = `rgba(255,255,255,${alpha * 1.6})`; b.lineWidth = 2;
  const seg = (x0, y0, x1, y1) => { b.beginPath(); b.moveTo(x0, y0); b.lineTo(x1, y1); b.stroke(); };
  if (kind === 'rules' || kind === 'squares') {
    for (let y = 52; y < H; y += 68) seg(0, y, W, y);
    if (kind === 'squares') for (let x = 128; x < W; x += 68) seg(x, 0, x, H);
  } else if (kind === 'bricks') {
    for (let y = 18, row = 0; y < H; y += 102, row++) {
      seg(0, y, W, y);
      for (let x = 60 + (row % 2 ? 102 : 0); x < W; x += 204) seg(x, y, x, y + 102);
    }
  } else if (kind === 'planks') {
    for (let x = 230; x < W; x += 170) seg(x, 0, x, H);
  } else if (kind === 'hatch') {
    for (let k = -H; k < W; k += 96) seg(k, H, k + H, 0);
  } else if (kind === 'dots') {
    for (let y = 52; y < H; y += 68) for (let x = 128; x < W; x += 68) { b.beginPath(); b.arc(x, y, 3.5, 0, Math.PI * 2); b.fill(); }
  }
  b.restore();
}
function buildBackground() {
  bgLayer = document.createElement('canvas');
  bgLayer.width = W; bgLayer.height = H;
  const b = bgLayer.getContext('2d');
  const grad = b.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, C.bg0); grad.addColorStop(0.5, C.bg1); grad.addColorStop(1, C.bg0);
  b.fillStyle = grad; b.fillRect(0, 0, W, H);
  const gy = STAGE_CY + look.stageDy;
  const glow = b.createRadialGradient(540, gy, 40, 540, gy, 780);
  glow.addColorStop(0, hexA(accent, 0.16)); glow.addColorStop(1, hexA(accent, 0));
  b.fillStyle = glow; b.fillRect(0, 0, W, H);
  drawTexture(b, look.tex, 0.045);
  const vig = b.createRadialGradient(540, 960, 640, 540, 960, 1220);
  vig.addColorStop(0, 'rgba(0,0,0,0)'); vig.addColorStop(1, 'rgba(0,0,0,0.5)');
  b.fillStyle = vig; b.fillRect(0, 0, W, H);
  // footer band: a lit floor under the safe area, with the same pattern a little stronger
  const band = b.createLinearGradient(0, FOOT_Y, 0, H);
  band.addColorStop(0, hexA(look.panel, 0.95)); band.addColorStop(1, hexA(look.panel, 0.6));
  b.fillStyle = band; b.fillRect(0, FOOT_Y, W, H - FOOT_Y);
  const floor = b.createRadialGradient(540, H + 140, 80, 540, H + 140, 820);
  floor.addColorStop(0, hexA(accent, 0.34)); floor.addColorStop(1, hexA(accent, 0));
  b.fillStyle = floor; b.fillRect(0, FOOT_Y, W, H - FOOT_Y);
  b.save(); b.beginPath(); b.rect(0, FOOT_Y, W, H - FOOT_Y); b.clip(); drawTexture(b, look.tex, 0.07); b.restore();
  b.strokeStyle = hexA(C.coral, 0.2); b.lineWidth = 2;               // ledger margin
  for (const x of [50, 60]) { b.beginPath(); b.moveTo(x, 0); b.lineTo(x, H); b.stroke(); }
  glyphs = Array.from({ length: 11 }, () => ({
    x: 80 + rng() * 920, y: rng() * H, s: 46 + rng() * 80, ch: '+?=×'[Math.floor(rng() * 4)],
    v: 8 + rng() * 14, r: rng() * 6.28, a: 0.03 + rng() * 0.035,
  }));
}
function drawBackground(t) {
  const keep = audit;
  audit = null;            // the faint drifting signs are decoration, not text to read
  g.drawImage(bgLayer, 0, 0);
  for (const p of glyphs) {
    const y = (((p.y - t * p.v) % (H + 200)) + H + 200) % (H + 200) - 100;
    withT(p.x, y, 1, p.r + t * 0.06, p.a, () => txt(p.ch, 0, 0, { w: 900, px: p.s, align: 'center', base: 'middle' }));
  }
  audit = keep;
}
/**
 * Top edge of the footer band: how far the puzzle is, with a notch where the answer comes.
 * It is full when the end card slides in, so it does not depend on which end card is used.
 */
function drawFooter(t) {
  const done = clamp(t / ph.end.t0), mark = ph.reveal.t0 / ph.end.t0, h = 10;
  g.fillStyle = 'rgba(255,255,255,0.14)'; g.fillRect(0, FOOT_Y, W, h);
  g.fillStyle = accent; g.fillRect(0, FOOT_Y, W * Math.min(done, mark), h);
  if (done > mark) { g.fillStyle = C.mint; g.fillRect(W * mark, FOOT_Y, W * (done - mark), h); }
  const pop = bumpAt(t, ph.reveal.t0);
  withT(W * mark, FOOT_Y + h / 2, pop, Math.PI / 4, 1, () => {
    fillRR(-13, -13, 26, 26, 5, C.ink);
    fillRR(-8, -8, 16, 16, 3, t >= ph.reveal.t0 ? C.mint : C.paper);
  });
}
const bumpAt = (t, t0) => (t < t0 ? 1 : 1 + 0.5 * (1 - E.out3(prog(t, t0, 0.4))));

// ---------------------------------------------------------------- header and headline
function drawHeader() {
  drawMark(SAFE.l, 236, 40);
  const name = P.config.channel_name.toUpperCase();
  const namePx = fitPx(name, 800, 29, 400, false, 3);
  txt(name, SAFE.l + 56, 258, { w: 800, px: namePx, ls: 3, base: 'middle' });
  const nameEnd = SAFE.l + 56 + tw(name, 800, namePx, false, 3);
  const no = 'NO. ' + String(S.number).padStart(3, '0');
  let label = no + '  ·  ' + FORMAT_LABEL[S.format];
  if (nameEnd + 30 + tw(label, 700, 25, true, 2) + 36 > SAFE.r) label = no;
  const w = tw(label, 700, 25, true, 2) + 36;
  strokeRR(SAFE.r - w, 236, w, 44, 22, hexA(accent, 0.75), 2);
  txt(label, SAFE.r - w / 2, 259, { w: 700, px: 25, color: accent, align: 'center', base: 'middle', ls: 2, num: true });
}
/** "WHAT COMES|*NEXT?*": '|' breaks the line, *...* marks the accented words. */
function parseHeadline(str) {
  let on = false;
  return str.split('|').map((ln) => ln.trim().split(/\s+/).map((raw) => {
    let word = raw, hot = on;
    if (word.startsWith('*')) { word = word.slice(1); on = true; hot = true; }
    if (word.endsWith('*')) { word = word.slice(0, -1); on = false; hot = true; }
    return { text: word, hot };
  }));
}
function drawHeadline(t) {
  const top = look.headTop, mid = look.below;      // below the stage the headline is centred
  const out = prog(t, ph.reveal.t0 - 0.08, 0.24);
  if (out < 1) {
    let px = 112;
    for (const ln of headline) px = Math.min(px, fitPx(ln.map((w) => w.text).join(' '), 900, px, SAFE.r - SAFE.l));
    const lh = px * 1.06, total = lh * headline.length;
    let y = top + (HEAD_H - total) / 2 + px * 0.86, i = 0;
    const space = tw(' ', 900, px);
    g.save(); g.globalAlpha = 1 - out; g.translate(0, -36 * E.in3(out));
    for (const ln of headline) {
      const width = ln.reduce((sum, w) => sum + tw(w.text, 900, px), 0) + space * (ln.length - 1);
      let x = mid ? 540 - width / 2 : SAFE.l;
      for (const word of ln) {
        // The whole headline is drawn from frame 0 (the feed and the thumbnail show that
        // frame); the only motion is one flash of the accented words.
        const t0 = 0.12 + i * 0.075;
        const flash = word.hot && t >= t0 ? 1 - E.out3(prog(t, t0, 0.5)) : 0;
        txt(word.text, x, y, { w: 900, px, color: word.hot ? mixHex(accent, C.white, 0.8 * flash) : C.white });
        x += tw(word.text, 900, px) + space; i++;
      }
      y += lh;
    }
    g.restore();
  }
  const p = prog(t, ph.reveal.t0 + 0.04, 0.5);
  if (p > 0) {
    const label = E.out3(prog(t, ph.reveal.t0 + 0.04, 0.3));
    const lx = mid ? 540 - (28 + tw('ANSWER', 800, 36, false, 9)) / 2 : SAFE.l;
    g.save(); g.globalAlpha = label;
    fillRR(lx, top + 16, 12, 40, 6, C.mint);
    txt('ANSWER', lx + 28, top + 37, { w: 800, px: 36, color: C.mint, ls: 9, base: 'middle' });
    g.restore();
    const val = S.answer_display;
    const px = fitPx(val, 900, 176, SAFE.r - SAFE.l, true);
    withT(mid ? 540 : SAFE.l, top + 230, lerp(0.55, 1, E.outBack(p)), 0, clamp(p * 3),
      () => txt(val, 0, 0, { w: 900, px, color: C.mint, num: true, align: mid ? 'center' : 'left' }));
  }
}

// ---------------------------------------------------------------- captions and countdown
function activeChunk(t) {
  for (const ln of T.lines) for (const ch of ln.chunks) if (t >= ch.t0 && t < ch.t1) return { ln, ch };
  return null;
}
function drawCaption(t) {
  const hit = activeChunk(t);
  if (!hit) return;
  const { ln, ch } = hit;
  const rows = ch.lines.map((idx) => idx.map((i) => ln.words[i]));
  let px = 72;
  for (const row of rows) px = Math.min(px, fitPx(row.map((w) => w.text).join(' '), 800, px, 820, true));
  const space = tw(' ', 800, px, true), lh = px * 1.22;
  const widths = rows.map((row) => row.reduce((s, w) => s + tw(w.text, 800, px, true), 0) + space * (row.length - 1));
  const plateW = Math.max(...widths) + 92, plateH = rows.length * lh + 50;
  // The first caption is up in frame 0 (feed, thumbnail) and its words are not dimmed before
  // they are spoken, so that frame reads as a finished picture; later captions dim upcoming words.
  const lead = ch.t0 <= 0;
  const enter = lead ? 1 : E.out3(prog(t, ch.t0, 0.12));
  withT(540, BOT_CY, lerp(0.93, 1, enter), 0, enter, () => {
    fillRR(-plateW / 2, -plateH / 2 + 8, plateW, plateH, 36, 'rgba(0,0,0,0.35)');
    fillRR(-plateW / 2, -plateH / 2, plateW, plateH, 36, '#080A0F');
    strokeRR(-plateW / 2, -plateH / 2, plateW, plateH, 36, 'rgba(255,255,255,0.12)', 2);
    rows.forEach((row, r) => {
      let x = -widths[r] / 2;
      const y = -((rows.length - 1) * lh) / 2 + r * lh + px * 0.04;
      for (const word of row) {
        const w = tw(word.text, 800, px, true);
        const spoken = t >= word.t1, now = t >= word.t0 && !spoken;
        const pop = now ? 1 + 0.05 * (1 - E.out3(prog(t, word.t0, 0.16))) : 1;
        withT(x + w / 2, y, pop, 0, 1, () => txt(word.text, 0, 0, {
          w: 800, px, num: true, align: 'center', base: 'middle',
          color: now ? C.amber : (spoken || lead ? C.white : 'rgba(255,255,255,0.56)'),
        }));
        x += w + space;
      }
    });
  });
}
function drawCountdown(t) {
  const cd = ph.countdown;
  if (t < cd.t0 - 0.1 || t > cd.t1 + 0.25) return;
  const enter = E.outBack(prog(t, cd.t0 - 0.1, 0.4)), exit = prog(t, cd.t1, 0.22);
  const elapsed = clamp(t - cd.t0, 0, cd.seconds), left = cd.seconds - elapsed;
  const n = Math.max(1, Math.ceil(left - 1e-6));
  const hot = left <= 3 ? C.coral : C.amber;
  withT(540, BOT_CY, lerp(0.8, 1, enter) * (1 + 0.08 * exit), 0, clamp(enter * 2) * (1 - exit), () => {
    fillRR(-450, -116 + 8, 900, 232, 44, 'rgba(0,0,0,0.35)');
    fillRR(-450, -116, 900, 232, 44, '#080A0F');
    strokeRR(-450, -116, 900, 232, 44, 'rgba(255,255,255,0.12)', 2);
    const cx = -326, r = 82;
    ring(cx, 0, r, 'rgba(255,255,255,0.13)', 16);
    g.beginPath();
    g.arc(cx, 0, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * (left / cd.seconds));
    g.strokeStyle = hot; g.lineWidth = 16; g.lineCap = 'round'; g.stroke();
    const beat = elapsed - Math.floor(elapsed);
    const pop = 1 + 0.3 * (1 - E.out3(prog(beat, 0, 0.3)));
    withT(cx, 6, pop, 0, 1, () => txt(String(n), 0, 0, { w: 900, px: 104, num: true, align: 'center', base: 'middle', color: left <= 3 ? C.coral : C.white }));
    txt('Comment your answer', -208, -30, { w: 800, px: 52, base: 'middle' });
    txt('before the reveal', -208, 38, { w: 800, px: 52, base: 'middle', color: C.amber });
  });
}
/** The moment of the reveal: a ring bursts out of the countdown and the frame flashes. */
function drawRevealFlash(t) {
  const p = prog(t, ph.reveal.t0, 0.7);
  if (p <= 0 || p >= 1) return;
  g.save();
  g.globalAlpha = (1 - p) * 0.55;
  ring(214, BOT_CY, 60 + 1500 * E.out3(p), C.mint, 22 * (1 - p) + 2);
  g.globalAlpha = 0.14 * (1 - prog(t, ph.reveal.t0, 0.25));
  g.fillStyle = C.white; g.fillRect(0, 0, W, H);
  g.restore();
}

// ---------------------------------------------------------------- end card (the same in every video)
function drawEndCard(t, p) {
  const te = t - ph.end.t0;
  g.save();
  g.translate(0, lerp(H, 0, p));
  g.fillStyle = C.paper; g.fillRect(0, 0, W, H + 200);
  g.fillStyle = C.amber; g.fillRect(0, 0, W, 22);
  g.strokeStyle = 'rgba(10,13,19,0.07)'; g.lineWidth = 2;
  for (let y = 120; y < H; y += 68) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
  g.strokeStyle = hexA(C.coral, 0.45);
  for (const x of [50, 60]) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }

  const a = (i) => E.out5(prog(te, 0.16 + i * 0.07, 0.5));
  const rise = (i) => (1 - a(i)) * 70;
  withT(SAFE.l, 300 + rise(0), 1, 0, a(0), () => {
    fillRR(-8, -8, 156, 156, 30, C.ink);
    drawMark(14, 14, 112);
  });
  const words = P.config.channel_name.toUpperCase().split(/\s+/).slice(0, 3);
  let px = words.length >= 3 ? 150 : 208;   // three lines must still end above the safe-area bottom
  for (const w of words) px = Math.min(px, fitPx(w, 900, px, SAFE.r - SAFE.l));
  let y = 520 + px * 0.8;
  words.forEach((w, i) => {
    g.save(); g.globalAlpha = a(1 + i);
    txt(w, SAFE.l - 2, y + rise(1 + i), { w: 900, px, color: C.ink });
    g.restore();
    y += px * 0.98;
  });
  const ruleY = y - px * 0.98 + 44;
  fillRR(SAFE.l, ruleY, 300 * a(3), 14, 7, C.amber);
  g.save(); g.globalAlpha = a(3);
  txt(P.config.format_name.toUpperCase(), SAFE.l, ruleY + 78 + rise(3) * 0.4, { w: 800, px: 32, color: '#4A5266', ls: 4 });
  g.restore();

  const by = Math.max(ruleY + 150, 1080), bh = 250;
  withT(540, by + bh / 2 + rise(4), lerp(0.94, 1, a(4)), 0, a(4), () => {
    fillRR(-450, -bh / 2 + 12, 900, bh, 40, 'rgba(10,13,19,0.25)');
    fillRR(-450, -bh / 2, 900, bh, 40, C.ink);
    const [l1, l2] = P.config.end_lines;
    txt(l1, -402, -40, { w: 900, px: fitPx(l1, 900, 70, 800), color: C.amber, base: 'middle' });
    txt(l2, -402, 46, { w: 800, px: fitPx(l2, 800, 62, 800), color: C.paper, base: 'middle' });
  });
  g.save(); g.globalAlpha = a(5);
  // no upload schedule is promised anywhere: the owner uploads by hand
  const foot = P.config.end_card === 'books' ? 'More puzzles on the channel' : 'Follow for the next one';
  txt(foot, SAFE.l, by + bh + 100 + rise(5) * 0.4, { w: 800, px: 50, color: C.ink });
  const fw = tw(foot, 800, 50);
  const nudge = 8 * Math.sin(te * 5);
  line(SAFE.l + fw + 30 + nudge, by + bh + 84, SAFE.l + fw + 86 + nudge, by + bh + 84, C.ink, 8);
  g.beginPath();
  g.moveTo(SAFE.l + fw + 100 + nudge, by + bh + 84);
  g.lineTo(SAFE.l + fw + 72 + nudge, by + bh + 66);
  g.lineTo(SAFE.l + fw + 72 + nudge, by + bh + 102);
  g.closePath(); g.fillStyle = C.ink; g.fill();
  g.restore();
  g.restore();
}

// ---------------------------------------------------------------- frame
function drawFrame(t) {
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.globalAlpha = 1;
  drawBackground(t);
  const endP = E.out5(prog(t, ph.end.t0, 0.5));
  if (endP < 1) {
    drawFooter(t);
    drawHeader();
    drawHeadline(t);
    g.save(); g.translate(0, look.stageDy); scene.draw(t); g.restore();
    drawCountdown(t);
    drawCaption(t);
    drawRevealFlash(t);
  }
  if (endP > 0) drawEndCard(t, endP);
}
