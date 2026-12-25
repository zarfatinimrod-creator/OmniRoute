'use strict';
/*
 * One drawn scene per puzzle format.  A scene draws inside the stage
 * (x 90-990, y 596-1246) and animates from what the verifier computed
 * (V = payload.verify.details), so the picture cannot disagree with the
 * checked solution.  Engine helpers: txt, card, pill, withT, arcArrow,
 * checkMark, crossMark, stepT(k), cue(name), introP(t, i), E.*, C.*.
 */

/** Scale bump that starts at t0 and settles. */
const bump = (t, t0, amount = 0.14, dur = 0.36) => (t < t0 ? 1 : 1 + amount * (1 - E.out3(prog(t, t0, dur))));
const lastStepT = () => Math.max(...Object.values(T.steps));

// ============================================================ F1 number sequence
SCENES.sequence = {
  init() {
    const n = S.puzzle.shown.length + 1;
    const gapX = (SAFE.r - SAFE.l - 132) / (n - 1), stepY = Math.min(72, 360 / (n - 1));
    this.cw = Math.min(132, gapX - 16); this.ch = 124;
    this.pos = Array.from({ length: n }, (_, i) => ({ x: SAFE.l + 66 + i * gapX, y: 1152 - i * stepY }));
    this.jumps = V.jumps.concat([V.next_jump]);
  },
  arc(i) {
    const a = this.pos[i], b = this.pos[i + 1], top = this.ch / 2 + 10;
    return { x0: a.x + 14, y0: a.y - top, x1: b.x - 14, y1: b.y - top, lx: (a.x + b.x) / 2 - 8, ly: (a.y + b.y) / 2 - top - 72 };
  },
  draw(t) {
    const shown = S.puzzle.shown, n = shown.length + 1, terms = cue('terms'), said = cue('jumps');
    const flipT = lastStepT() + 0.2, flip = prog(t, flipT, 0.5);
    // jumps between the shown terms, then the jump into the unknown
    for (let i = 0; i < n - 1; i++) {
      const last = i === n - 2, t0 = last ? stepT(3) : stepT(1) + i * 0.16;
      const p = E.out3(prog(t, t0, 0.42));
      if (p <= 0) continue;
      const a = this.arc(i), col = last ? C.mint : accent;
      arcArrow(a.x0, a.y0, a.x1, a.y1, 76, hexA(col, 0.95), p, 7);
      const pop = E.outBack(prog(t, t0 + 0.2, 0.36));
      const beat = said && said.words[i] ? bump(t, said.words[i].t0, 0.3) : 1;
      withT(a.lx, a.ly, pop * beat, 0, clamp(pop * 2), () => txt('+' + this.jumps[i], 0, 0, { w: 900, px: 46, num: true, color: col, align: 'center', base: 'middle' }));
    }
    if (S.puzzle.jump_note) {
      for (let i = 0; i < n - 2; i++) {
        const a = this.arc(i), b = this.arc(i + 1);
        const p = E.outBack(prog(t, stepT(2) + i * 0.13, 0.36));
        withT((a.lx + b.lx) / 2 - 26, (a.ly + b.ly) / 2 - 70, p, 0, clamp(p * 2), () => pill(S.puzzle.jump_note, 0, 0, { px: 30, bg: hexA(C.mint, 0.16), color: C.mint, stroke: hexA(C.mint, 0.6), padX: 13 }));
      }
    }
    // the chips, climbing like stairs
    for (let i = 0; i < n; i++) {
      const pos = this.pos[i], unknown = i === n - 1;
      const p = E.outBack(introP(t, i));
      let s = lerp(0.6, 1, p), hot = 0;
      if (terms && terms.words[i]) { s *= bump(t, terms.words[i].t0, 0.16); hot = 1 - prog(t, terms.words[i].t0, 0.5); if (t < terms.words[i].t0) hot = 0; }
      if (unknown && flip <= 0) s *= 1 + 0.035 * Math.sin(t * 4.2);
      const squash = unknown ? Math.abs(Math.cos(Math.PI * flip)) : 1;
      g.save();
      g.translate(pos.x, pos.y); g.scale(s * Math.max(0.04, squash), s); g.globalAlpha = clamp(0.35 + p);
      const w = this.cw, h = this.ch;
      if (!unknown) {
        card(-w / 2, -h / 2, w, h, 26, C.panel, { stroke: hot > 0 ? hexA(accent, 0.25 + 0.75 * hot) : 'rgba(255,255,255,0.12)', lw: hot > 0 ? 4 : 2 });
        txt(String(shown[i]), 0, 5, { w: 900, px: fitPx(String(shown[i]), 900, 82, w - 26, true), num: true, align: 'center', base: 'middle' });
      } else if (flip < 0.5) {
        card(-w / 2, -h / 2, w, h, 26, accent);
        txt('?', 0, 5, { w: 900, px: 86, color: C.ink, align: 'center', base: 'middle' });
      } else {
        card(-w / 2, -h / 2, w, h, 26, C.mint);
        txt(String(V.next), 0, 5, { w: 900, px: fitPx(String(V.next), 900, 82, w - 26, true), num: true, color: C.ink, align: 'center', base: 'middle' });
      }
      g.restore();
    }
    // the sum that lands on the answer
    const sp = E.outBack(prog(t, lastStepT(), 0.45));
    if (sp > 0) {
      const text = `${shown[shown.length - 1]} + ${V.next_jump} = `, ans = String(V.next);
      const px = 62, w1 = tw(text, 900, px, true), w2 = tw(ans, 900, px, true), bw = w1 + w2 + 64;
      withT(SAFE.r - bw / 2, 1158, lerp(0.7, 1, sp), 0, clamp(sp * 2), () => {
        card(-bw / 2, -62, bw, 124, 30, C.panel, { stroke: hexA(C.mint, 0.7), lw: 3 });
        txt(text, -bw / 2 + 32, 4, { w: 900, px, num: true, base: 'middle' });
        txt(ans, -bw / 2 + 32 + w1, 4, { w: 900, px, num: true, base: 'middle', color: C.mint });
      });
    }
  },
};

