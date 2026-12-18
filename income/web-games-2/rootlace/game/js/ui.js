/* Rootlace board: drawing, input, how-to panels and store covers. Defines window.GAME, the game half
   of the interface that shared/js/shell.js drives (screens, saving, hints, ads live there).
   Depends on RL (engine.js), GAME_LEVELS (levels.js), GAME_DAILIES (dailies.js); SHELL is set by
   shell.js, which loads after this file. */
(function () {
  'use strict';
  var RL = window.RL;
  var DATA = window.GAME_LEVELS;
  var COL = {
    soil: '#3b2a20', soilDeep: '#2c1f17', tile: '#5a4232', tileHi: '#694d3a', pebbleTile: '#4a372a',
    root: '#e9dcc2', rootEdge: '#20140d', gold: '#f2b64a', violet: '#a77be0', budCore: '#2a1d15',
    pebble: '#8e877c', pebbleHi: '#b1aa9e', stone: '#a0978b', stoneEdge: '#5f574e', nail: '#c8c6bf',
    peg: '#c98d4f', pegEdge: '#6b4524', sky1: '#18212c', sky2: '#33443f', grass: '#4d7438', grassHi: '#6a9449',
    cursor: '#fff4dc', ink: '#f1e7d4'
  };
  var GLOW = [COL.gold, COL.violet];
  var F = 6; // soil frame around the tiles, CSS px
  var LONG_PRESS = 450;

  function S() { return window.SHELL; }
  function ease(t) { t = Math.max(0, Math.min(1, t)); return 1 - (1 - t) * (1 - t) * (1 - t); }

  // ---------- board state ----------
  var B = {
    p: null, rot: null, pins: {}, res: null, view: null,
    anim: {}, bloomAt: {}, shake: {}, flash: null, cursor: -1, keyboard: false, down: null,
    solvedAt: 0, startRot: ''
  };
  function pinList() { return Object.keys(B.pins).map(Number).sort(function (a, b) { return a - b; }); }
  function fixed(i) { return RL.prep(B.p).fixed[i] === 1; }
  function refresh(now) {
    B.res = RL.check(B.p, B.rot);
    var fresh = 0;
    for (var i = 0; i < B.rot.length; i++) {
      if (B.res.bloom[i]) {
        if (B.bloomAt[i] === undefined) { B.bloomAt[i] = now; fresh++; }
      } else {
        delete B.bloomAt[i];
      }
    }
    if (B.res.solved && !B.solvedAt) B.solvedAt = now;
    if (!B.res.solved) B.solvedAt = 0;
    return fresh;
  }
  function budCount(p, res) {
    var n = 0, k = 0;
    for (var i = 0; i < p.k.length; i++) if (p.k.charAt(i) === 'B') { n++; if (res && res.bloom[i]) k++; }
    return { n: n, k: k };
  }

  // ---------- layout ----------
  function skyFor(cell) { return Math.round(Math.max(34, Math.min(72, cell * 0.9))); }
  function fitView(w, h, roomW, roomH, maxCell) {
    var cell = Math.max(10, Math.floor(Math.min((roomW - 2 * F) / w, maxCell)));
    while (cell > 10 && skyFor(cell) + h * cell + 2 * F > roomH) cell--;
    var sky = skyFor(cell);
    return { cols: w, rows: h, cell: cell, sky: sky, x0: F, y0: sky + F, w: w * cell + 2 * F, h: sky + h * cell + 2 * F };
  }
  function cellAt(x, y) {
    var v = B.view;
    if (!v) return -1;
    var col = Math.floor((x - v.x0) / v.cell), row = Math.floor((y - v.y0) / v.cell);
    if (col < 0 || row < 0 || col >= v.cols || row >= v.rows) return -1;
    return row * v.cols + col;
  }
  function centre(v, i) {
    return { x: v.x0 + ((i % v.cols) + 0.5) * v.cell, y: v.y0 + (((i / v.cols) | 0) + 0.5) * v.cell };
  }

  // ---------- texture (made at run time, no image files) ----------
  var grain = null;
  function makeGrain() {
    var c = document.createElement('canvas');
    c.width = c.height = 128;
    var g = c.getContext('2d');
    var r = new RL.Rng('rootlace-grain');
    for (var i = 0; i < 1500; i++) {
      var a = 0.04 + r.next() * 0.08;
      g.fillStyle = r.next() < 0.6 ? 'rgba(20,10,5,' + a + ')' : 'rgba(255,230,190,' + a * 0.6 + ')';
      g.fillRect(r.next() * 128, r.next() * 128, 1 + r.next() * 2, 1 + r.next());
    }
    grain = c;
  }

  // ---------- drawing ----------
  function roundRect(c, x, y, w, h, r) {
    c.beginPath();
    c.moveTo(x + r, y);
    c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r);
    c.arcTo(x, y, x + w, y, r);
    c.closePath();
  }

  function drawSky(c, v, st, offX, offY) {
    var x = offX || 0, y = offY || 0;
    var g = c.createLinearGradient(0, y, 0, y + v.sky);
    g.addColorStop(0, COL.sky1);
    g.addColorStop(1, COL.sky2);
    c.fillStyle = g;
    c.fillRect(x, y, v.w, v.sky);
    var r = new RL.Rng('stars' + v.w);
    c.fillStyle = 'rgba(255,245,220,0.5)';
    for (var i = 0; i < Math.round(v.w / 18); i++) c.fillRect(x + r.next() * v.w, y + r.next() * v.sky * 0.55, 1.2, 1.2);
    // grass line
    var gy = y + v.sky - 5;
    c.fillStyle = COL.grass;
    c.fillRect(x, gy, v.w, 5);
    c.strokeStyle = COL.grassHi;
    c.lineWidth = 1.2;
    c.beginPath();
    for (var k = 0; k < v.w; k += 5) {
      var hgt = 3 + r.next() * 5;
      c.moveTo(x + k, gy + 1);
      c.lineTo(x + k + (r.next() - 0.5) * 3, gy - hgt);
    }
    c.stroke();
    // flowers for bloomed buds
    var p = st.p, seen = {};
    for (var b = 0; b < p.k.length; b++) {
      if (!st.res.bloom[b]) continue;
      var col = b % v.cols, row = (b / v.cols) | 0;
      var n = seen[col] = (seen[col] || 0) + 1;
      var fx = x + v.x0 + (col + 0.5) * v.cell + (n > 1 ? (n % 2 ? 1 : -1) * v.cell * 0.22 * Math.ceil((n - 1) / 2) : 0);
      var grow = st.bloomAt && st.bloomAt[b] !== undefined ? ease((st.now - st.bloomAt[b]) / 450) : 1;
      if (grow <= 0) continue;
      var stem = (v.sky * 0.34 + (row % 3) * v.sky * 0.09) * grow;
      c.strokeStyle = COL.grassHi;
      c.lineWidth = 2;
      c.beginPath();
      c.moveTo(fx, gy + 2);
      c.quadraticCurveTo(fx + 3, gy - stem * 0.5, fx, gy - stem);
      c.stroke();
      flower(c, fx, gy - stem, Math.min(v.sky * 0.17, v.cell * 0.2) * grow, +p.c.charAt(b));
    }
  }

  function flower(c, x, y, r, colour) {
    if (r <= 0.5) return;
    c.save();
    c.translate(x, y);
    c.fillStyle = GLOW[colour];
    c.strokeStyle = 'rgba(30,18,10,0.6)';
    c.lineWidth = 1;
    for (var k = 0; k < 5; k++) {
      var a = (k / 5) * Math.PI * 2 - Math.PI / 2;
      c.beginPath();
      if (colour === 0) {
        c.arc(Math.cos(a) * r * 0.62, Math.sin(a) * r * 0.62, r * 0.48, 0, Math.PI * 2);
      } else {
        c.save();
        c.rotate(a);
        c.moveTo(0, 0);
        c.quadraticCurveTo(r * 0.55, -r * 0.42, r * 1.15, 0);
        c.quadraticCurveTo(r * 0.55, r * 0.42, 0, 0);
        c.restore();
      }
      c.fill();
      c.stroke();
    }
    c.fillStyle = colour === 0 ? '#7a4a12' : '#f3e9ff';
    c.beginPath();
    c.arc(0, 0, r * 0.3, 0, Math.PI * 2);
    c.fill();
    c.restore();
  }

  function drawTiles(c, v, st) {
    var p = st.p;
    c.fillStyle = COL.soilDeep;
    c.fillRect(0, v.sky, v.w, v.h - v.sky);
    for (var i = 0; i < p.k.length; i++) {
      var col = i % v.cols, row = (i / v.cols) | 0;
      var x = v.x0 + col * v.cell, y = v.y0 + row * v.cell;
      var peb = p.k.charAt(i) === 'O';
      var sx = 0;
      if (st.shake && st.shake[i] !== undefined) {
        var e = (st.now - st.shake[i]) / 300;
        if (e < 1) sx = Math.sin(e * Math.PI * 6) * 3 * (1 - e);
      }
      var g = c.createLinearGradient(0, y, 0, y + v.cell);
      g.addColorStop(0, peb ? COL.pebbleTile : COL.tileHi);
      g.addColorStop(1, peb ? '#3f2e23' : COL.tile);
      c.fillStyle = g;
      roundRect(c, x + 1.5 + sx, y + 1.5, v.cell - 3, v.cell - 3, Math.max(3, v.cell * 0.1));
      c.fill();
      if (peb) pebbles(c, x + sx, y, v.cell, i);
    }
    if (grain) {
      c.save();
      c.globalAlpha = 0.6;
      c.fillStyle = c.createPattern(grain, 'repeat');
      c.fillRect(0, v.sky, v.w, v.h - v.sky);
      c.restore();
    }
  }

  function pebbles(c, x, y, s, i) {
    var r = new RL.Rng('pebble' + i);
    for (var k = 0; k < 3; k++) {
      var px = x + s * (0.28 + r.next() * 0.44), py = y + s * (0.28 + r.next() * 0.44);
      var rx = s * (0.1 + r.next() * 0.06), ry = rx * (0.6 + r.next() * 0.25);
      c.fillStyle = k === 1 ? COL.pebbleHi : COL.pebble;
      c.strokeStyle = 'rgba(20,12,8,0.7)';
      c.lineWidth = 1.2;
      c.beginPath();
      c.ellipse(px, py, rx, ry, r.next() * Math.PI, 0, Math.PI * 2);
      c.fill();
      c.stroke();
    }
  }

  // One cell's roots. Bridges are two passes: north-south under the stone, east-west over it.
  function drawCell(c, v, st, i) {
    var p = st.p, kind = p.k.charAt(i);
    if (kind === 'O') return;
    var m = st.rot[i];
    var pc = centre(v, i), half = v.cell / 2;
    var w = Math.max(4, v.cell * 0.17);
    var angle = 0;
    var an = st.anim && st.anim[i];
    if (an) {
      var e = (st.now - an.t) / 170;
      if (e < 1) angle = -an.dir * an.turns * (Math.PI / 2) * (1 - ease(e));
    }
    var sx = 0;
    if (st.shake && st.shake[i] !== undefined) {
      var se = (st.now - st.shake[i]) / 300;
      if (se < 1) sx = Math.sin(se * Math.PI * 6) * 3 * (1 - se);
    }
    c.save();
    c.translate(pc.x + sx, pc.y);
    if (angle) c.rotate(angle);
    var loose = st.res.loose[i];
    var N = p.w * p.h;
    if (kind === 'X') {
      arms(c, 5, loose, half, w, glowOf(st, i), st);
      c.fillStyle = COL.stone;
      c.strokeStyle = COL.stoneEdge;
      c.lineWidth = 2;
      roundRect(c, -half * 0.62, -half * 0.42, half * 1.24, half * 0.84, half * 0.16);
      c.fill();
      c.stroke();
      c.strokeStyle = 'rgba(255,255,255,0.25)';
      c.lineWidth = 1.5;
      c.beginPath();
      c.moveTo(-half * 0.5, -half * 0.3);
      c.lineTo(half * 0.5, -half * 0.3);
      c.stroke();
      arms(c, 10, loose, half, w, glowOf(st, i + N), st);
    } else {
      arms(c, m, loose, half, w, glowOf(st, i), st);
      if (kind === 'S') seedShape(c, half, +p.c.charAt(i), st.res.glow[i] >= 0);
      if (kind === 'B') budShape(c, half, +p.c.charAt(i), !!st.res.bloom[i], st.bloomAt ? st.bloomAt[i] : undefined, st.now);
    }
    c.restore();
  }
  function glowOf(st, node) {
    var g = st.res.glow[node];
    return g >= 0 ? g : -1;
  }
  var DX = [0, 1, 0, -1], DY = [-1, 0, 1, 0];
  function arms(c, m, loose, half, w, glow, st) {
    var colour = glow >= 0 ? GLOW[glow] : COL.root;
    var list = [];
    for (var d = 0; d < 4; d++) if (m & (1 << d)) list.push(d);
    if (!list.length) return;
    var shimmer = st.solvedAt ? 0.5 + 0.5 * Math.sin((st.now - st.solvedAt) / 160) : 0;
    if (glow >= 0) {
      c.globalAlpha = 0.2 + (st.solvedAt && st.now - st.solvedAt < 1800 ? 0.2 * shimmer : 0);
      c.strokeStyle = colour;
      c.lineCap = 'round';
      c.lineWidth = w * 2.4;
      list.forEach(function (d) { seg(c, d, (loose & (1 << d)) ? half * 0.78 : half); });
      c.globalAlpha = 1;
    }
    // outline, then fill
    [[COL.rootEdge, w + 3.5], [colour, w]].forEach(function (pass, k) {
      c.strokeStyle = pass[0];
      c.fillStyle = pass[0];
      c.lineWidth = pass[1];
      c.lineCap = 'butt';
      list.forEach(function (d) {
        var lo = loose & (1 << d);
        var len = lo ? half * 0.74 : half + (k ? 0 : -0.01);
        seg(c, d, len);
        if (lo) fray(c, d, len, w, pass[0], pass[1] - w + w * 0.34);
      });
      c.beginPath();
      c.arc(0, 0, pass[1] / 2, 0, Math.PI * 2);
      c.fill();
    });
    // a thin darker vein for texture
    c.strokeStyle = 'rgba(60,35,20,0.28)';
    c.lineWidth = Math.max(1, w * 0.16);
    list.forEach(function (d) {
      var lo = loose & (1 << d);
      seg(c, d, lo ? half * 0.7 : half);
    });
  }
  function seg(c, d, len) {
    c.beginPath();
    c.moveTo(0, 0);
    c.lineTo(DX[d] * len, DY[d] * len);
    c.stroke();
  }
  // Frayed tip at a loose end: three short strands fanning out.
  function fray(c, d, len, w, colour, lw) {
    var ex = DX[d] * len, ey = DY[d] * len;
    var a0 = Math.atan2(DY[d], DX[d]);
    c.save();
    c.strokeStyle = colour;
    c.lineWidth = Math.max(1.5, lw);
    c.lineCap = 'round';
    [-0.65, 0, 0.65].forEach(function (da) {
      var a = a0 + da;
      c.beginPath();
      c.moveTo(ex, ey);
      c.lineTo(ex + Math.cos(a) * w * 0.95, ey + Math.sin(a) * w * 0.95);
      c.stroke();
    });
    c.restore();
  }
  function seedShape(c, half, colour, lit) {
    var rx = half * 0.46, ry = half * 0.38;
    if (lit) {
      c.fillStyle = GLOW[colour];
      c.globalAlpha = 0.25;
      c.beginPath();
      c.arc(0, 0, half * 0.72, 0, Math.PI * 2);
      c.fill();
      c.globalAlpha = 1;
    }
    var g = c.createRadialGradient(-rx * 0.3, -ry * 0.4, 1, 0, 0, rx * 1.1);
    g.addColorStop(0, colour === 0 ? '#ffe2a3' : '#dcc6ff');
    g.addColorStop(1, GLOW[colour]);
    c.fillStyle = g;
    c.strokeStyle = COL.rootEdge;
    c.lineWidth = 2.5;
    c.beginPath();
    c.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
    c.fill();
    c.stroke();
    // seed line
    c.strokeStyle = 'rgba(40,20,10,0.45)';
    c.lineWidth = 1.5;
    c.beginPath();
    c.moveTo(-rx * 0.55, 0);
    c.quadraticCurveTo(0, -ry * 0.35, rx * 0.55, 0);
    c.stroke();
  }
  function budShape(c, half, colour, bloomed, at, now) {
    var r = half * 0.3;
    if (bloomed) {
      var grow = at !== undefined ? 0.4 + 0.6 * ease((now - at) / 380) : 1;
      flower(c, 0, 0, half * 0.5 * grow, colour);
      return;
    }
    c.fillStyle = COL.budCore;
    c.strokeStyle = GLOW[colour];
    c.lineWidth = Math.max(2.5, half * 0.12);
    c.beginPath();
    c.arc(0, 0, r, 0, Math.PI * 2);
    c.fill();
    c.stroke();
    // closed petals
    c.fillStyle = GLOW[colour];
    c.globalAlpha = 0.55;
    c.beginPath();
    if (colour === 0) c.arc(0, 0, r * 0.38, 0, Math.PI * 2);
    else { c.moveTo(0, -r * 0.55); c.lineTo(r * 0.4, r * 0.3); c.lineTo(-r * 0.4, r * 0.3); c.closePath(); }
    c.fill();
    c.globalAlpha = 1;
  }

  function drawPins(c, v, st) {
    var p = st.p, rad = Math.max(3.5, v.cell * 0.075);
    var nails = {};
    (p.pins || []).forEach(function (i) { nails[i] = true; });
    for (var i = 0; i < p.k.length; i++) {
      var isNail = nails[i], isPeg = st.pins && st.pins[i];
      if (!isNail && !isPeg) continue;
      var pc = centre(v, i), x = pc.x - v.cell * 0.31, y = pc.y - v.cell * 0.31;
      c.beginPath();
      c.arc(x, y, rad, 0, Math.PI * 2);
      c.fillStyle = isNail ? COL.nail : COL.peg;
      c.strokeStyle = isNail ? '#3a3835' : COL.pegEdge;
      c.lineWidth = 1.6;
      c.fill();
      c.stroke();
      c.beginPath();
      c.arc(x - rad * 0.3, y - rad * 0.3, rad * 0.35, 0, Math.PI * 2);
      c.fillStyle = isNail ? '#ffffff' : '#f0c08c';
      c.fill();
    }
  }

  function drawGarden(c, v, st) {
    drawSky(c, v, st);
    drawTiles(c, v, st);
    for (var i = 0; i < st.p.k.length; i++) drawCell(c, v, st, i);
    drawPins(c, v, st);
  }

  function liveState(now) {
    return { p: B.p, rot: B.rot, res: B.res, pins: B.pins, anim: B.anim, bloomAt: B.bloomAt, shake: B.shake, now: now, solvedAt: B.solvedAt };
  }
  function ghostCell() {
    if (!B.p || B.p.id !== 1 || S().reduced || B.res.solved) return -1;
    if (B.rot.join(',') !== B.startRot) return -1;
    var h = RL.nextHint(B.p, B.rot);
    return h ? h.cell : -1;
  }
  function draw(c, now) {
    var v = B.view;
    drawGarden(c, v, liveState(now));
    var gc = ghostCell();
    if (gc >= 0) {
      var t = (now % 1600) / 1600, pc = centre(v, gc);
      c.strokeStyle = COL.cursor;
      c.globalAlpha = 0.65 * (1 - t);
      c.lineWidth = 3;
      c.beginPath();
      c.arc(pc.x, pc.y, v.cell * (0.25 + 0.25 * t), 0, Math.PI * 2);
      c.stroke();
      c.globalAlpha = 1;
    }
    if (B.flash && now < B.flash.until) {
      var fc = centre(v, B.flash.cell), a = (B.flash.until - now) / 1000;
      c.strokeStyle = COL.gold;
      c.globalAlpha = Math.min(1, a * 1.5);
      c.lineWidth = 3;
      roundRect(c, fc.x - v.cell / 2 + 3, fc.y - v.cell / 2 + 3, v.cell - 6, v.cell - 6, v.cell * 0.12);
      c.stroke();
      c.globalAlpha = 1;
    }
    if (B.down && !B.down.moved && !B.down.done) {
      var e = (now - B.down.t - 150) / (LONG_PRESS - 150);
      if (e > 0) {
        var dc = centre(v, B.down.cell);
        c.strokeStyle = COL.cursor;
        c.lineWidth = 3;
        c.beginPath();
        c.arc(dc.x, dc.y, v.cell * 0.42, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(1, e));
        c.stroke();
      }
    }
    if (B.keyboard && B.cursor >= 0) {
      var cc = centre(v, B.cursor), h = v.cell / 2 - 3;
      c.strokeStyle = COL.cursor;
      c.lineWidth = 2.5;
      c.setLineDash([6, 4]);
      c.strokeRect(cc.x - h, cc.y - h, h * 2, h * 2);
      c.setLineDash([]);
    }
  }

  // ---------- moves ----------
  function snapshot() { return { r: B.rot.slice(), q: pinList() }; }
  function turn(i, ccw) {
    var now = S().now();
    if (fixed(i) || B.pins[i]) {
      B.shake[i] = now;
      S().sound('blocked');
      var kind = B.p.k.charAt(i);
      S().tip(B.pins[i] ? 'This square is pinned. Long-press it to unpin.'
        : kind === 'O' ? 'Pebbles hold no root.' : kind === 'X' ? 'Stone bridges do not turn.' : 'A nailed square does not turn.');
      return;
    }
    var before = snapshot();
    B.rot[i] = ccw ? RL.rotCCW(B.rot[i]) : RL.rotCW(B.rot[i]);
    B.anim[i] = { t: now, dir: ccw ? -1 : 1, turns: 1 };
    S().sound('turn');
    if (refresh(now)) S().sound('bloom');
    S().commit(before);
  }
  function togglePin(i) {
    if (i < 0) return;
    var now = S().now();
    if (fixed(i)) { B.shake[i] = now; S().sound('blocked'); return; }
    var before = snapshot();
    if (B.pins[i]) delete B.pins[i]; else B.pins[i] = true;
    S().sound('pin');
    S().commit(before);
  }
  function initCursor() {
    for (var i = 0; i < B.rot.length; i++) if (!fixed(i)) return i;
    return 0;
  }

  // ---------- daily table ----------
  function dayNumber(d) {
    var p = d.split('-');
    return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 86400000);
  }
  function dailyFromTable(date) {
    var T = window.GAME_DAILIES;
    if (!T || !T.start || !T.days) return null;
    var e = T.days[dayNumber(date) - dayNumber(T.start)];
    if (!e) return null;
    var p = { id: 'daily-' + date, w: e[0], h: e[1], k: e[2], c: e[3], sol: e[4], start: e[5], pins: e[6] || [], grade: 0 };
    return RL.check(p, p.sol).solved && !RL.check(p, p.start).solved ? p : null;
  }

  // ---------- how to play: three small animated gardens ----------
  var HOW = [
    { p: { id: 'how1', w: 3, h: 2, k: 'BOBLSL', c: '0.0.0.', sol: [4, 0, 4, 3, 10, 9], pins: [] }, start: [4, 0, 4, 9, 10, 12], taps: [3, 5] },
    { p: { id: 'how2', w: 3, h: 2, k: 'LLBSLL', c: '..00..', sol: [6, 12, 4, 1, 3, 9], pins: [] }, start: [6, 12, 4, 1, 9, 12], taps: [4, 5] },
    { p: { id: 'how3', w: 3, h: 3, k: 'OSOSXBOBO', c: '.1.0.0.1.', sol: [0, 4, 0, 2, 15, 8, 0, 1, 0], pins: [] }, start: [0, 4, 0, 1, 15, 8, 0, 8, 0], taps: [3, 7] }
  ];
  var HOW_TEXT = [
    'Tap a square to turn its root a quarter turn. Join every bud to the seed. When a bud is joined, it blooms.',
    'No root may end in open soil or at the edge of the garden, and the roots may not form a loop.',
    'In gardens with two seeds, each bud must join the seed of its colour, and the two root systems may never meet. Stone bridges let one root pass over another. Pebbles hold no root.'
  ];
  var HOW_LEAD = 900, HOW_STEP = 1000, HOW_HOLD = 2000;
  function howFrame(c, w, h, step, t) {
    var H = HOW[step], n = H.taps.length;
    var period = HOW_LEAD + n * HOW_STEP + HOW_HOLD;
    var tt = t >= 1e8 ? period - 1 : t % period;
    var rot = H.start.slice(), anim = {}, bloomAt = {}, tapAt = [];
    var res = RL.check(H.p, rot);
    for (var k = 0; k < n; k++) {
      var at = HOW_LEAD + k * HOW_STEP;
      tapAt.push(at);
      if (tt < at) break;
      rot[H.taps[k]] = RL.rotCW(rot[H.taps[k]]);
      anim[H.taps[k]] = { t: at, dir: 1, turns: 1 };
      var r2 = RL.check(H.p, rot);
      for (var b = 0; b < rot.length; b++) if (r2.bloom[b] && !res.bloom[b]) bloomAt[b] = at;
      res = r2;
    }
    var v = fitView(H.p.w, H.p.h, w, h, 90);
    var ox = Math.round((w - v.w) / 2), oy = Math.round((h - v.h) / 2);
    c.save();
    c.translate(ox, oy);
    drawGarden(c, v, { p: H.p, rot: rot, res: res, pins: {}, anim: anim, bloomAt: bloomAt, shake: {}, now: tt, solvedAt: 0 });
    // the finger: a ring on the square about to turn
    for (k = 0; k < n; k++) {
      var d = tapAt[k] - tt;
      if (d > 0 && d < 420) {
        var pc = centre(v, H.taps[k]);
        c.strokeStyle = COL.cursor;
        c.globalAlpha = 1 - d / 420;
        c.lineWidth = 3;
        c.beginPath();
        c.arc(pc.x, pc.y, v.cell * 0.36, 0, Math.PI * 2);
        c.stroke();
        c.globalAlpha = 1;
      }
    }
    c.restore();
  }

  // ---------- store covers (a garden made only for the covers, never a shipped level) ----------
  function drawCover(c, w, h) {
    var bg = c.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, '#1a222c');
    bg.addColorStop(0.45, '#2a2420');
    bg.addColorStop(1, '#3b2a20');
    c.fillStyle = bg;
    c.fillRect(0, 0, w, h);
    var r = new RL.Rng('cover-stars');
    c.fillStyle = 'rgba(255,245,220,0.45)';
    for (var i = 0; i < 90; i++) c.fillRect(r.next() * w, r.next() * h * 0.4, 1.5, 1.5);
    var p = RL.generate({ seed: 'rootlace-cover', w: 5, h: 4, seeds: 2, pebbles: [0, 0], bridges: [1, 1], wrong: 'min:0.6',
      maxPinFrac: 0.15, budget: 60000, attempts: 600 });
    p.pins = [];
    var res = RL.check(p, p.sol);
    var land = w / h > 1.2, square = !land && w / h > 0.85;
    var m = Math.round(Math.min(w, h) * 0.08); // 8% safe margin
    var area = land ? { x: w * 0.47, y: m, w: w * 0.53 - m, h: h - 2 * m }
      : square ? { x: m, y: h * 0.36, w: w - 2 * m, h: h * 0.64 - m } : { x: m, y: h * 0.34, w: w - 2 * m, h: h * 0.66 - m };
    var v = fitView(p.w, p.h, area.w, area.h, 400);
    var bx = Math.round(area.x + (area.w - v.w) / 2), by = Math.round(area.y + (area.h - v.h) / 2);
    c.save();
    c.translate(bx, by);
    c.shadowColor = 'rgba(0,0,0,0.5)';
    c.shadowBlur = Math.max(6, v.cell * 0.4);
    c.fillStyle = COL.soilDeep;
    c.fillRect(0, v.sky, v.w, v.h - v.sky);
    c.shadowBlur = 0;
    drawGarden(c, v, { p: p, rot: p.sol, res: res, pins: {}, anim: {}, bloomAt: {}, shake: {}, now: 0, solvedAt: 0 });
    c.restore();
    // title
    var tArea = land ? { x: m, y: m, w: w * 0.44 - m, h: h - 2 * m } : { x: m, y: m, w: w - 2 * m, h: (square ? h * 0.33 : h * 0.31) - m };
    var fs = Math.floor(Math.min(tArea.h * 0.62, tArea.w / 3.9));
    c.font = '700 ' + fs + 'px Caladea, Georgia, serif';
    var tw = c.measureText('Rootlace').width;
    if (tw > tArea.w) { fs = Math.floor(fs * tArea.w / tw); c.font = '700 ' + fs + 'px Caladea, Georgia, serif'; tw = c.measureText('Rootlace').width; }
    c.textBaseline = 'alphabetic';
    c.textAlign = 'left';
    var tx = land ? tArea.x : Math.round((w - tw) / 2);
    var ty = Math.round(tArea.y + tArea.h / 2 + fs * 0.3);
    c.fillStyle = COL.ink;
    c.shadowColor = 'rgba(0,0,0,0.55)';
    c.shadowBlur = fs * 0.12;
    c.fillText('Rootlace', tx, ty);
    c.shadowBlur = 0;
    // a root underline: gold from the left, violet from the right, a seed at each end
    var uy = ty + fs * 0.24, lw = Math.max(3, fs * 0.075);
    [[COL.gold, tx, tx + tw * 0.48], [COL.violet, tx + tw, tx + tw * 0.52]].forEach(function (s) {
      c.strokeStyle = COL.rootEdge;
      c.lineWidth = lw + 3;
      c.lineCap = 'round';
      c.beginPath(); c.moveTo(s[1], uy); c.lineTo(s[2], uy); c.stroke();
      c.strokeStyle = s[0];
      c.lineWidth = lw;
      c.beginPath(); c.moveTo(s[1], uy); c.lineTo(s[2], uy); c.stroke();
    });
    flower(c, tx, uy, lw * 1.6, 0);
    flower(c, tx + tw, uy, lw * 1.6, 1);
  }

  // ---------- the interface the shell drives ----------
  function chapterInfo(ci) {
    var ch = DATA.chapters[ci], dims = {}, seeds = 1, peb = false, bri = false;
    for (var id = ch.first; id < ch.first + ch.count; id++) {
      var p = DATA.levels[id - 1];
      dims[p.w + ' x ' + p.h] = true;
      var s = 0;
      for (var i = 0; i < p.k.length; i++) {
        var k = p.k.charAt(i);
        if (k === 'S') s++;
        if (k === 'O') peb = true;
        if (k === 'X') bri = true;
      }
      seeds = Math.max(seeds, s);
    }
    var parts = [seeds === 2 ? 'gold and violet seeds' : 'one seed'];
    if (peb) parts.push('pebbles');
    if (bri) parts.push('stone bridges');
    var d = Object.keys(dims);
    return d.join(' and ') + ' gardens, ' + parts.join(', ') + '.';
  }

  window.GAME = {
    id: 'rootlace',
    title: 'Rootlace',
    levels: DATA,
    fonts: ['700 40px Caladea', '400 16px Inter', '600 16px Inter'],
    makingText: "Making today's garden.",
    cardDelay: 900,
    restartDialog: { title: 'Start this garden again?', text: 'Every square turns back to where it began. Undo brings it back.', ok: 'Start again' },
    tips: {
      1: 'Tap a square to turn it. Join every bud to the seed.',
      2: 'No root may end in open soil or at the edge of the garden.',
      3: 'Sure of a square? Long-press it (or press P) to pin it.',
      4: 'The roots may not form a loop. Right-click turns a square back.'
    },
    boot: function () { makeGrain(); },
    begin: function (p, saved) {
      B.p = p;
      var N = p.w * p.h, ok = saved && saved.r && saved.r.length === N;
      if (ok) {
        for (var i = 0; i < N; i++) {
          if (RL.turnsBetween(saved.r[i], p.sol[i]) < 0 || (RL.prep(p).fixed[i] && saved.r[i] !== p.sol[i])) { ok = false; break; }
        }
      }
      B.rot = ok ? saved.r.slice() : p.start.slice();
      B.pins = {};
      if (ok && saved.q) saved.q.forEach(function (x) { if (x >= 0 && x < N && !RL.prep(p).fixed[x]) B.pins[x] = true; });
      B.anim = {};
      B.bloomAt = {};
      B.shake = {};
      B.flash = null;
      B.cursor = -1;
      B.keyboard = false;
      B.down = null;
      B.solvedAt = 0;
      B.startRot = p.start.join(',');
      refresh(-1e9);
      if (B.res.solved) B.solvedAt = -1e9;
    },
    subtitle: function (p, chName) {
      var seeds = (p.k.match(/S/g) || []).length;
      return (chName ? chName + ' · ' : '') + p.w + ' x ' + p.h + (!chName && seeds === 2 ? ' · two seeds' : '');
    },
    chapterInfo: chapterInfo,
    dailyInfo: function (date) {
      var s = RL.DAILY[RL.weekday(date)];
      return s.w + ' x ' + s.h + ' garden, ' + (s.seeds === 2 ? 'gold and violet seeds' : 'one seed') + '.';
    },
    dailyFromTable: dailyFromTable,
    dailyMake: function (date) { return RL.daily(date); },
    dailyTableInfo: function () { var T = window.GAME_DAILIES || {}; return { start: T.start || '', days: (T.days || []).length }; },
    boardData: function () { return { r: B.rot.slice(), q: pinList() }; },
    snapshot: snapshot,
    restore: function (s) {
      B.rot = s.r.slice();
      B.pins = {};
      s.q.forEach(function (x) { B.pins[x] = true; });
      B.anim = {};
      refresh(S().now());
    },
    reset: function () {
      B.rot = B.p.start.slice();
      B.pins = {};
      B.anim = {};
      refresh(S().now());
    },
    isSolved: function () { return !!(B.res && B.res.solved); },
    hint: function () {
      var h = RL.nextHint(B.p, B.rot);
      if (!h) return false;
      var now = S().now();
      var turns = RL.turnsBetween(B.rot[h.cell], h.mask);
      B.rot[h.cell] = h.mask;
      delete B.pins[h.cell];
      B.anim[h.cell] = { t: now, dir: 1, turns: turns };
      B.flash = { cell: h.cell, until: now + 1000 };
      S().sound('turn');
      if (refresh(now)) S().sound('bloom');
      return true;
    },
    layout: function (roomW, roomH) {
      var p = B.p, maxCell = Math.min(110, Math.floor(720 / Math.max(p.w, p.h)));
      B.view = fitView(p.w, p.h, roomW, roomH, maxCell);
      return { w: B.view.w, h: B.view.h };
    },
    draw: draw,
    animating: function (now) {
      if (B.down && !B.down.moved && !B.down.done && now - B.down.t >= LONG_PRESS) {
        B.down.done = true;
        togglePin(B.down.cell);
      }
      if (B.down) return true;
      if (B.flash && now < B.flash.until + 50) return true;
      if (B.solvedAt && now - B.solvedAt < 1900) return true;
      if (ghostCell() >= 0) return true;
      var k;
      for (k in B.anim) if (now - B.anim[k].t < 200) return true;
      for (k in B.shake) if (now - B.shake[k] < 320) return true;
      for (k in B.bloomAt) if (now - B.bloomAt[k] < 500) return true;
      return false;
    },
    pointerDown: function (x, y, e) {
      if (e.button > 2) return false;
      var cell = cellAt(x, y);
      if (cell < 0) return false;
      B.keyboard = false;
      B.down = { cell: cell, t: S().now(), x: x, y: y, moved: false, done: false, button: e.button };
      return true;
    },
    pointerMove: function (x, y) {
      var d = B.down;
      if (d && !d.moved && Math.abs(x - d.x) + Math.abs(y - d.y) > 12) d.moved = true;
    },
    pointerUp: function (x, y, e, cancelled) {
      var d = B.down;
      B.down = null;
      if (!d || cancelled || d.moved || d.done) return;
      if (S().now() - d.t >= LONG_PRESS) { togglePin(d.cell); return; }
      turn(d.cell, d.button === 2);
    },
    cancelInput: function () { B.down = null; },
    key: function (k, e) {
      var dirs = { ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3 };
      var w = B.p.w, h = B.p.h;
      if (k in dirs) {
        if (!B.keyboard || B.cursor < 0) {
          B.keyboard = true;
          if (B.cursor < 0) B.cursor = initCursor();
          return true;
        }
        var r = (B.cursor / w) | 0, c = B.cursor % w, d = dirs[k];
        r = Math.max(0, Math.min(h - 1, r + RL.DR[d]));
        c = Math.max(0, Math.min(w - 1, c + RL.DC[d]));
        B.cursor = r * w + c;
        return true;
      }
      if (k === ' ' || k === 'Enter') {
        if (!B.keyboard || B.cursor < 0) { B.keyboard = true; if (B.cursor < 0) B.cursor = initCursor(); return true; }
        turn(B.cursor, e.shiftKey);
        return true;
      }
      if (k === 'p') {
        if (B.cursor >= 0 && B.keyboard) togglePin(B.cursor);
        return true;
      }
      return false;
    },
    stat: function () {
      var b = budCount(B.p, B.res);
      return [b.k + ' of ' + b.n, 'in bloom'];
    },
    record: function () { return {}; },
    cardLines: function () { var b = budCount(B.p, B.res); return [b.n + (b.n === 1 ? ' bud' : ' buds') + ' in bloom']; },
    badge: function (c, hints) {
      if (hints) return false;
      c.strokeStyle = COL.grassHi;
      c.lineWidth = 3;
      c.beginPath();
      c.moveTo(32, 60);
      c.quadraticCurveTo(36, 44, 32, 30);
      c.stroke();
      flower(c, 32, 26, 18, 0);
      return true;
    },
    howto: {
      text: HOW_TEXT,
      fit: function (maxW, maxH) {
        var v = fitView(3, 3, Math.min(maxW, 420), Math.min(maxH, 330), 90);
        return { w: Math.min(maxW, Math.max(v.w, 3 * v.cell + 2 * F)), h: v.h };
      },
      frame: howFrame
    },
    cover: drawCover,
    test: {
      rot: function () { return B.rot.slice(); },
      pins: function () { return pinList(); },
      cellCenter: function (i) {
        var r = S().canvas.getBoundingClientRect(), pc = centre(B.view, i);
        return { x: r.left + pc.x, y: r.top + pc.y };
      },
      // Taps that solve the board from where it stands: [{cell, n}] with n clockwise turns.
      plan: function () {
        var out = [];
        for (var i = 0; i < B.rot.length; i++) {
          if (fixed(i)) continue;
          var n = RL.turnsBetween(B.rot[i], B.p.sol[i]);
          if (n > 0) out.push({ cell: i, n: n, pinned: !!B.pins[i] });
        }
        return out;
      },
      actions: function () {
        var acts = [], api = window.__qpp;
        api.plan().forEach(function (s) {
          var pt = api.cellCenter(s.cell);
          for (var k = 0; k < s.n; k++) acts.push({ type: 'tap', x: pt.x, y: pt.y });
        });
        return acts;
      },
      // Key presses that solve the board: the first arrow shows the cursor, then arrows and Space.
      keyPlan: function () {
        var keys = [], w = B.p.w, cur = B.cursor;
        if (!B.keyboard || cur < 0) { keys.push('ArrowRight'); cur = cur < 0 ? initCursor() : cur; }
        window.__qpp.plan().forEach(function (s) {
          var r0 = (cur / w) | 0, c0 = cur % w, r1 = (s.cell / w) | 0, c1 = s.cell % w;
          for (; r0 < r1; r0++) keys.push('ArrowDown');
          for (; r0 > r1; r0--) keys.push('ArrowUp');
          for (; c0 < c1; c0++) keys.push('ArrowRight');
          for (; c0 > c1; c0--) keys.push('ArrowLeft');
          for (var k = 0; k < s.n; k++) keys.push('Space');
          cur = s.cell;
        });
        return keys;
      }
    }
  };
})();
