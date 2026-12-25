/* Margin Line UI: drawing, input, screens, saving, hints and the portal glue.
   Depends on QPP (engine), QPP_LEVELS, QStore, QAudio, QPP_PORTAL, QPP_CONFIG. */
(function () {
  'use strict';
  var Q = window.QPP;
  var DATA = window.QPP_LEVELS;
  var LEVELS = DATA.levels;
  var CHAPTERS = DATA.chapters;
  var CFG = window.QPP_CONFIG || { version: 'dev', target: 'itch' };
  var portal = window.QPP_PORTAL;
  var params = new URLSearchParams(location.search);
  var CAPTURE = params.get('capture');
  var REDUCED = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var COLORS = { paper: '#f6f1e4', grid: '#b9cbe0', rule: '#d9a3a3', ink: '#2f2f2f', ink2: '#5b5750', bad: '#9b2c2c' };
  var CW = 26; // row clue strip, at least (strips() widens it for big digits)
  var CH = 26; // column clue strip, at least
  var PAD = 4; // room for the frame stroke
  var LAND_GAP = 32; // gap between board and side column in landscape (#app.land gap in style.css)
  var HINT_COOLDOWN = 60000;
  // Store covers draw this puzzle, which is not one of the shipped levels, so they give no answer away.
  var COVER_SEED = 'margin-line-cover';
  var TIPS = {
    1: 'Drag from a door square to draw. Join the two doors with one line.',
    2: 'The margin numbers count the squares of the line in each row and column.',
    3: 'Tap a square to mark it empty. Drag over a piece again to erase it.',
    4: 'A dot: the line turns there. A ring: it goes straight through.'
  };

  function $(id) { return document.getElementById(id); }
  var app = $('app'), stage = $('stage'), canvas = $('board'), ctx = canvas.getContext('2d');

  // ---------- clock (virtual in capture mode, so frames are exact) ----------
  var manualTime = 0;
  function now() { return CAPTURE ? manualTime : performance.now(); }

  function fmtTime(ms) {
    var s = Math.max(0, Math.round(ms / 1000));
    var m = Math.floor(s / 60);
    s = s % 60;
    return m + ':' + (s < 10 ? '0' : '') + s;
  }

  function prevDate(d) {
    var p = d.split('-');
    var t = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]) - 86400000);
    return t.getUTCFullYear() + '-' + ('0' + (t.getUTCMonth() + 1)).slice(-2) + '-' + ('0' + t.getUTCDate()).slice(-2);
  }

  function today() { return params.get('date') || Q.localDate(new Date()); }

  // ---------- save ----------
  var save = null;
  function defaults() {
    return { v: 1, cur: 1, solved: {}, daily: {}, streak: { last: '', n: 0 }, board: null, settings: { sound: true, music: true } };
  }
  var saveTimer = 0;
  function persist(now_) {
    clearTimeout(saveTimer);
    if (now_) { writeSave(); return; }
    saveTimer = setTimeout(writeSave, 250);
  }
  function writeSave() {
    var keys = Object.keys(save.daily).sort();
    while (keys.length > 60) delete save.daily[keys.shift()];
    window.QStore.save(save);
  }
  function solvedIn(ci) {
    var ch = CHAPTERS[ci], k = 0;
    for (var id = ch.first; id < ch.first + ch.count; id++) if (save.solved[id]) k++;
    return k;
  }
  function chapterOpen(ci) { return ci === 0 || solvedIn(ci - 1) >= 8; }
  // First unsolved level in an open chapter, searching from `from` and wrapping; 0 if there is none.
  function nextCur(from) {
    for (var k = 0; k < LEVELS.length; k++) {
      var id = ((from - 1 + k) % LEVELS.length) + 1;
      if (!save.solved[id] && chapterOpen(LEVELS[id - 1].chapter)) return id;
    }
    return 0;
  }
  function streakNow() {
    var t = today();
    return save.streak.last === t || save.streak.last === prevDate(t) ? save.streak.n : 0;
  }

  // ---------- game state ----------
  var G = {
    mode: 'level', // 'level' | 'daily'
    id: 1,
    date: '',
    p: null,
    segs: {}, // key -> [a, b]
    notes: {}, // cell -> true
    undo: [],
    hints: 0,
    lastHint: -Infinity,
    elapsed: 0,
    solved: false,
    flash: null,
    cursor: -1,
    drawMode: false,
    keyboard: false
  };
  var view = { n: 4, cell: 40, x0: CW, y0: CH, w: 0, h: 0, dpr: 1 };
  var screen = 'game';
  var stack = [];
  var adActive = false, adShown = false;
  var playingNow = false;

  function segList() {
    return Object.keys(G.segs).map(function (k) { return G.segs[k]; });
  }
  function deg(cell) {
    var d = 0;
    for (var k in G.segs) if (G.segs[k][0] === cell || G.segs[k][1] === cell) d++;
    if (G.p && (cell === Q.doorCell(G.p, 0) || cell === Q.doorCell(G.p, 1))) d++;
    return d;
  }
  function snapshot() {
    return { s: Object.keys(G.segs), x: Object.keys(G.notes) };
  }
  function restore(snap) {
    G.segs = {};
    snap.s.forEach(function (k) { var ab = k.split('-'); G.segs[k] = [+ab[0], +ab[1]]; });
    G.notes = {};
    snap.x.forEach(function (c) { G.notes[c] = true; });
  }
  function pushUndo(snap) {
    G.undo.push(snap);
    if (G.undo.length > 500) G.undo.shift();
  }
  function boardKey() { return G.mode === 'daily' ? 'D' + G.date : 'L' + G.id; }
  function storeBoard() {
    // hd: wall-clock time when the hint wait ends, so a reload does not reset the cooldown.
    var w = G.p ? hintWait() : 0;
    save.board = { k: boardKey(), s: segList(), x: Object.keys(G.notes).map(Number), t: Math.round(G.elapsed), h: G.hints, hd: w > 0 ? Date.now() + w : 0 };
    persist();
  }

  function startPuzzle(mode, idOrDate) {
    G.mode = mode;
    if (mode === 'level') {
      G.id = idOrDate;
      G.p = LEVELS[idOrDate - 1];
      save.cur = idOrDate;
    } else {
      G.date = idOrDate;
      G.p = dailyPuzzle(idOrDate);
    }
    G.segs = {};
    G.notes = {};
    G.undo = [];
    G.hints = 0;
    G.lastHint = -Infinity;
    G.elapsed = 0;
    G.solved = false;
    G.flash = null;
    G.cursor = -1;
    G.drawMode = false;
    G.cardAt = 0;
    $('card').hidden = true;
    var b = save.board;
    if (b && b.k === boardKey()) {
      (b.s || []).forEach(function (s) { G.segs[Q.segKey(s[0], s[1])] = [s[0], s[1]]; });
      (b.x || []).forEach(function (c) { G.notes[c] = true; });
      G.elapsed = b.t || 0;
      G.hints = b.h || 0;
      if (G.hints) {
        var left = Math.min(HINT_COOLDOWN, Math.max(0, (b.hd || 0) - Date.now()));
        G.lastHint = now() - (HINT_COOLDOWN - left);
      }
    }
    storeBoard();
    $('lv-title').textContent = mode === 'level' ? 'Level ' + G.id : 'Daily puzzle';
    var ch = mode === 'level' ? CHAPTERS[G.p.chapter].name + ' · ' : '';
    $('lv-sub').textContent = ch + G.p.size + ' x ' + G.p.size;
    setTip();
    layout();
    G.solved = Q.check(G.p, segList()).solved;
    draw();
    updateHintButton();
  }

  // Daily puzzles: the build writes js/dailies.js with Q.daily(date) for a year ahead, so the
  // puzzle opens at once. A date outside that table is made on the device (up to a second or two
  // on a slow phone), behind a short message; see withDaily().
  var dailyCache = {};
  function dayNumber(d) {
    var p = d.split('-');
    return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 86400000);
  }
  function tableDaily(date) {
    var T = window.QPP_DAILIES;
    if (!T || !T.start || !T.days) return null;
    var e = T.days[dayNumber(date) - dayNumber(T.start)];
    if (!e) return null;
    var p = { id: 'daily-' + date, size: e[0], doors: e[1], rows: null, cols: null, marks: e[2], solution: e[3] };
    var lc = Q.lineCounts(p, p.solution);
    p.rows = lc.rows;
    p.cols = lc.cols;
    return Q.check(p, Q.pathSegments(p.solution)).solved ? p : null;
  }
  function dailyPuzzle(date) {
    if (!dailyCache[date]) dailyCache[date] = tableDaily(date) || Q.daily(date);
    return dailyCache[date];
  }
  function withDaily(date, fn) {
    if (dailyCache[date] || tableDaily(date)) { fn(); return; }
    $('blocker-text').textContent = "Making today's puzzle.";
    $('blocker').hidden = false;
    setTimeout(function () {
      dailyPuzzle(date);
      $('blocker').hidden = true;
      fn();
    }, 50);
  }

  function setTip(text) {
    var t = text;
    if (t === undefined) {
      if (G.solved) t = 'Solved.';
      else if (G.mode === 'daily') t = 'A new daily puzzle every day, made from the date.';
      else t = TIPS[G.id] || '';
    }
    $('tip').textContent = t;
  }

  // ---------- layout ----------
  // Margin digits in play: 16 to 24 px.
  function clueFs(cell) { return Math.max(16, Math.min(24, Math.round(cell * 0.42))); }
  // The clue strips grow with the digits so a circled clue stays inside the canvas. clue() draws
  // the circle up to 0.52 fs sideways and 0.58 fs up from the digit, plus 1.2 px of stroke and
  // jitter; the row digit sits halfway between the edge and the red rule (26 px fits 18 px digits).
  function strips(fs) {
    return { w: Math.max(CW, Math.ceil(fs * 1.04 + 7)), h: Math.max(CH, Math.ceil(fs * 1.16)) };
  }
  // The board for n x n cells in roomW x roomH (strips and frame included), cells lo to hi px.
  // Wider strips only shrink the cell, and a smaller cell never needs wider strips: two passes do.
  function fitView(n, roomW, roomH, lo, hi) {
    var fit = function (s) {
      return Math.max(lo, Math.min(hi, Math.floor(Math.min((roomW - s.w) / n, (roomH - s.h - PAD) / n))));
    };
    var s = strips(clueFs(fit({ w: CW, h: CH }))), cell = fit(s);
    return { n: n, cell: cell, x0: s.w, y0: s.h, w: s.w + n * cell + PAD, h: s.h + n * cell + PAD,
      fs: clueFs(cell), dpr: Math.min(window.devicePixelRatio || 1, 2) };
  }

  function layout() {
    var W = window.innerWidth, H = window.innerHeight, land = W > H;
    app.classList.toggle('land', land);
    var n = G.p ? G.p.size : 5;
    canvas.style.width = '1px';
    canvas.style.height = '1px';
    // In landscape the stage shrinks to the board, so the board and the side column sit together
    // as one centred group (style.css); the room for the board is what the column and gap leave.
    var sw = land ? W - $('side').offsetWidth - LAND_GAP : stage.clientWidth, sh = stage.clientHeight;
    var v = fitView(n, sw - 24, sh - 8, 20, Math.min(140, Math.floor(760 / n)));
    for (var k in v) view[k] = v[k];
    canvas.style.width = view.w + 'px';
    canvas.style.height = view.h + 'px';
    canvas.width = Math.round(view.w * view.dpr);
    canvas.height = Math.round(view.h * view.dpr);
  }

  // ---------- paper grain (made at runtime, no image files) ----------
  var grain = null;
  function makeGrain() {
    var c = document.createElement('canvas');
    c.width = c.height = 160;
    var g = c.getContext('2d');
    var r = new Q.Rng('paper-grain');
    for (var i = 0; i < 2600; i++) {
      var a = 0.025 + r.next() * 0.05;
      g.fillStyle = r.next() < 0.5 ? 'rgba(90,70,40,' + a + ')' : 'rgba(255,255,255,' + a * 1.4 + ')';
      g.fillRect(r.next() * 160, r.next() * 160, 1 + r.next() * 1.5, 1);
    }
    grain = c;
    try {
      document.body.style.backgroundImage = 'url(' + c.toDataURL('image/png') + ')';
      document.querySelectorAll('.screen, .card').forEach(function (el) {
        el.style.backgroundImage = document.body.style.backgroundImage;
      });
    } catch (e) { /* plain paper colour is fine */ }
  }

  // ---------- drawing ----------
  function pencil(c, x1, y1, x2, y2, seed, width, alpha, color) {
    var r = new Q.Rng(seed);
    c.strokeStyle = color;
    c.lineCap = 'round';
    for (var k = 0; k < 2; k++) {
      var j = width * 0.32;
      var ax = x1 + (r.next() - 0.5) * j, ay = y1 + (r.next() - 0.5) * j;
      var bx = x2 + (r.next() - 0.5) * j, by = y2 + (r.next() - 0.5) * j;
      var mx = (ax + bx) / 2 + (r.next() - 0.5) * j, my = (ay + by) / 2 + (r.next() - 0.5) * j;
      c.globalAlpha = alpha * (0.8 + 0.2 * r.next());
      c.lineWidth = width * (0.75 + 0.3 * r.next());
      c.beginPath();
      c.moveTo(ax, ay);
      c.quadraticCurveTo(mx, my, bx, by);
      c.stroke();
    }
    c.globalAlpha = 1;
  }

  function center(v, cell) {
    return { x: v.x0 + (cell % v.n + 0.5) * v.cell, y: v.y0 + (((cell / v.n) | 0) + 0.5) * v.cell };
  }

  function edgePoint(v, cell, side) {
    var c = center(v, cell), h = v.cell / 2;
    return { x: c.x + Q.DC[side] * h, y: c.y + Q.DR[side] * h };
  }

  // opts: segs (array), notes (map), clues (bool), marks (bool), solved, flash, cursor, drawMode, ghost
  function drawBoard(c, v, p, opts) {
    var n = p.size, cell = v.cell, x0 = v.x0, y0 = v.y0, size = n * cell, i;
    var segs = opts.segs || [];
    var res = Q.check(p, segs);
    c.save();
    // Red margin rule.
    c.strokeStyle = COLORS.rule;
    c.lineWidth = 1.5;
    c.beginPath();
    c.moveTo(x0 - 4.5, 0);
    c.lineTo(x0 - 4.5, y0 + size + PAD);
    c.stroke();
    // Faint blue grid.
    c.strokeStyle = COLORS.grid;
    c.lineWidth = 1;
    c.beginPath();
    for (i = 1; i < n; i++) {
      c.moveTo(x0 + i * cell + 0.5, y0);
      c.lineTo(x0 + i * cell + 0.5, y0 + size);
      c.moveTo(x0, y0 + i * cell + 0.5);
      c.lineTo(x0 + size, y0 + i * cell + 0.5);
    }
    c.stroke();
    // Notes (X).
    var notes = opts.notes || {};
    Object.keys(notes).forEach(function (k) {
      var pt = center(v, +k), s = cell * 0.13;
      pencil(c, pt.x - s, pt.y - s, pt.x + s, pt.y + s, 'x1' + k, Math.max(2, cell * 0.05), 0.55, COLORS.ink2);
      pencil(c, pt.x + s, pt.y - s, pt.x - s, pt.y + s, 'x2' + k, Math.max(2, cell * 0.05), 0.55, COLORS.ink2);
    });
    // Door stubs and the line.
    var lw = Math.max(3, cell * 0.1);
    var lineAlpha = opts.solved ? 0.9 : 0.62;
    [0, 1].forEach(function (k) {
      var dc = Q.doorCell(p, k), a = center(v, dc), b = edgePoint(v, dc, p.doors[k][2]);
      pencil(c, b.x, b.y, a.x, a.y, 'door' + k + p.id, lw, 0.85, COLORS.ink);
    });
    segs.forEach(function (s) {
      var a = center(v, s[0]), b = center(v, s[1]);
      var fl = opts.flash && Q.segKey(opts.flash.seg[0], opts.flash.seg[1]) === Q.segKey(s[0], s[1]);
      pencil(c, a.x, a.y, b.x, b.y, 's' + Q.segKey(s[0], s[1]), lw, lineAlpha, fl && opts.flash.kind === 'bad' ? COLORS.bad : COLORS.ink);
    });
    if (opts.flash && opts.flash.kind === 'bad' && !segs.some(function (s) { return Q.segKey(s[0], s[1]) === Q.segKey(opts.flash.seg[0], opts.flash.seg[1]); })) {
      var fa = center(v, opts.flash.seg[0]), fb = center(v, opts.flash.seg[1]);
      pencil(c, fa.x, fa.y, fb.x, fb.y, 'flash', lw, 0.7, COLORS.bad);
    }
    // Marks, drawn over the line so the line never hides them. Neither glyph has a direction:
    // a filled dot = the line turns here, a ring = the line goes straight through.
    if (opts.marks !== false) {
      res.marks.forEach(function (m) {
        var pt = center(v, m.r * n + m.c);
        var col = m.state === 'bad' ? COLORS.bad : COLORS.ink;
        c.globalAlpha = m.state === 'ok' && !opts.marksStrong ? 0.3 : m.state === 'bad' ? 0.95 : 0.85;
        c.beginPath();
        if (m.k === 't') {
          c.fillStyle = col;
          c.arc(pt.x, pt.y, Math.max(3.5, cell * 0.13), 0, Math.PI * 2);
          c.fill();
        } else {
          c.strokeStyle = col;
          c.lineWidth = Math.max(2, cell * 0.05);
          c.arc(pt.x, pt.y, Math.max(5, cell * 0.19), 0, Math.PI * 2);
          c.stroke();
        }
        c.globalAlpha = 1;
      });
    }
    if (opts.flash && opts.flash.kind === 'add') {
      var ha = center(v, opts.flash.seg[0]), hb = center(v, opts.flash.seg[1]);
      c.strokeStyle = COLORS.rule;
      c.globalAlpha = 0.9;
      c.lineWidth = 2;
      c.beginPath();
      c.ellipse((ha.x + hb.x) / 2, (ha.y + hb.y) / 2, cell * 0.8, cell * 0.38, ha.y === hb.y ? 0 : Math.PI / 2, 0, Math.PI * 2);
      c.stroke();
      c.globalAlpha = 1;
    }
    if (opts.ghost) {
      var g0 = center(v, opts.ghost.from), g1 = center(v, opts.ghost.to), t = opts.ghost.t;
      var gx = g0.x + (g1.x - g0.x) * t, gy = g0.y + (g1.y - g0.y) * t;
      pencil(c, g0.x, g0.y, gx, gy, 'ghost', lw, 0.25, COLORS.ink);
      c.fillStyle = COLORS.ink;
      c.globalAlpha = 0.18;
      c.beginPath();
      c.arc(gx, gy, cell * 0.22, 0, Math.PI * 2);
      c.fill();
      c.globalAlpha = 1;
    }
    // Frame with door gaps and small jambs.
    c.strokeStyle = COLORS.ink;
    c.lineWidth = 2.5;
    c.lineCap = 'square';
    var gaps = {};
    p.doors.forEach(function (d) { gaps[d[2] + ':' + (d[2] % 2 === 0 ? d[1] : d[0])] = true; });
    c.beginPath();
    for (i = 0; i < n; i++) {
      var X = x0 + i * cell, Y = y0 + i * cell;
      if (!gaps['0:' + i]) { c.moveTo(X, y0); c.lineTo(X + cell, y0); }
      if (!gaps['2:' + i]) { c.moveTo(X, y0 + size); c.lineTo(X + cell, y0 + size); }
      if (!gaps['3:' + i]) { c.moveTo(x0, Y); c.lineTo(x0, Y + cell); }
      if (!gaps['1:' + i]) { c.moveTo(x0 + size, Y); c.lineTo(x0 + size, Y + cell); }
    }
    c.stroke();
    c.lineWidth = 2;
    c.beginPath();
    p.doors.forEach(function (d) {
      var dc = d[0] * n + d[1], e = edgePoint(v, dc, d[2]), jam = Math.min(5, PAD + 1);
      var px = Q.DR[d[2]] !== 0 ? 1 : 0, py = 1 - px; // along the frame
      [-1, 1].forEach(function (sgn) {
        var jx = e.x + sgn * px * cell / 2, jy = e.y + sgn * py * cell / 2;
        c.moveTo(jx, jy);
        c.lineTo(jx + Q.DC[d[2]] * jam, jy + Q.DR[d[2]] * jam);
      });
    });
    c.stroke();
    // Margin numbers.
    if (opts.clues !== false) {
      // In play the digits never go below 16 px; store covers pass their own size (opts.clueFs).
      var fs = opts.clueFs || clueFs(cell);
      c.font = '600 ' + fs + 'px Inter, "Segoe UI", Roboto, Arial, sans-serif';
      c.textAlign = 'center';
      c.textBaseline = 'middle';
      for (i = 0; i < n; i++) {
        clue(c, (x0 - 4.5) / 2 + 0.5, y0 + (i + 0.5) * cell, p.rows[i], res.rows[i], fs, 'r' + i);
        clue(c, x0 + (i + 0.5) * cell, y0 / 2 + 1, p.cols[i], res.cols[i], fs, 'c' + i);
      }
    }
    // Keyboard cursor.
    if (opts.cursor >= 0) {
      var cc = center(v, opts.cursor), h = cell / 2 - 4;
      c.strokeStyle = COLORS.ink2;
      c.lineWidth = 2;
      c.setLineDash(opts.drawMode ? [] : [5, 4]);
      c.strokeRect(cc.x - h, cc.y - h, h * 2, h * 2);
      c.setLineDash([]);
    }
    c.restore();
    return res;
  }

  function clue(c, x, y, want, have, fs, seed) {
    var over = have > want, met = have === want;
    c.fillStyle = over ? COLORS.bad : COLORS.ink;
    c.fillText(String(want), x, y + 1);
    if (met) {
      var r = new Q.Rng('circle' + seed);
      c.strokeStyle = COLORS.ink2;
      c.globalAlpha = 0.6;
      c.lineWidth = 1.4;
      c.beginPath();
      c.ellipse(x + (r.next() - 0.5), y + 1, fs * 0.5, fs * 0.58, r.next() * 0.5, 0.2, Math.PI * 2 + 0.35);
      c.stroke();
      c.globalAlpha = 1;
    } else if (over) {
      c.strokeStyle = COLORS.bad;
      c.lineWidth = 1.6;
      c.beginPath();
      var w = fs * 0.5, yy = y + fs * 0.62;
      for (var k = 0; k <= 8; k++) {
        var xx = x - w + (2 * w * k) / 8, dy = k % 2 ? 2 : -1;
        if (k === 0) c.moveTo(xx, yy + dy); else c.lineTo(xx, yy + dy);
      }
      c.stroke();
    }
  }

  var ghostStart = 0;
  function draw() {
    if (!G.p) return;
    ctx.setTransform(view.dpr, 0, 0, view.dpr, 0, 0);
    ctx.clearRect(0, 0, view.w, view.h);
    var ghost = null;
    if (G.mode === 'level' && G.id === 1 && !REDUCED && !Object.keys(G.segs).length && !G.solved && screen === 'game') {
      var t = ((now() - ghostStart) % 2200) / 1400;
      ghost = { from: G.p.solution[0], to: G.p.solution[1], t: Math.min(1, t) };
    }
    if (G.flash && now() > G.flash.until) G.flash = null;
    drawBoard(ctx, view, G.p, {
      segs: segList(),
      notes: G.notes,
      solved: G.solved,
      flash: G.flash,
      cursor: G.keyboard ? G.cursor : -1,
      drawMode: G.drawMode,
      ghost: ghost
    });
  }

  // ---------- animation and timer loop ----------
  var lastFrame = 0;
  function frame() {
    var t = now();
    var dt = lastFrame ? t - lastFrame : 0;
    lastFrame = t;
    if (screen === 'game' && !G.solved && !adActive && $('dlg').hidden && !document.hidden && G.p) {
      G.elapsed += CAPTURE ? dt : Math.min(dt, 1000);
    }
    if (screen === 'game' && (G.flash || (G.mode === 'level' && G.id === 1 && !Object.keys(G.segs).length && !REDUCED))) draw();
    if (screen === 'howto') howtoFrame();
    if (G.cardAt && t >= G.cardAt) {
      G.cardAt = 0;
      if (screen === 'game' && G.solved) showCard(G.cardTime);
    }
    updateHintButton();
    if (!CAPTURE) requestAnimationFrame(frame);
  }

  // ---------- editing ----------
  function inGameInput() {
    return screen === 'game' && !adActive && $('dlg').hidden && $('card').hidden && !G.solved;
  }

  function addSeg(a, b) {
    var k = Q.segKey(a, b);
    if (G.segs[k] || deg(a) >= 2 || deg(b) >= 2) return false;
    G.segs[k] = [a, b];
    delete G.notes[a];
    delete G.notes[b];
    window.QAudio.scratch();
    return true;
  }
  function removeSeg(a, b) {
    var k = Q.segKey(a, b);
    if (!G.segs[k]) return false;
    delete G.segs[k];
    window.QAudio.erase();
    return true;
  }

  var gesture = null;
  function cellAt(clientX, clientY) {
    var r = canvas.getBoundingClientRect();
    var x = clientX - r.left - view.x0, y = clientY - r.top - view.y0;
    if (x < 0 || y < 0) return -1;
    var col = Math.floor(x / view.cell), row = Math.floor(y / view.cell);
    if (col >= view.n || row >= view.n) return -1;
    return row * view.n + col;
  }

  function step(a, b) {
    if (!gesture.mode) gesture.mode = G.segs[Q.segKey(a, b)] ? 'erase' : 'draw';
    var changed = false;
    if (gesture.mode === 'draw') {
      var tr = gesture.trail;
      if (tr.length >= 2 && tr[tr.length - 2] === b && gesture.added[Q.segKey(a, b)]) {
        changed = removeSeg(a, b);
        delete gesture.added[Q.segKey(a, b)];
        tr.pop();
      } else {
        if (addSeg(a, b)) { gesture.added[Q.segKey(a, b)] = true; changed = true; }
        tr.push(b);
      }
    } else {
      changed = removeSeg(a, b);
    }
    gesture.changed = gesture.changed || changed;
  }

  function moveTo(cell) {
    var n = view.n;
    while (gesture.last !== cell) {
      var lr = (gesture.last / n) | 0, lc = gesture.last % n, tr = (cell / n) | 0, tc = cell % n;
      var nxt;
      if (Math.abs(tr - lr) >= Math.abs(tc - lc)) nxt = (lr + Math.sign(tr - lr)) * n + lc;
      else nxt = lr * n + lc + Math.sign(tc - lc);
      step(gesture.last, nxt);
      gesture.last = nxt;
      gesture.moved = true;
    }
  }

  canvas.addEventListener('pointerdown', function (e) {
    window.QAudio.unlock();
    if (!inGameInput()) return;
    var cell = cellAt(e.clientX, e.clientY);
    if (cell < 0) return;
    e.preventDefault();
    G.keyboard = false;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* old browsers */ }
    gesture = { id: e.pointerId, start: cell, last: cell, mode: null, moved: false, changed: false, trail: [cell], added: {}, before: snapshot() };
  });
  canvas.addEventListener('pointermove', function (e) {
    if (!gesture || e.pointerId !== gesture.id) return;
    var cell = cellAt(e.clientX, e.clientY);
    if (cell < 0 || cell === gesture.last) return;
    moveTo(cell);
    draw();
  });
  function endGesture(e, cancelled) {
    // A touch pointerdown is not a user activation (pointerup is), so iPhone Safari keeps the
    // AudioContext suspended until it is resumed here.
    window.QAudio.unlock();
    if (!gesture || e.pointerId !== gesture.id) return;
    var g = gesture;
    gesture = null;
    if (!g.moved && !cancelled) {
      var cell = cellAt(e.clientX, e.clientY);
      if (cell === g.start && deg(cell) === 0) {
        if (G.notes[cell]) delete G.notes[cell]; else G.notes[cell] = true;
        g.changed = true;
        window.QAudio.click();
      }
    }
    if (g.changed) {
      pushUndo(g.before);
      afterEdit();
    }
    draw();
  }
  canvas.addEventListener('pointerup', function (e) { endGesture(e, false); });
  canvas.addEventListener('pointercancel', function (e) { endGesture(e, true); });
  canvas.addEventListener('contextmenu', function (e) { e.preventDefault(); });

  function afterEdit() {
    storeBoard();
    var res = Q.check(G.p, segList());
    if (res.solved && !G.solved) onSolved();
  }

  function undo() {
    if (!inGameInput() || !G.undo.length) return;
    restore(G.undo.pop());
    window.QAudio.erase();
    storeBoard();
    draw();
  }

  function restart() {
    if (!inGameInput()) return;
    dialog('Clear the board?', 'Your lines and marks on this level will be erased.', [
      { label: 'Clear', primary: true, fn: function () {
        pushUndo(snapshot());
        G.segs = {};
        G.notes = {};
        storeBoard();
        draw();
      } },
      { label: 'Keep', fn: function () {} }
    ]);
  }

  // ---------- hints ----------
  function hintWait() {
    if (G.hints === 0) return 0;
    return Math.max(0, HINT_COOLDOWN - (now() - G.lastHint));
  }
  function giveHint() {
    var h = Q.nextHint(G.p, segList());
    if (!h) return;
    pushUndo(snapshot());
    if (h.type === 'remove') {
      delete G.segs[Q.segKey(h.seg[0], h.seg[1])];
      setTip('This piece is not part of the line.');
      window.QAudio.erase();
    } else {
      // Make room: a square can hold only two pieces.
      [h.seg[0], h.seg[1]].forEach(function (cell) {
        while (deg(cell) >= 2) {
          var k = Object.keys(G.segs).filter(function (x) { return G.segs[x][0] === cell || G.segs[x][1] === cell; })[0];
          if (!k) break;
          delete G.segs[k];
        }
      });
      G.segs[Q.segKey(h.seg[0], h.seg[1])] = [h.seg[0], h.seg[1]];
      delete G.notes[h.seg[0]];
      delete G.notes[h.seg[1]];
      setTip('');
      window.QAudio.scratch();
    }
    G.flash = { seg: h.seg, kind: h.type === 'remove' ? 'bad' : 'add', until: now() + 900 };
    G.hints++;
    G.lastHint = now();
    afterEdit();
    draw();
  }
  function onHint(e) {
    if (!inGameInput()) return;
    var wait = hintWait();
    if (wait <= 0) { giveHint(); return; }
    if (portal.ready) { openHintPanel(); return; }
    setTip('Next hint in ' + Math.ceil(wait / 1000) + ' s.');
  }
  function updateHintButton() {
    var b = $('b-hint'), wait = G.p && !G.solved ? hintWait() : 0;
    var label = wait > 0 ? 'Hint ' + fmtTime(wait) : 'Hint';
    if (b.textContent !== label) b.textContent = label;
    b.classList.toggle('wait', wait > 0);
    if (!$('dlg').hidden && dlgKind === 'hint') {
      var t = $('g-text');
      var txt = wait > 0 ? 'Next free hint in ' + fmtTime(wait) + '.' : 'A free hint is ready.';
      if (t.textContent !== txt) t.textContent = txt;
    }
  }

  var VIDEO_ICON = '<svg class="vid" viewBox="0 0 26 18" aria-hidden="true"><rect x="1.5" y="2.5" width="16" height="13" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M18 9l6.5-4.5v9z" fill="currentColor"/></svg>';

  function openHintPanel() {
    portal.gameplayStop();
    var buttons = [];
    if (portal.rewardedAvailable()) {
      buttons.push({ label: VIDEO_ICON + 'Watch a short ad to get a hint now', html: true, primary: true, up: true, fn: function () {
        adShown = false;
        portal.rewarded(adHooks, function (ok) {
          afterAd(function () {
            if (ok) giveHint();
            else setTip('No ad is available right now. The next free hint comes after the countdown.');
            resumePlay();
          });
        });
      } });
    }
    buttons.push({ label: 'Wait', primary: !buttons.length, fn: function () { resumePlay(); } });
    dialog('Hint', '', buttons, 'hint');
    updateHintButton();
  }

  // ---------- solved ----------
  function onSolved() {
    G.solved = true;
    var t = Math.round(G.elapsed / 1000);
    var firstChapterDone = false;
    if (G.mode === 'level') {
      var prev = save.solved[G.id];
      var ch = G.p.chapter, before = solvedIn(ch);
      save.solved[G.id] = prev ? { t: Math.min(prev.t, t), h: Math.min(prev.h, G.hints) } : { t: t, h: G.hints };
      if (before < CHAPTERS[ch].count && solvedIn(ch) === CHAPTERS[ch].count) firstChapterDone = true;
      // Continue goes to the next unsolved level the player can open (never a locked chapter).
      var nc = nextCur(G.id < LEVELS.length ? G.id + 1 : 1);
      if (nc) save.cur = nc;
    } else {
      if (!save.daily[G.date]) {
        save.daily[G.date] = { t: t, h: G.hints };
        if (save.streak.last !== G.date) {
          save.streak.n = save.streak.last === prevDate(G.date) ? save.streak.n + 1 : 1;
          save.streak.last = G.date;
        }
      }
    }
    save.board = null;
    persist(true);
    portal.gameplayStop();
    playingNow = false;
    window.QAudio.chime();
    if (firstChapterDone) portal.happytime();
    setTip();
    draw();
    G.cardAt = now() + 650;
    G.cardTime = t;
  }

  function showCard(t) {
    var lines = 'Time ' + fmtTime(t * 1000) + '<br>' + (G.hints ? 'Hints used: ' + G.hints : 'No hints');
    var next = $('b-next');
    if (G.mode === 'level') {
      $('c-title').textContent = 'Level ' + G.id + ' solved';
      next.textContent = G.id < LEVELS.length ? 'Next level' : 'Levels';
      $('b-card-levels').textContent = 'Levels';
    } else {
      $('c-title').textContent = 'Daily puzzle solved';
      lines += '<br>Solved ' + streakNow() + (streakNow() === 1 ? ' day' : ' days') + ' in a row';
      next.textContent = 'Menu';
      $('b-card-levels').textContent = 'Levels';
    }
    $('c-lines').innerHTML = lines;
    var tick = $('c-tick');
    tick.hidden = G.hints > 0;
    if (!tick.hidden) drawTick(tick);
    $('card').hidden = false;
  }

  function drawTick(cv) {
    var c = cv.getContext('2d');
    c.clearRect(0, 0, 64, 64);
    pencil(c, 14, 34, 27, 47, 'tick1', 5, 0.85, COLORS.ink);
    pencil(c, 27, 47, 51, 17, 'tick2', 5, 0.85, COLORS.ink);
  }

  function onNext(viaPointer) {
    $('card').hidden = true;
    if (G.mode === 'daily') { show('menu', true); return; }
    var nextId = G.id + 1;
    if (nextId > LEVELS.length) { show('levels', true); return; }
    var go = function () {
      var ci = LEVELS[nextId - 1].chapter;
      if (!chapterOpen(ci)) {
        levelsTab = ci;
        show('levels', true);
        return;
      }
      show('game', true);
      startPuzzle('level', nextId);
      resumePlay();
    };
    if (viaPointer && portal.ready) {
      adShown = false;
      portal.midgame(adHooks, function () { afterAd(go); });
    } else {
      go();
    }
  }

  // ---------- ads glue ----------
  var adHooks = {
    start: function () {
      adShown = true;
      if (adActive) return;
      adActive = true;
      portal.gameplayStop();
      window.QAudio.setAdMute(true);
      $('blocker-text').textContent = '';
      $('blocker').hidden = false;
    },
    end: function () {
      if (!adActive) return;
      adActive = false;
      window.QAudio.setAdMute(false);
      $('blocker').hidden = true;
    }
  };
  // An adapter whose SDK can start an ad on its own pauses and mutes the game with these.
  portal.defaultHooks = adHooks;
  function afterAd(cb) {
    if (!(portal.afterAdTap && adShown)) { cb(); return; }
    var b = $('blocker');
    $('blocker-text').textContent = 'Tap to continue';
    b.hidden = false;
    var go = function (e) {
      if (e) e.preventDefault();
      b.removeEventListener('pointerup', go);
      b.hidden = true;
      window.QAudio.unlock();
      cb();
    };
    b.addEventListener('pointerup', go);
  }
  function resumePlay() {
    if (screen === 'game' && !G.solved && $('dlg').hidden && $('card').hidden && !adActive) {
      portal.gameplayStart();
      playingNow = true;
    }
  }

  // ---------- dialogs ----------
  var dlgKind = '';
  function dialog(title, text, buttons, kind) {
    dlgKind = kind || '';
    $('g-title').textContent = title;
    $('g-text').textContent = text;
    var box = $('g-buttons');
    box.innerHTML = '';
    buttons.forEach(function (b) {
      var el = document.createElement('button');
      el.type = 'button';
      el.className = 'btn' + (b.primary ? ' primary' : '');
      if (b.html) el.innerHTML = b.label; else el.textContent = b.label;
      var act = function () {
        $('dlg').hidden = true;
        dlgKind = '';
        window.QAudio.click();
        b.fn();
      };
      if (b.up) {
        el.addEventListener('pointerup', act);
        el.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('dlg').hidden = true; dlgKind = ''; resumePlay(); }
        });
      } else {
        el.addEventListener('click', act);
      }
      box.appendChild(el);
    });
    $('dlg').hidden = false;
  }

  // ---------- screens ----------
  var levelsTab = 0;
  function show(name, replace) {
    if (!replace && screen !== name) stack.push(screen);
    screen = name;
    ['title', 'menu', 'levels', 'daily', 'howto', 'about'].forEach(function (s) {
      $('s-' + s).hidden = s !== name;
    });
    if (name === 'game') {
      app.classList.remove('hide-until-ready');
      ghostStart = now();
      layout();
      draw();
      resumePlay();
    } else {
      portal.gameplayStop();
      playingNow = false;
    }
    if (name === 'menu') renderMenu();
    if (name === 'levels') renderLevels();
    if (name === 'daily') renderDaily();
    if (name === 'howto') { howStep = 0; renderHowto(); }
    if (name === 'about') $('a-version').textContent = CFG.version;
  }
  function back() {
    var to = stack.pop() || 'game';
    if (to === 'game' && !G.p) to = 'menu';
    show(to, true);
  }

  function renderMenu() {
    $('b-sound').textContent = 'Sound: ' + (save.settings.sound ? 'on' : 'off');
    $('b-music').textContent = 'Music: ' + (save.settings.music ? 'on' : 'off');
  }

  function renderLevels() {
    var tabs = $('tabs'), grid = $('grid');
    tabs.innerHTML = '';
    CHAPTERS.forEach(function (ch, ci) {
      var t = document.createElement('button');
      t.type = 'button';
      t.className = 'tab' + (chapterOpen(ci) ? '' : ' locked');
      t.setAttribute('role', 'tab');
      t.setAttribute('aria-selected', ci === levelsTab ? 'true' : 'false');
      t.textContent = ch.name;
      t.addEventListener('click', function () { levelsTab = ci; window.QAudio.click(); renderLevels(); });
      tabs.appendChild(t);
    });
    var ch = CHAPTERS[levelsTab], open = chapterOpen(levelsTab);
    var sizes = {};
    for (var id = ch.first; id < ch.first + ch.count; id++) sizes[LEVELS[id - 1].size] = true;
    var sz = Object.keys(sizes).map(function (s) { return s + ' x ' + s; }).join(' and ');
    $('ch-info').textContent = open
      ? 'Pencil ' + ch.name + ', ' + sz + '. Solved ' + solvedIn(levelsTab) + ' of ' + ch.count + '.'
      : 'Solve 8 levels in ' + CHAPTERS[levelsTab - 1].name + ' to open ' + ch.name + ' (' + solvedIn(levelsTab - 1) + ' of 8 so far).';
    grid.innerHTML = '';
    for (id = ch.first; id < ch.first + ch.count; id++) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'lv' + (save.solved[id] ? ' done' : '') + (id === save.cur ? ' current' : '');
      b.textContent = String(id);
      b.disabled = !open;
      b.setAttribute('aria-label', 'Level ' + id + (save.solved[id] ? ', solved' : ''));
      (function (lid) {
        b.addEventListener('click', function () {
          window.QAudio.click();
          stack = [];
          show('game', true);
          startPuzzle('level', lid);
          resumePlay();
        });
      })(id);
      grid.appendChild(b);
    }
  }

  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  var DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  function renderDaily() {
    var d = today(), p = d.split('-');
    $('d-date').textContent = DAYS[Q.weekday(d)] + ' ' + (+p[2]) + ' ' + MONTHS[+p[1] - 1] + ' ' + p[0];
    var n = Q.DAILY_SIZES[Q.weekday(d)];
    $('d-size').textContent = n + ' x ' + n + '. A new puzzle every day, made from the date.';
    var s = streakNow();
    $('d-streak').textContent = 'Solved ' + s + (s === 1 ? ' day' : ' days') + ' in a row.';
    $('b-daily-play').textContent = save.daily[d] ? 'Solved today. Open again' : "Play today's puzzle";
  }

  // ---------- how to play ----------
  var howStep = 0, howStart = 0;
  var HOW = {
    p: { id: 'how', size: 4, doors: [[0, 0, 3], [3, 3, 1]], rows: [2, 2, 1, 2], cols: [1, 2, 3, 1], marks: [], solution: [0, 1, 5, 6, 10, 14, 15] },
    text: [
      'Draw one line from one door to the other. Doors are gaps in the frame. The line moves square to square, up, down, left or right, and never visits a square twice.',
      'The number beside each row and above each column is how many squares of it the line passes through. Drag from square to square to draw; drag over a piece again to erase it.',
      'A dot means the line turns in that square. A ring means it goes straight through (either direction). The puzzle is solved when the drawn segments form exactly that line. Squares off the line stay empty.'
    ]
  };
  function renderHowto() {
    howStart = now();
    $('howto-text').textContent = HOW.text[howStep];
    $('howto-step').textContent = howStep + 1 + ' of 3';
    $('b-how-prev').disabled = howStep === 0;
    $('b-how-next').textContent = howStep === 2 ? 'Done' : 'Next';
    var cv = $('howto-canvas');
    var panel = cv.parentNode;
    var free = window.innerHeight - 24 - (panel.offsetHeight - cv.offsetHeight);
    var v = fitView(4, panel.clientWidth - PAD, free, 24, 56);
    cv.style.width = v.w + 'px';
    cv.style.height = v.h + 'px';
    cv.width = Math.round(v.w * v.dpr);
    cv.height = Math.round(v.h * v.dpr);
    cv._v = v;
    howtoFrame();
  }
  function howtoFrame() {
    var cv = $('howto-canvas'), v = cv._v;
    if (!v) return;
    var c = cv.getContext('2d');
    var p = HOW.p, sol = p.solution;
    var marks = howStep === 2 ? [[1, 1, 't'], [2, 2, 's']] : [];
    var pz = { id: 'how', size: 4, doors: p.doors, rows: p.rows, cols: p.cols, marks: marks, solution: sol };
    var total = sol.length - 1;
    var k = REDUCED ? total : Math.min(total, Math.floor(((now() - howStart) % ((total + 4) * 420)) / 420));
    var segs = [];
    for (var i = 1; i <= k; i++) segs.push([sol[i - 1], sol[i]]);
    c.setTransform(v.dpr, 0, 0, v.dpr, 0, 0);
    c.clearRect(0, 0, v.w, v.h);
    drawBoard(c, v, pz, { segs: segs, clues: howStep >= 1, marks: howStep === 2, marksStrong: true, solved: k === total });
  }

  // ---------- buttons ----------
  function tap(el, fn, dropFocus) {
    el.addEventListener('click', function (e) {
      window.QAudio.unlock();
      window.QAudio.click();
      fn(e);
      // After a mouse or touch click (detail > 0) the board keeps the keyboard: a focused button
      // would swallow Space. A keyboard press (detail 0) keeps its focus for Tab users.
      if (dropFocus && e.detail > 0) el.blur();
    });
  }
  // Buttons that may start an ad run on pointerup (a user gesture the portals accept);
  // the keyboard path never shows an ad.
  function tapUp(el, fn) {
    el.addEventListener('pointerup', function (e) {
      e.preventDefault();
      window.QAudio.unlock();
      window.QAudio.click();
      fn(true);
    });
    el.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        window.QAudio.unlock();
        fn(false);
      }
    });
  }

  tap($('b-menu'), function () { if (!adActive) show('menu'); }, true);
  tap($('b-undo'), undo, true);
  tap($('b-hint'), onHint, true);
  tap($('b-restart'), restart, true);
  document.querySelectorAll('[data-go]').forEach(function (el) {
    tap(el, function () {
      var to = el.getAttribute('data-go');
      if (to === 'back') { back(); return; }
      if (to === 'game') {
        stack = [];
        show('game', true);
        if (!G.p) startPuzzle('level', save.cur);
        return;
      }
      show(to);
    });
  });
  tap($('b-sound'), function () {
    save.settings.sound = !save.settings.sound;
    window.QAudio.setSound(save.settings.sound);
    persist(true);
    renderMenu();
  });
  tap($('b-music'), function () {
    save.settings.music = !save.settings.music;
    window.QAudio.setMusic(save.settings.music);
    persist(true);
    renderMenu();
  });
  tap($('b-daily-play'), function () {
    var d = today();
    withDaily(d, function () {
      stack = [];
      show('game', true);
      startPuzzle('daily', d);
      resumePlay();
    });
  });
  tap($('b-how-prev'), function () { if (howStep > 0) { howStep--; renderHowto(); } });
  tap($('b-how-next'), function () {
    if (howStep < 2) { howStep++; renderHowto(); } else back();
  });
  tap($('b-card-levels'), function () {
    $('card').hidden = true;
    if (G.mode === 'level') levelsTab = G.p.chapter;
    stack = [];
    show('levels', true);
    stack = ['menu'];
  });
  tapUp($('b-next'), onNext);
  tapUp($('b-play'), function (viaPointer) {
    var go = function () {
      stack = [];
      show('game', true);
      startPuzzle('level', save.cur);
      resumePlay();
    };
    if (viaPointer && portal.ready) {
      adShown = false;
      portal.preroll(adHooks, function () { afterAd(go); });
    } else {
      go();
    }
  });

  // ---------- keyboard ----------
  document.addEventListener('keydown', function (e) {
    window.QAudio.unlock();
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (!inGameInput()) return;
    var k = e.key, n = view.n;
    var dirs = { ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3 };
    if (k in dirs) {
      e.preventDefault();
      if (!G.keyboard || G.cursor < 0) {
        G.keyboard = true;
        if (G.cursor < 0) G.cursor = Q.doorCell(G.p, 0);
        draw();
        return;
      }
      var nb = Q.neighbor(n, G.cursor, dirs[k]);
      if (nb < 0) return;
      if (G.drawMode) {
        var before = snapshot();
        gesture = { start: G.cursor, last: G.cursor, mode: null, moved: false, changed: false, trail: [G.cursor], added: {} };
        var key = Q.segKey(G.cursor, nb);
        gesture.mode = G.segs[key] ? 'erase' : 'draw';
        step(G.cursor, nb);
        var changed = gesture.changed;
        gesture = null;
        if (changed) { pushUndo(before); G.cursor = nb; afterEdit(); } else G.cursor = nb;
      } else {
        G.cursor = nb;
      }
      draw();
      return;
    }
    var lower = k.length === 1 ? k.toLowerCase() : k;
    if (lower === ' ') {
      e.preventDefault();
      if (document.activeElement && document.activeElement.tagName === 'BUTTON') return;
      G.keyboard = true;
      if (G.cursor < 0) G.cursor = Q.doorCell(G.p, 0);
      G.drawMode = !G.drawMode;
      draw();
    } else if (lower === 'x') {
      if (G.cursor >= 0 && deg(G.cursor) === 0) {
        pushUndo(snapshot());
        if (G.notes[G.cursor]) delete G.notes[G.cursor]; else G.notes[G.cursor] = true;
        storeBoard();
        draw();
      }
    } else if (lower === 'z') {
      undo();
    } else if (lower === 'h') {
      onHint();
    } else if (lower === 'r') {
      restart();
    }
  });

  // ---------- window events ----------
  var resizeTimer = 0;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      if (screen === 'game') { layout(); draw(); }
      if (screen === 'howto') renderHowto();
    }, 60);
  });
  document.addEventListener('visibilitychange', function () {
    window.QAudio.setHidden(document.hidden);
    if (document.hidden) persist(true);
  });
  window.addEventListener('pagehide', function () { persist(true); });

  // ---------- cover drawing for store art (capture=cover) ----------
  // The largest board that fits in maxW x maxH with its clue strips, frame and door jambs.
  // Clue digits and strips scale with the cell here (in play they keep a 16 px floor).
  function coverView(n, maxW, maxH) {
    for (var cell = Math.floor(Math.min(maxW, maxH) / n); cell > 4; cell--) {
      var fs = Math.max(7, Math.min(30, Math.round(cell * 0.42)));
      var strip = Math.ceil(fs * 1.2 + 7); // room for a circled digit beside and above the grid
      var size = strip + n * cell + 7; // + frame stroke and the 5 px door jambs
      if (size <= maxW && size <= maxH) return { n: n, cell: cell, x0: strip, y0: strip, w: size, h: size, fs: fs };
    }
    return null;
  }

  function drawCover(w, h) {
    var cv = document.createElement('canvas');
    document.body.innerHTML = '';
    document.body.appendChild(cv);
    cv.style.display = 'block';
    cv.width = w;
    cv.height = h;
    var c = cv.getContext('2d');
    c.fillStyle = COLORS.paper;
    c.fillRect(0, 0, w, h);
    if (grain) {
      c.fillStyle = c.createPattern(grain, 'repeat');
      c.fillRect(0, 0, w, h);
    }
    var p = Q.generate({ seed: COVER_SEED, size: 6, maxGrade: 999 });
    var land = w / h > 1.15;
    var v = land ? coverView(p.size, w * 0.56, h * 0.88) : coverView(p.size, w * 0.86, h * 0.52);
    var bx = land ? Math.round(w * 0.96 - v.w) : Math.round((w - v.w) / 2);
    var by = land ? Math.round((h - v.h) / 2) : Math.round(h * 0.95 - v.h);
    c.save();
    c.translate(bx, by);
    drawBoard(c, v, p, { segs: Q.pathSegments(p.solution), solved: true, marksStrong: true, clueFs: v.fs });
    c.restore();
    // Title only.
    c.fillStyle = COLORS.ink;
    c.textBaseline = 'alphabetic';
    var areaW = land ? bx - w * 0.06 : w * 0.86;
    var areaH = land ? h * 0.7 : by - h * 0.06;
    var fs = Math.floor(Math.min(areaH / 2.3, areaW / 3.3));
    c.font = '700 ' + fs + 'px Caladea, Georgia, serif';
    var maxW = Math.max(c.measureText('Margin').width, c.measureText('Line').width);
    if (maxW > areaW) { fs = Math.floor((fs * areaW) / maxW); c.font = '700 ' + fs + 'px Caladea, Georgia, serif'; }
    var tx = land ? w * 0.05 : w / 2;
    c.textAlign = land ? 'left' : 'center';
    var ty = land ? h / 2 - fs * 0.08 : h * 0.03 + areaH / 2 - fs * 0.08;
    c.fillText('Margin', tx, ty);
    c.fillText('Line', tx, ty + fs * 1.02);
    // A pencil underline under the title.
    var ux = land ? tx : tx - c.measureText('Line').width / 2;
    pencil(c, ux, ty + fs * 1.22, ux + c.measureText('Line').width * 1.15, ty + fs * 1.2, 'cover-underline', Math.max(2, fs * 0.05), 0.7, COLORS.ink);
    document.title = 'cover-ready';
    window.__coverReady = true;
  }

  // ---------- test and capture API ----------
  window.__qpp = {
    ready: false,
    screen: function () { return screen; },
    level: function () { return G.mode === 'level' ? G.id : 'daily-' + G.date; },
    puzzle: function () { return JSON.parse(JSON.stringify(G.p)); },
    solved: function () { return G.solved; },
    segs: function () { return segList(); },
    cellCenter: function (r, c) {
      var rect = canvas.getBoundingClientRect();
      return { x: rect.left + view.x0 + (c + 0.5) * view.cell, y: rect.top + view.y0 + (r + 0.5) * view.cell };
    },
    view: function () { return JSON.parse(JSON.stringify(view)); },
    tick: function (ms) { manualTime += ms; frame(); },
    goLevel: function (id) { stack = []; show('game', true); startPuzzle('level', id); resumePlay(); },
    goDaily: function (date) { stack = []; show('game', true); startPuzzle('daily', date || today()); resumePlay(); },
    open: function (name) { show(name); },
    setLevelsTab: function (ci) { levelsTab = ci; if (screen === 'levels') renderLevels(); },
    setHowStep: function (k) { howStep = k; renderHowto(); },
    save: function () { return JSON.parse(JSON.stringify(save)); },
    setSave: function (s) { save = s; persist(true); },
    storeKind: function () { return window.QStore.kind; },
    audio: function () { return window.QAudio.state(); },
    portal: function () { return { name: portal.name, ready: portal.ready, log: portal.log.slice() }; },
    hintWait: hintWait,
    tableDaily: function (d) { return JSON.parse(JSON.stringify(tableDaily(d))); },
    dailyTable: function () {
      var T = window.QPP_DAILIES || {};
      return { start: T.start || '', days: (T.days || []).length };
    },
    hints: function () { return G.hints; },
    adActive: function () { return adActive; }
  };

  // ---------- boot ----------
  function boot() {
    portal.onMute(function (m) { window.QAudio.setPortalMute(m); });
    window.QStore.init(portal.ready ? portal.storage : null);
    save = window.QStore.load() || defaults();
    if (!save.settings) save.settings = { sound: true, music: true };
    if (!(save.cur >= 1 && save.cur <= LEVELS.length)) save.cur = 1;
    if (!chapterOpen(LEVELS[save.cur - 1].chapter)) save.cur = nextCur(1) || 1;
    window.QAudio.setSound(save.settings.sound);
    window.QAudio.setMusic(CAPTURE ? false : save.settings.music);
    makeGrain();
    if (CAPTURE === 'cover') {
      drawCover(+params.get('w') || innerWidth, +params.get('h') || innerHeight);
      return;
    }
    portal.loadingStop();
    var ready = function () {
      window.__qpp.ready = true;
      document.documentElement.setAttribute('data-ready', '1');
      if (!CAPTURE) requestAnimationFrame(frame);
    };
    var b = save.board;
    if (portal.titleScreen) {
      show('title', true);
      app.classList.remove('hide-until-ready');
      ready();
    } else if (b && b.k && b.k.charAt(0) === 'D' && b.k.slice(1) === today()) {
      withDaily(today(), function () {
        startPuzzle('daily', today());
        show('game', true);
        ready();
      });
    } else {
      startPuzzle('level', save.cur);
      show('game', true);
      ready();
    }
  }

  var fontsReady = document.fonts && document.fonts.load
    ? Promise.all([
      document.fonts.load('600 18px Inter'),
      document.fonts.load('400 16px Inter'),
      document.fonts.load('700 40px Caladea'),
      document.fonts.load('400 20px Caladea')
    ]).catch(function () {})
    : Promise.resolve();
  var fontTimeout = new Promise(function (resolve) { setTimeout(resolve, 2500); });

  portal.init().then(function () {
    portal.loadingStart();
    return Promise.race([fontsReady, fontTimeout]);
  }, function () {
    return Promise.race([fontsReady, fontTimeout]);
  }).then(boot);
})();