// ============================================================ F2 matchstick equation
function drawMatch(x, y, rot, len, o = {}) {
  const s = o.scale === undefined ? 1 : o.scale;
  if (s <= 0.01) return;
  g.save();
  g.translate(x, y); g.rotate(rot); g.scale(s, s);
  if (o.alpha !== undefined) g.globalAlpha *= o.alpha;
  if (o.glow) {
    fillRR(-len / 2 - 22, -28, len + 50, 56, 28, hexA(C.amber, 0.22 * o.glow));
    fillRR(-len / 2 - 12, -18, len + 30, 36, 18, hexA(C.amber, 0.4 * o.glow));
  }
  const drop = o.drop === undefined ? 7 : o.drop, sx = Math.sin(rot) * drop, sy = Math.cos(rot) * drop;
  g.fillStyle = 'rgba(0,0,0,0.36)';
  rr(-len / 2 + sx, -8.5 + sy, len, 17, 8.5); g.fill();
  g.beginPath(); g.ellipse(len / 2 - 4 + sx, sy, 16, 13, 0, 0, Math.PI * 2); g.fill();
  const wood = g.createLinearGradient(0, -9, 0, 9);
  wood.addColorStop(0, '#F8E6C0'); wood.addColorStop(1, '#D3A05E');
  rr(-len / 2, -8.5, len, 17, 8.5); g.fillStyle = wood; g.fill();
  if (o.shine) { rr(-len / 2, -8.5, len, 17, 8.5); g.fillStyle = `rgba(255,255,255,${0.5 * o.shine})`; g.fill(); }
  g.beginPath(); g.ellipse(len / 2 - 4, 0, 16, 13, 0, 0, Math.PI * 2); g.fillStyle = C.coral; g.fill();
  g.beginPath(); g.ellipse(len / 2 - 8, -4.5, 5.5, 3.6, 0, 0, Math.PI * 2); g.fillStyle = 'rgba(255,255,255,0.6)'; g.fill();
  g.restore();
}
SCENES.matchstick = {
  init() {
    this.L = 108; this.dw = 128; this.dh = 236; this.top = 772;
    const widths = [this.dw, 104, this.dw, 104, this.dw], gap = 34;
    let x = 540 - (widths.reduce((a, b) => a + b, 0) + gap * 4) / 2;
    this.slots = widths.map((w) => { const o = { x, w }; x += w + gap; return o; });
    this.mv = V.moves[0];
    this.matches = [];
    V.segments.forEach((segs, si) => { for (const seg of segs) this.matches.push({ si, seg, moving: si === this.mv.from.slot && seg === this.mv.from.seg }); });
    this.from = this.place(this.mv.from.slot, this.mv.from.seg);
    this.to = this.place(this.mv.to.slot, this.mv.to.seg);
    const fin = (v, d) => (Number.isFinite(v) ? v : d);
    this.tGlow = stepT(1); this.tLift = fin(stepT(2), this.tGlow + 0.7);
    this.tFly = fin(stepT(3), this.tLift + 0.7); this.tTrue = Math.max(lastStepT(), this.tFly + 0.9);
  },
  place(si, seg) {
    const s = this.slots[si], w = s.w, h = this.dh, L = this.L, up = -Math.PI / 2;
    if (si % 2 === 0) {
      const m = { a: [w / 2, 10, 0], g: [w / 2, h / 2, 0], d: [w / 2, h - 10, 0], f: [10, 10 + L / 2, up], b: [w - 10, 10 + L / 2, up], e: [10, 10 + 1.5 * L, -up], c: [w - 10, 10 + 1.5 * L, -up] }[seg];
      return { x: s.x + m[0], y: this.top + m[1], rot: m[2], len: 92 };
    }
    const m = { h: [0, 0, 0], v: [0, 0, up], t: [0, -25, 0], u: [0, 25, 0] }[seg];
    return { x: s.x + w / 2 + m[0], y: this.top + h / 2 + m[1], rot: m[2], len: 84 };
  },
  draw(t) {
    const spaced = (s) => [...s].join(' ').replace(/-/g, '−');
    fillRR(SAFE.l, 652, 900, 548, 46, hexA(C.panel, 0.62));
    strokeRR(SAFE.l, 652, 900, 548, 46, 'rgba(255,255,255,0.08)', 2);
    const band = ((t * 360) % 2100) - 500;
    let k = 0;
    for (const m of this.matches) {
      const p = E.outBack(introP(t, k++, 0.014));
      if (m.moving) continue;
      const q = this.place(m.si, m.seg);
      drawMatch(q.x, q.y, q.rot + (1 - p) * 0.5, q.len, { scale: lerp(0.5, 1, p), alpha: clamp(0.4 + p), shine: Math.exp(-Math.pow((q.x - band) / 80, 2)) });
    }
    // the place the match leaves, shown as a dashed outline
    const lift = E.out3(prog(t, this.tLift, 0.35)), fly = E.inOut(prog(t, this.tFly, 0.75)), land = prog(t, this.tFly + 0.75, 0.32);
    if (lift > 0) {
      g.save(); g.translate(this.from.x, this.from.y); g.rotate(this.from.rot);
      g.globalAlpha = 0.5 * lift; g.setLineDash([10, 9]);
      strokeRR(-this.from.len / 2 - 6, -13, this.from.len + 22, 26, 13, C.mute, 3);
      g.restore();
    }
    const glow = t < this.tGlow ? 0 : (0.55 + 0.45 * Math.sin((t - this.tGlow) * 9)) * (1 - land);
    const p0 = E.outBack(introP(t, 3, 0.014));
    const hover = lift * (1 - fly);   // lifted clear of the digit, so the new digit can be read
    drawMatch(lerp(this.from.x, this.to.x, fly) + 50 * hover,
      lerp(this.from.y, this.to.y, fly) - 170 * Math.sin(Math.PI * fly) - 64 * hover,
      lerp(this.from.rot, this.to.rot, fly) + 0.55 * Math.sin(Math.PI * fly) + (0.34 + 0.06 * Math.sin(t * 5)) * hover,
      this.from.len, { scale: lerp(0.5, 1, p0) * (1 + 0.16 * lift * (1 - land) + 0.1 * Math.sin(Math.PI * land)), glow, drop: 7 + 18 * lift * (1 - land) });
    // verdict: the equation in plain digits, with a cross and then a check
    const q = prog(t, this.tTrue, 0.4), y = 1112, px = 76;
    const before = spaced(V.start), after = spaced(this.mv.result);
    g.save(); g.globalAlpha = (1 - q) * E.out3(introP(t, 6));
    const wb = tw(before, 900, px, true);
    txt(before, 540 - 44, y - 24 * q, { w: 900, px, num: true, color: C.mute, align: 'center', base: 'middle' });
    crossMark(540 - 44 + wb / 2 + 62, y - 24 * q, 58, C.coral);
    g.restore();
    if (q > 0) {
      const pop = E.outBack(prog(t, this.tTrue + 0.1, 0.4)), wa = tw(after, 900, px, true);
      withT(540, y, lerp(0.7, 1, pop), 0, clamp(pop * 2), () => {
        txt(after, -44, 0, { w: 900, px, num: true, color: C.white, align: 'center', base: 'middle' });
        checkMark(-44 + wa / 2 + 62, 0, 64, C.mint, prog(t, this.tTrue + 0.25, 0.35));
      });
    }
    const flipS = Math.abs(Math.cos(Math.PI * prog(t, this.tTrue, 0.36))), ok = t >= this.tTrue + 0.18;
    const word = ok ? 'TRUE' : 'NOT TRUE', pw = tw(word, 800, 30, false, 4) + 52;
    g.save(); g.translate(SAFE.l + 34 + pw / 2, 712); g.scale(1, Math.max(0.05, flipS)); g.globalAlpha = E.out3(introP(t, 4));
    if (ok) pill(word, 0, 0, { px: 30, bg: C.mint, color: C.ink, ls: 4, padX: 26, num: false });
    else pill(word, 0, 0, { px: 30, bg: hexA(C.coral, 0.14), color: C.coral, stroke: hexA(C.coral, 0.7), ls: 4, padX: 26, num: false });
    g.restore();
  },
};

// ============================================================ F3 odd one out
SCENES.odd_one_out = {
  init() {
    const xs = [240, 540, 840, 390, 690], ys = [776, 776, 776, 1046, 1046];
    this.tiles = S.puzzle.tiles.map((v, i) => ({ v, x: xs[i], y: ys[i], rot: (rng() - 0.5) * 0.1, ph: rng() * 6.28, ok: V.ok[i], tag: V.tags[i] }));
    this.spot = S.puzzle.tiles.indexOf(S.puzzle.spotlight);
    let order = 0;
    this.tiles.forEach((tile) => { tile.order = tile.ok ? order++ : -1; });
  },
  draw(t) {
    const rt = ph.reveal.t0, oddTagT = lastStepT(), w = 252, h = 204;
    this.tiles.forEach((tile, i) => {
      const p = E.outBack(introP(t, i, 0.06));
      const marked = tile.ok ? 0 : E.out3(prog(t, rt + 0.05, 0.3));
      const shake = !tile.ok && t > rt ? Math.sin((t - rt) * 42) * 12 * (1 - prog(t, rt, 0.55)) : 0;
      const dim = tile.ok ? 1 - 0.5 * prog(t, oddTagT + 0.2, 0.4) : 1;
      let s = lerp(0.55, 1, p);
      if (i === this.spot) s *= bump(t, stepT(2), 0.14, 0.6);
      if (!tile.ok) s *= bump(t, rt, 0.12, 0.5);
      const spotOn = i === this.spot && t >= stepT(2) && t < oddTagT;
      g.save();
      g.translate(tile.x + shake, tile.y + Math.sin(t * 1.5 + tile.ph) * 6); g.rotate(tile.rot * p); g.scale(s, s);
      g.globalAlpha = clamp(0.35 + p) * (spotOn ? 1 : dim);
      card(-w / 2, -h / 2, w, h, 32, tile.ok ? C.paper : mixHex(C.paper, C.coral, marked), { drop: 12, shadow: 'rgba(0,0,0,0.45)' });
      if (spotOn) strokeRR(-w / 2 - 7, -h / 2 - 7, w + 14, h + 14, 38, C.amber, 6);
      txt(String(tile.v), 0, 6, { w: 900, px: 122, num: true, color: tile.ok ? C.ink : mixHex(C.ink, C.white, marked), align: 'center', base: 'middle' });
      const tagT = tile.ok ? stepT(1) + tile.order * 0.2 : oddTagT;
      const tp = E.outBack(prog(t, tagT, 0.4));
      if (tp > 0 && tile.tag) {
        const col = tile.ok ? C.mint : C.coral;
        withT(0, h / 2 + 4, tp, 0, clamp(tp * 2), () => pill(tile.tag, 0, 0, { px: 36, h: 62, bg: C.ink, color: col, stroke: col, padX: 22 }));
        withT(w / 2 - 14, -h / 2 + 14, tp, 0, clamp(tp * 2), () => {
          circle(0, 0, 30, col);
          if (tile.ok) checkMark(0, 1, 34, C.ink, 1, 7); else crossMark(0, 0, 34, C.ink, 1, 7);
        });
      }
      g.restore();
    });
  },
};

// ============================================================ F4 logic riddle
const PERSON_COLOURS = { red: C.coral, blue: C.sky, green: C.mint, yellow: C.amber, violet: C.violet };
function wrapText(str, weight, px, maxW) {
  const lines = [];
  let cur = '';
  for (const word of str.split(' ')) {
    const next = cur ? cur + ' ' + word : word;
    if (cur && tw(next, weight, px) > maxW) { lines.push(cur); cur = word; } else cur = next;
  }
  if (cur) lines.push(cur);
  return lines;
}
SCENES.logic = {
  init() {
    const people = S.puzzle.people, n = people.length, bw = Math.min(284, (900 - 24 * (n - 1)) / n);
    this.bw = bw;
    this.who = people.map((pp, i) => ({
      name: pp.name, x: SAFE.l + bw / 2 + i * (bw + (900 - n * bw) / Math.max(1, n - 1)),
      col: PERSON_COLOURS[pp.name.toLowerCase()] || [C.coral, C.sky, C.mint, C.amber][i % 4],
      honest: V.honest[i], blink: 2.6 + rng() * 1.6, off: rng() * 3, ph: rng() * 6.28, markT: Infinity,
      says: (S.puzzle.statements.find((s) => s.speaker === i) || {}).text || '',
    }));
    (S.puzzle.steps || []).forEach((st, k) => (st.mark || []).forEach((i) => { this.who[i].markT = Math.min(this.who[i].markT, stepT(k + 1)); }));
    this.who.forEach((w) => { if (!Number.isFinite(w.markT)) w.markT = lastStepT(); });
  },
  body(i, col) {
    g.fillStyle = col;
    if (i % 3 === 0) { rr(-86, -80, 172, 160, 46); g.fill(); } else if (i % 3 === 1) { g.beginPath(); g.ellipse(0, 0, 90, 82, 0, 0, Math.PI * 2); g.fill(); } else {
      g.beginPath(); g.moveTo(0, -84); g.lineTo(92, 70); g.lineTo(-92, 70); g.closePath();
      g.lineJoin = 'round'; g.lineWidth = 30; g.strokeStyle = col; g.stroke(); g.fill();
    }
  },
  draw(t) {
    const rt = ph.reveal.t0, n = this.who.length;
    let speaker = -1;
    this.who.forEach((w, i) => { const c = cue('say:' + i); if (c && t >= c.t0 && t < c.t1) speaker = i; });
    this.who.forEach((w, i) => {
      const say = cue('say:' + i), hyp = cue('if:' + i);
      const p = E.outBack(introP(t, i, 0.07));
      const marked = prog(t, w.markT, 0.3), liar = !w.honest;
      const talking = speaker === i;
      // speech bubble
      const bx = w.x, by = 800, bw = this.bw, bh = 204;
      const bs = lerp(0.6, 1, p) * (say ? bump(t, say.t0, 0.1, 0.45) : 1);
      withT(bx, by, bs, 0, clamp(0.35 + p) * (liar ? 1 - 0.45 * marked : 1), () => {
        const edge = talking ? w.col : (w.honest && marked > 0 ? C.mint : null);
        g.beginPath(); g.moveTo(-26, bh / 2 - 4); g.lineTo(0, bh / 2 + 44); g.lineTo(26, bh / 2 - 4); g.closePath();
        g.fillStyle = C.paper; g.fill();
        fillRR(-bw / 2, -bh / 2, bw, bh, 34, C.paper);
        if (edge) strokeRR(-bw / 2, -bh / 2, bw, bh, 34, edge, 7);
        let px = 42, lines = wrapText(w.says, 800, px, bw - 40);
        while (lines.length > 3 && px > 30) { px -= 2; lines = wrapText(w.says, 800, px, bw - 40); }
        lines.forEach((ln, k) => txt(ln, 0, (k - (lines.length - 1) / 2) * px * 1.2 + 3, { w: 800, px, color: C.ink, align: 'center', base: 'middle' }));
      });
      // the guard
      const jump = w.honest && t >= w.markT ? -44 * Math.abs(Math.sin((t - w.markT) * 6)) * Math.exp(-(t - w.markT) * 2.2) : 0;
      const y = 1092 + Math.sin(t * 1.9 + w.ph) * 5 + (talking ? -8 * Math.abs(Math.sin(t * 9)) : 0) + jump + (liar ? 10 * marked : 0);
      const col = liar ? mixHex(w.col, '#3A4358', 0.66 * marked) : w.col;
      const glowOn = w.honest && t >= rt + 0.1;
      withT(w.x, y, lerp(0.55, 1, p), 0, clamp(0.35 + p), () => {
        if (glowOn) { const gp = E.out3(prog(t, rt + 0.1, 0.4)); ring(0, 0, 100 + 4 * Math.sin(t * 5), hexA(C.mint, 0.75 * gp), 7); }
        fillRR(-74, 84, 148, 16, 8, 'rgba(0,0,0,0.3)');
        this.body(i, col);
        const tri = i % 3 === 2, ey = tri ? 6 : -16, look = speaker >= 0 && speaker !== i ? Math.sign(this.who[speaker].x - w.x) * 7 : 0;
        const shut = ((t + w.off) % w.blink) < 0.12 ? 0.12 : 1;
        for (const sx of [-32, 32]) {
          g.save(); g.translate(sx * (tri ? 0.8 : 1), ey); g.scale(1, shut);
          circle(0, 0, 21, C.white); circle(look, liar ? 7 * marked : 0, 10, C.ink);
          g.restore();
        }
        const my = tri ? 46 : 36;
        g.strokeStyle = C.ink; g.lineWidth = 7; g.lineCap = 'round';
        if (talking) { g.beginPath(); g.ellipse(0, my, 15, 4 + 10 * Math.abs(Math.sin(t * 17)), 0, 0, Math.PI * 2); g.fillStyle = C.ink; g.fill(); } else {
          const bend = liar ? lerp(8, -8, marked) : 8;
          g.beginPath(); g.moveTo(-17, my); g.quadraticCurveTo(0, my + bend, 17, my); g.stroke();
        }
      });
      txt(w.name.toUpperCase(), w.x, 1224, { w: 800, px: 30, color: col, align: 'center', ls: 5 });
      // "what if this one is honest?" while the voice tests the idea
      if (hyp) {
        const until = Math.min(...Object.values(T.steps).filter((s) => s > hyp.t0).concat([ph.reveal.t1]));
        const hp = E.outBack(prog(t, hyp.t0, 0.35)) * (1 - prog(t, until - 0.05, 0.2));
        withT(w.x, 962, hp, -0.06, clamp(hp * 2), () => pill('IF HONEST?', 0, 0, { px: 30, bg: C.amber, color: C.ink, ls: 3, padX: 20, num: false }));
      }
      // the stamp
      if (t >= w.markT) {
        const sp = E.out5(prog(t, w.markT, 0.3)), word = w.honest ? 'HONEST' : 'LIAR', sc = w.honest ? C.mint : C.coral;
        withT(w.x, 924, lerp(2.4, 1, sp), -0.17, clamp(sp * 1.5), () => {
          const sw = tw(word, 900, 50, false, 6) + 44;
          fillRR(-sw / 2, -40, sw, 80, 16, hexA(C.ink, 0.9));
          strokeRR(-sw / 2, -40, sw, 80, 16, sc, 7);
          txt(word, 3, 4, { w: 900, px: 50, color: sc, align: 'center', base: 'middle', ls: 6 });
        });
      }
    });
  },
};

// ============================================================ F5 pattern grid
const GRID_SEG = {
  top: [-1, -1, 1, -1], right: [1, -1, 1, 1], bottom: [-1, 1, 1, 1], left: [-1, -1, -1, 1],
  diag_down: [-1, -1, 1, 1], diag_up: [-1, 1, 1, -1], mid_h: [-1, 0, 1, 0], mid_v: [0, -1, 0, 1],
};
function drawFigure(cx, cy, half, segs, color, lw, alphaOf) {
  for (const name of segs) {
    const q = GRID_SEG[name], a = alphaOf ? alphaOf(name) : 1;
    if (a <= 0.01) continue;
    g.save(); g.globalAlpha *= a;
    line(cx + q[0] * half, cy + q[1] * half, cx + q[2] * half, cy + q[3] * half, typeof color === 'function' ? color(name) : color, lw);
    g.restore();
  }
}
SCENES.grid = {
  init() {
    this.cell = 168; this.gap = 14; this.gx = SAFE.l; this.gy = STAGE_CY - (3 * 168 + 2 * 14) / 2;
    this.ox = this.gx + 532 + 44; this.ow = SAFE.r - this.ox; this.oh = 120; this.og = (532 - 4 * 120) / 3;
    this.answer = 'ABCD'.indexOf(P.verify.answer);
    const c = S.puzzle.cells;
    this.shared = (r) => c[r][0].filter((s) => c[r][1].includes(s));
  },
  centre(r, col) { return { x: this.gx + col * (this.cell + this.gap) + this.cell / 2, y: this.gy + r * (this.cell + this.gap) + this.cell / 2 }; },
  rowBox(r, color, alpha, lw = 6) {
    if (alpha <= 0.01) return;
    g.save(); g.globalAlpha *= alpha;
    strokeRR(this.gx - 9, this.gy + r * (this.cell + this.gap) - 9, 532 + 18, this.cell + 18, 32, color, lw);
    g.restore();
  },
  draw(t) {
    const cells = S.puzzle.cells, rt = ph.reveal.t0, rows = cue('rows'), size = this.cell;
    const s1 = stepT(1), s2 = stepT(2), s3 = stepT(3), s4 = lastStepT();
    const flash = (t0) => (t < t0 ? 0 : 0.55 + 0.45 * Math.sin((t - t0) * 10));
    for (let r = 0; r < 3; r++) {
      for (let col = 0; col < 3; col++) {
        const { x, y } = this.centre(r, col), p = E.outBack(introP(t, r * 3 + col, 0.022));
        withT(x, y, lerp(0.55, 1, p), 0, clamp(0.35 + p), () => {
          if (cells[r][col]) {
            card(-size / 2, -size / 2, size, size, 26, C.panel, { stroke: 'rgba(255,255,255,0.1)', drop: 8 });
            const hot = r === 0 && col < 2 && t >= s2 && t < s3 ? this.shared(0) : [];
            drawFigure(0, 0, 50, cells[r][col], (name) => (hot.includes(name) ? C.coral : C.paper), 10, (name) => (hot.includes(name) ? flash(s2) : 1));
          } else {
            fillRR(-size / 2, -size / 2, size, size, 26, hexA(accent, 0.08));
            g.save(); g.setLineDash([16, 13]); strokeRR(-size / 2, -size / 2, size, size, 26, t >= s4 ? C.mint : accent, 5); g.restore();
            const q = 1 - prog(t, s3, 0.25);
            withT(0, 4, (1 + 0.05 * Math.sin(t * 4.2)) * q, 0, q, () => txt('?', 0, 0, { w: 900, px: 96, color: accent, align: 'center', base: 'middle' }));
          }
        });
      }
    }
    // question: a band runs down the rows while the voice says "every row"
    if (rows) for (let r = 0; r < 3; r++) this.rowBox(r, accent, Math.max(0, 1 - Math.abs((t - rows.t0) / (rows.t1 - rows.t0) * 3.4 - 0.5 - r)) * (t >= rows.t0 && t < rows.t1 + 0.3 ? 1 : 0));
    // reveal: top row first, then the same move in the bottom row
    this.rowBox(0, accent, E.out3(prog(t, s1, 0.3)) * (1 - prog(t, s3 - 0.1, 0.2)));
    this.rowBox(2, accent, E.out3(prog(t, s3, 0.3)) * (1 - prog(t, s4 + 0.6, 0.3)));
    if (t >= s2 && t < s3) { const c = this.centre(0, 2); g.save(); g.globalAlpha = flash(s2) * 0.9; strokeRR(c.x - size / 2 - 4, c.y - size / 2 - 4, size + 8, size + 8, 30, C.mint, 6); g.restore(); }
    if (t >= s3) {
      const dest = this.centre(2, 2), slide = E.inOut(prog(t, s3 + 0.1, 0.65)), gone = prog(t, s3 + 1.15, 0.45), done = prog(t, s4, 0.35);
      const cancelled = V.cancelled;
      [0, 1].forEach((col) => {
        const from = this.centre(2, col), tint = col === 0 ? C.amber : C.sky;
        drawFigure(lerp(from.x, dest.x, slide), lerp(from.y, dest.y, slide), 50, cells[2][col],
          (name) => (cancelled.includes(name) && slide >= 1 ? C.coral : mixHex(tint, C.mint, done)), 10,
          (name) => (cancelled.includes(name) ? (slide >= 1 ? (1 - gone) * (0.5 + 0.5 * Math.sin((t - s3) * 14)) + 0 : 0.95) : 0.95));
      });
    }
    // the four options
    for (let i = 0; i < 4; i++) {
      const x = this.ox, y = this.gy + i * (this.oh + this.og), p = E.outBack(introP(t, 9 + i, 0.022));
      const right = i === this.answer, pick = right ? E.out3(prog(t, rt + 0.05, 0.3)) : 0;
      const dim = right ? 1 : 1 - 0.6 * prog(t, rt + 0.1, 0.4);
      withT(x + this.ow / 2, y + this.oh / 2, lerp(0.55, 1, p) * (right ? bump(t, rt, 0.1, 0.5) * bump(t, s4, 0.1, 0.5) : 1), 0, clamp(0.35 + p) * dim, () => {
        card(-this.ow / 2, -this.oh / 2, this.ow, this.oh, 26, C.panel, { stroke: pick > 0 ? C.mint : 'rgba(255,255,255,0.1)', lw: pick > 0 ? 6 : 2, drop: 8 });
        const bx = -this.ow / 2 + 64, col = pick > 0 ? C.mint : accent;
        circle(bx, 0, 36, pick > 0 ? C.mint : hexA(accent, 0.16));
        if (!pick) ring(bx, 0, 36, hexA(accent, 0.8), 3);
        txt('ABCD'[i], bx, 3, { w: 900, px: 44, color: pick > 0 ? C.ink : col, align: 'center', base: 'middle' });
        drawFigure(this.ow / 2 - 98, 0, 38, S.puzzle.options[i], pick > 0 ? C.mint : C.paper, 8);
      });
    }
  },
};

// ============================================================ F6 balance scales
const SHAPE_COLOURS = { tri: C.amber, sq: C.sky, cir: C.coral };
function drawItem(kind, x, y, s, alpha, t) {
  // (x, y) is the middle of the item's base; s scales it around that point
  withT(x, y, s, 0, alpha, () => {
    if (typeof kind === 'number' || kind === '?') {
      const q = kind === '?', col = q ? C.amber : C.paper;
      if (q) {   // the unknown is marked by a ping around the weight, never by a tilted beam
        const u = (t * 0.8) % 1;
        ring(0, -46, 62 + 34 * E.out3(u), hexA(C.amber, 0.8 * (1 - u)), 6);
      }
      fillRR(-19, -100, 38, 22, 8, col);
      fillRR(-46, -84, 92, 84, 16, col);
      withT(0, -40, q ? 1 + 0.07 * Math.sin(t * 4.5) : 1, 0, 1, () => txt(String(kind), 0, 0, { w: 900, px: fitPx(String(kind), 900, 60, 76, true), num: true, color: C.ink, align: 'center', base: 'middle' }));
    } else if (kind === 'tri') {
      g.beginPath(); g.moveTo(0, -80); g.lineTo(44, -7); g.lineTo(-44, -7); g.closePath();
      g.lineJoin = 'round'; g.lineWidth = 14; g.strokeStyle = SHAPE_COLOURS.tri; g.fillStyle = SHAPE_COLOURS.tri; g.stroke(); g.fill();
    } else if (kind === 'sq') fillRR(-44, -88, 88, 88, 15, SHAPE_COLOURS.sq);
    else circle(0, -45, 45, SHAPE_COLOURS[kind] || C.coral);
  });
}
SCENES.balance = {
  init() {
    const scales = S.puzzle.scales, n = scales.length, spacing = Math.min(200, 600 / n);
    this.scales = scales.map((sc, k) => ({
      py: STAGE_CY - ((n - 1) * spacing) / 2 + k * spacing + 58, ph: rng() * 6.28, unknown: (sc.left.concat(sc.right)).includes('?'),
      states: [{ t: -Infinity, left: sc.left, right: sc.right }], glow: [],
    }));
    (S.puzzle.steps || []).forEach((st, i) => {
      const sc = this.scales[st.scale], t0 = stepT(i + 1);
      if (st.left) sc.states.push({ t: t0, left: st.left, right: st.right });
      if (st.glow) sc.glow.push([t0, Math.min(...Object.values(T.steps).filter((s) => s > t0).concat([ph.reveal.t1]))]);
    });
  },
  /** Items of one pan, tweened from the previous state to the current one. */
  pan(t, prev, cur, t0, cx) {
    const q = prev ? prog(t, t0, 0.7) : 1, gap = 104, xOf = (i, n) => cx + (i - (n - 1) / 2) * gap;
    const used = new Set(), from = cur.map((item) => {
      if (!prev) return -1;
      const j = prev.findIndex((p, idx) => p === item && !used.has(idx));
      if (j >= 0) used.add(j);
      return j;
    });
    if (prev) prev.forEach((item, j) => { if (!used.has(j)) drawItem(item, xOf(j, prev.length), -22 - 60 * E.out3(q), 1, 1 - E.out3(clamp(q * 1.5)), t); });
    cur.forEach((item, i) => {
      if (from[i] >= 0) drawItem(item, lerp(xOf(from[i], prev.length), xOf(i, cur.length), E.inOut(q)), -22, 1, 1, t);
      else { const a = prev ? E.outBack(prog(q, 0.4, 0.6)) : 1; drawItem(item, xOf(i, cur.length), -22, a, clamp(a * 2), t); }
    });
  },
  /** State index and beam angle of one scale at time t. */
  pose(sc, t) {
    let j = 0;
    while (j + 1 < sc.states.length && t >= sc.states[j + 1].t) j++;
    // Every scale is drawn level, the one with the unknown too: the voice says "all three
    // scales are balanced", and a beam that leans would also hint at which side is heavier.
    // A beam only swings, and settles, right after its weights change in the explanation.
    let tilt = 0.003 * Math.sin(t * 1.4 + sc.ph);   // about one pixel at the beam ends
    if (j > 0) { const since = t - sc.states[j].t; tilt += (sc.unknown ? 0.07 : 0.035) * Math.exp(-3.2 * since) * Math.cos(9 * since); }
    return { j, tilt };
  },
  probe(t) { return { tilts: this.scales.map((sc) => this.pose(sc, t).tilt) }; },
  draw(t) {
    this.scales.forEach((sc, k) => {
      const p = E.outBack(introP(t, k, 0.09));
      const { j, tilt } = this.pose(sc, t);
      const cur = sc.states[j], prev = j > 0 ? sc.states[j - 1] : null;
      for (const [a, b] of sc.glow) {
        const gp = E.out3(prog(t, a, 0.3)) * (1 - prog(t, b - 0.1, 0.25));
        if (gp > 0.01) { g.save(); g.globalAlpha = gp * (0.7 + 0.3 * Math.sin((t - a) * 8)); strokeRR(SAFE.l + 4, sc.py - 132, 892, 208, 34, accent, 6); g.restore(); }
      }
      withT(540, sc.py, lerp(0.6, 1, p), 0, clamp(0.35 + p), () => {
        g.beginPath(); g.moveTo(0, 0); g.lineTo(50, 60); g.lineTo(-50, 60); g.closePath(); g.fillStyle = '#3B4A6B'; g.fill();
        fillRR(-150, 58, 300, 12, 6, '#3B4A6B');
        circle(-396, 40, 25, hexA(accent, 0.16)); ring(-396, 40, 25, hexA(accent, 0.7), 3);
        txt(String(k + 1), -396, 43, { w: 900, px: 30, color: accent, align: 'center', base: 'middle', num: true });
        g.save(); g.rotate(tilt);
        fillRR(-410, -8, 820, 16, 8, C.paper);
        for (const side of [-1, 1]) fillRR(side * 222 - 172, -22, 344, 14, 7, '#AEB9CE');
        this.pan(t, prev && prev.left, cur.left, cur.t, -222);
        this.pan(t, prev && prev.right, cur.right, cur.t, 222);
        g.restore();
        circle(0, 0, 14, C.ink); ring(0, 0, 14, C.paper, 5);
      });
    });
  },
};
