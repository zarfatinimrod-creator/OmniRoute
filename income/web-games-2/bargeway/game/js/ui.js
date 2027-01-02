/* Bargeway basin: drawing, input, how-to panels and store covers. Defines window.GAME, the game half
   of the interface that shared/js/shell.js drives (screens, saving, hints, ads live there).
   Depends on BW (engine.js), GAME_LEVELS (levels.js), GAME_DAILIES (dailies.js); SHELL is set by
   shell.js, which loads after this file. */
(function () {
  'use strict';
  var BW = window.BW;
  var DATA = window.GAME_LEVELS;
  var DAY = {
    water: '#2f7f86', waterDeep: '#256a70', quay: '#c9c2b5', quayEdge: '#8f887c', quayLine: 'rgba(90,82,70,0.35)',
    wood: '#a8743f', woodDark: '#6e4a26', woodLight: '#c48d55', gold: '#e0b13a', goldDark: '#8a6516', goldLight: '#f3d27a',
    post: '#4a4038', ferry: '#8f3b2c', ferryCabin: '#efe6d2', pennant: '#b8432f', iron: '#3c3a38', ink: '#f3efe6'
  };
  var NIGHT = {
    water: '#1d4d55', waterDeep: '#173f46', quay: '#8c867b', quayEdge: '#5e584f', quayLine: 'rgba(40,36,30,0.4)',
    wood: '#7e5a35', woodDark: '#4a321b', woodLight: '#93693f', gold: '#c99a2c', goldDark: '#6c4f12', goldLight: '#e2bf62',
    post: '#352e28', ferry: '#6e2e23', ferryCabin: '#cfc6b2', pennant: '#933525', iron: '#2c2a28', ink: '#f3efe6'
  };
  var CARGO = ['#c49a5a', '#9c6b3c', '#d8c39a', '#7f8f6a', '#a35f45'];

  function S() { return window.SHELL; }
  function ease(t) { t = Math.max(0, Math.min(1, t)); return 1 - (1 - t) * (1 - t) * (1 - t); }
  var DR = BW.DR, DC = BW.DC;

  // ---------- board state ----------
  var B = {
    p: null, a: null, moves: 0, view: null, sel: -1, down: null, held: null, cursor: -1, keyboard: false,
    off: {}, slide: null, flash: null, sail: null, gateVal: 0, gateFrom: 0, gateTo: 0, gateT: -1e9, lastDraw: 0
  };
  function pieceAtCell(cell) {
    var g = BW.gridOf(B.p, B.a)[cell];
    return g > 0 && g < 255 ? g - 1 : -1;
  }
  function gateTarget(p, a) {
    if (p.winch < 0) return 1;
    var g = BW.gridOf(p, a)[p.winch];
    return g > 0 && g < 255 ? 1 : 0;
  }
  function updateGate(now) {
    var t = gateTarget(B.p, B.a);
    if (t !== B.gateTo) {
      B.gateFrom = gateValue(now);
      B.gateTo = t;
      B.gateT = now;
      if (t === 1) S().sound('gate');
    }
  }
  function gateValue(now) {
    var e = ease((now - B.gateT) / 450);
    return B.gateFrom + (B.gateTo - B.gateFrom) * e;
  }

  // ---------- layout ----------
  function quayFor(cell) { return Math.round(Math.max(14, Math.min(30, cell * 0.36))); }
  function fitView(cols, rows, roomW, roomH, maxCell) {
    var cell = Math.floor(maxCell);
    while (cell > 10 && (cols * cell + 2 * quayFor(cell) > roomW || rows * cell + 2 * quayFor(cell) > roomH)) cell--;
    var q = quayFor(cell);
    return { cols: cols, rows: rows, cell: cell, q: q, x0: q, y0: q, w: cols * cell + 2 * q, h: rows * cell + 2 * q };
  }
  function cellAt(x, y) {
    var v = B.view;
    var col = Math.floor((x - v.x0) / v.cell), row = Math.floor((y - v.y0) / v.cell);
    if (col < 0 || row < 0 || col >= v.cols || row >= v.rows) return -1;
    return row * v.cols + col;
  }

  // ---------- drawing ----------
  function roundRect(c, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    c.beginPath();
    c.moveTo(x + r, y);
    c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r);
    c.arcTo(x, y, x + w, y, r);
    c.closePath();
  }
  function gateGeom(v, sc) {
    var side = sc.gate[0], lane = sc.gate[1], cs = v.cell;
    var W = v.x0 + v.cols * cs, H = v.y0 + v.rows * cs;
    if (side === 1) return { g: { x: W, y: v.y0 + (lane + 0.5) * cs }, n: { x: 1, y: 0 }, t: { x: 0, y: 1 } };
    if (side === 2) return { g: { x: v.x0 + (lane + 0.5) * cs, y: H }, n: { x: 0, y: 1 }, t: { x: 1, y: 0 } };
    if (side === 3) return { g: { x: v.x0, y: v.y0 + (lane + 0.5) * cs }, n: { x: -1, y: 0 }, t: { x: 0, y: 1 } };
    return { g: { x: v.x0 + (lane + 0.5) * cs, y: v.y0 }, n: { x: 0, y: -1 }, t: { x: 1, y: 0 } };
  }

  function drawQuay(c, v, sc, P) {
    c.fillStyle = P.quay;
    c.fillRect(0, 0, v.w, v.h);
    // stone blocks on the quay
    var r = new BW.Rng('quay' + v.cols + 'x' + v.rows);
    c.strokeStyle = P.quayLine;
    c.lineWidth = 1;
    var bh = Math.max(8, v.q / 2);
    c.beginPath();
    for (var y = 0; y < v.h; y += bh) {
      c.moveTo(0, y + 0.5);
      c.lineTo(v.w, y + 0.5);
      for (var x = (y / bh) % 2 ? -bh : 0; x < v.w; x += bh * (1.6 + r.next() * 0.8)) {
        c.moveTo(x + 0.5, y);
        c.lineTo(x + 0.5, y + bh);
      }
    }
    c.stroke();
    // water
    var wx = v.x0, wy = v.y0, ww = v.cols * v.cell, wh = v.rows * v.cell;
    var gg = gateGeom(v, sc), cs = v.cell;
    c.fillStyle = P.water;
    c.fillRect(wx, wy, ww, wh);
    // the gate channel through the quay
    var a = { x: gg.g.x - gg.t.x * cs / 2, y: gg.g.y - gg.t.y * cs / 2 };
    var bw = gg.t.x ? cs : v.q + 2, bhh = gg.t.y ? cs : v.q + 2;
    var gx = gg.n.x > 0 ? gg.g.x - 1 : gg.n.x < 0 ? gg.g.x - v.q - 1 : a.x;
    var gy = gg.n.y > 0 ? gg.g.y - 1 : gg.n.y < 0 ? gg.g.y - v.q - 1 : a.y;
    c.fillRect(gx, gy, bw, bhh);
    // quay edge shadow inside the basin
    c.strokeStyle = P.quayEdge;
    c.lineWidth = 3;
    c.strokeRect(wx - 1.5, wy - 1.5, ww + 3, wh + 3);
    c.fillStyle = P.water;
    c.fillRect(gx + (gg.t.x ? 1.5 : 0), gy + (gg.t.y ? 1.5 : 0), bw - (gg.t.x ? 3 : 0), bhh - (gg.t.y ? 3 : 0));
    // ripples
    var rr = new BW.Rng('ripples' + v.cols);
    var drift = S() && S().reduced ? 0 : sc.now / 90;
    c.strokeStyle = 'rgba(255,255,255,0.09)';
    c.lineWidth = 1.5;
    c.save();
    c.beginPath();
    c.rect(wx, wy, ww, wh);
    c.clip();
    var count = Math.round(v.cols * v.rows * 1.2);
    for (var i = 0; i < count; i++) {
      var rx = wx + ((rr.next() * ww + drift * (0.5 + rr.next() * 0.5)) % ww);
      var ry = wy + rr.next() * wh;
      var len = cs * (0.25 + rr.next() * 0.3);
      c.beginPath();
      c.moveTo(rx, ry);
      c.quadraticCurveTo(rx + len / 2, ry - 2.5, rx + len, ry);
      c.stroke();
    }
    // cell marks
    c.fillStyle = 'rgba(255,255,255,0.13)';
    for (var gy2 = 1; gy2 < v.rows; gy2++) {
      for (var gx2 = 1; gx2 < v.cols; gx2++) c.fillRect(wx + gx2 * cs - 1.5, wy + gy2 * cs - 1.5, 3, 3);
    }
    c.restore();
  }

  function drawGate(c, v, sc, P) {
    var gg = gateGeom(v, sc), cs = v.cell, val = sc.gateOpen;
    var lw = Math.max(4, cs * 0.12);
    // a faint chevron in the channel
    c.strokeStyle = 'rgba(255,255,255,0.22)';
    c.lineWidth = 2;
    var cx = gg.g.x + gg.n.x * v.q * 0.5, cy = gg.g.y + gg.n.y * v.q * 0.5, s = Math.min(cs * 0.16, v.q * 0.3);
    c.beginPath();
    c.moveTo(cx - gg.n.x * s + gg.t.x * s, cy - gg.n.y * s + gg.t.y * s);
    c.lineTo(cx, cy);
    c.lineTo(cx - gg.n.x * s - gg.t.x * s, cy - gg.n.y * s - gg.t.y * s);
    c.stroke();
    [-1, 1].forEach(function (sg) {
      var h = { x: gg.g.x + gg.t.x * sg * cs / 2, y: gg.g.y + gg.t.y * sg * cs / 2 };
      // closed: pointing to the middle, slightly into the basin; open: folded out along the channel
      var cl = Math.atan2(-gg.t.y * sg * 0.5 - gg.n.y * 0.12, -gg.t.x * sg * 0.5 - gg.n.x * 0.12);
      var op = Math.atan2(gg.n.y, gg.n.x);
      var d = op - cl;
      while (d > Math.PI) d -= 2 * Math.PI;
      while (d < -Math.PI) d += 2 * Math.PI;
      var ang = cl + d * val, len = cs * 0.5;
      var e = { x: h.x + Math.cos(ang) * len, y: h.y + Math.sin(ang) * len };
      c.lineCap = 'round';
      c.strokeStyle = '#2b1d10';
      c.lineWidth = lw + 3;
      c.beginPath(); c.moveTo(h.x, h.y); c.lineTo(e.x, e.y); c.stroke();
      c.strokeStyle = P.woodDark;
      c.lineWidth = lw;
      c.beginPath(); c.moveTo(h.x, h.y); c.lineTo(e.x, e.y); c.stroke();
      c.fillStyle = P.iron;
      c.beginPath(); c.arc(h.x, h.y, lw * 0.6, 0, Math.PI * 2); c.fill();
    });
    if (sc.barred && val < 1) {
      c.globalAlpha = 1 - val;
      var bx = gg.g.x + gg.n.x * v.q * 0.6, by = gg.g.y + gg.n.y * v.q * 0.6;
      c.strokeStyle = P.iron;
      c.lineWidth = Math.max(3, lw * 0.7);
      c.beginPath();
      c.moveTo(bx - gg.t.x * cs * 0.55, by - gg.t.y * cs * 0.55);
      c.lineTo(bx + gg.t.x * cs * 0.55, by + gg.t.y * cs * 0.55);
      c.stroke();
      c.globalAlpha = 1;
    }
  }

  function drawWinch(c, v, sc, P) {
    if (sc.winch < 0) return;
    var cs = v.cell, r0 = (sc.winch / v.cols) | 0, c0 = sc.winch % v.cols;
    var x = v.x0 + c0 * cs, y = v.y0 + r0 * cs;
    c.fillStyle = 'rgba(201,194,181,0.35)';
    roundRect(c, x + 3, y + 3, cs - 6, cs - 6, cs * 0.12);
    c.fill();
    c.strokeStyle = P.quay;
    c.setLineDash([5, 4]);
    c.lineWidth = 2;
    c.stroke();
    c.setLineDash([]);
    var R = cs * 0.3, ang = sc.gateOpen * Math.PI * 1.5;
    c.save();
    c.translate(x + cs / 2, y + cs / 2);
    c.rotate(ang);
    c.strokeStyle = P.iron;
    c.lineWidth = Math.max(2.5, cs * 0.06);
    c.beginPath();
    c.arc(0, 0, R, 0, Math.PI * 2);
    for (var k = 0; k < 6; k++) {
      var a = (k / 6) * Math.PI * 2;
      c.moveTo(0, 0);
      c.lineTo(Math.cos(a) * R * 1.25, Math.sin(a) * R * 1.25);
    }
    c.stroke();
    c.fillStyle = P.iron;
    c.beginPath();
    c.arc(0, 0, R * 0.22, 0, Math.PI * 2);
    c.fill();
    c.restore();
  }

  function drawPosts(c, v, sc, P) {
    var cs = v.cell;
    (sc.posts || []).forEach(function (cell) {
      var x = v.x0 + ((cell % v.cols) + 0.5) * cs, y = v.y0 + (((cell / v.cols) | 0) + 0.5) * cs;
      var R = cs * 0.27;
      c.fillStyle = 'rgba(0,0,0,0.25)';
      c.beginPath(); c.arc(x + 2, y + 3, R, 0, Math.PI * 2); c.fill();
      c.fillStyle = P.post;
      c.beginPath(); c.arc(x, y, R, 0, Math.PI * 2); c.fill();
      c.strokeStyle = '#2a231e';
      c.lineWidth = 2;
      c.stroke();
      c.strokeStyle = 'rgba(255,255,255,0.18)';
      c.beginPath(); c.arc(x, y, R * 0.6, 0, Math.PI * 2); c.stroke();
      // rope ring
      c.strokeStyle = '#c7b48a';
      c.lineWidth = Math.max(2, cs * 0.05);
      c.beginPath(); c.arc(x, y, R * 1.1, 0.3, Math.PI * 1.6); c.stroke();
    });
  }

  function piecePos(v, sc, i) {
    var a = sc.pos[i], cs = v.cell;
    var o = sc.off && sc.off[i];
    return { x: v.x0 + (a % v.cols) * cs + (o ? o.x : 0), y: v.y0 + ((a / v.cols) | 0) * cs + (o ? o.y : 0) };
  }

  function drawPiece(c, v, sc, i, P) {
    var pc = sc.pieces[i], type = pc[0], len = pc[1], horiz = !!pc[2], cs = v.cell;
    var pos = piecePos(v, sc, i);
    var w = horiz || type === 'f' ? len * cs : cs, h = horiz || type === 'f' ? cs : len * cs;
    if (type === 'f') { w = cs; h = cs; }
    var ins = Math.max(3, cs * 0.08);
    var x = pos.x + ins, y = pos.y + ins, ww = w - 2 * ins, hh = h - 2 * ins;
    var alpha = 1;
    if (i === 0 && sc.sail) {
      var e = sc.sail;
      var gg = gateGeom(v, sc), dist = (len + 1.2) * cs * e;
      x += gg.n.x * dist;
      y += gg.n.y * dist;
      alpha = e > 0.6 ? 1 - (e - 0.6) / 0.4 : 1;
    }
    c.save();
    c.globalAlpha = alpha;
    // shadow
    c.fillStyle = 'rgba(0,0,0,0.22)';
    roundRect(c, x + 2, y + 3, ww, hh, Math.min(ww, hh) * 0.45);
    c.fill();
    var main = type === 'g' ? P.gold : type === 'f' ? P.ferry : P.wood;
    var dark = type === 'g' ? P.goldDark : type === 'f' ? '#4a1d15' : P.woodDark;
    var light = type === 'g' ? P.goldLight : type === 'f' ? '#b65a48' : P.woodLight;
    var grad = horiz ? c.createLinearGradient(0, y, 0, y + hh) : c.createLinearGradient(x, 0, x + ww, 0);
    grad.addColorStop(0, light);
    grad.addColorStop(0.5, main);
    grad.addColorStop(1, dark);
    c.fillStyle = grad;
    roundRect(c, x, y, ww, hh, Math.min(ww, hh) * 0.45);
    c.fill();
    c.strokeStyle = '#24170c';
    c.lineWidth = 2;
    c.stroke();
    if (type === 'f') {
      c.fillStyle = P.ferryCabin;
      roundRect(c, x + ww * 0.26, y + hh * 0.26, ww * 0.48, hh * 0.48, ww * 0.08);
      c.fill();
      c.strokeStyle = '#4a1d15';
      c.lineWidth = 1.5;
      c.stroke();
      c.fillStyle = '#5b7f8c';
      c.fillRect(x + ww * 0.34, y + hh * 0.36, ww * 0.32, hh * 0.1);
    } else {
      // planks along the hull
      c.strokeStyle = 'rgba(40,25,10,0.35)';
      c.lineWidth = 1;
      c.beginPath();
      for (var k = 1; k < 3; k++) {
        if (horiz) { c.moveTo(x + hh * 0.4, y + (hh * k) / 3); c.lineTo(x + ww - hh * 0.4, y + (hh * k) / 3); }
        else { c.moveTo(x + (ww * k) / 3, y + ww * 0.4); c.lineTo(x + (ww * k) / 3, y + hh - ww * 0.4); }
      }
      c.stroke();
      if (type === 'g') pennant(c, v, sc, x, y, ww, hh, horiz, P);
      else cargo(c, x, y, ww, hh, horiz, len, i, cs);
    }
    if (sc.sel === i || (sc.flash === i)) {
      c.strokeStyle = sc.sel === i ? '#fff4dc' : P.goldLight;
      c.lineWidth = 3;
      roundRect(c, x - 3, y - 3, ww + 6, hh + 6, Math.min(ww, hh) * 0.5);
      c.stroke();
    }
    c.restore();
  }

  function cargo(c, x, y, ww, hh, horiz, len, i, cs) {
    var r = new BW.Rng('cargo' + i + ':' + len);
    var kind = r.int(3);
    for (var k = 0; k < len; k++) {
      var cx = horiz ? x + (k + 0.5) * (ww / len) : x + ww / 2;
      var cy = horiz ? y + hh / 2 : y + (k + 0.5) * (hh / len);
      var s = cs * 0.24;
      c.fillStyle = CARGO[r.int(CARGO.length)];
      c.strokeStyle = 'rgba(30,18,8,0.75)';
      c.lineWidth = 1.5;
      if (kind === 0) {
        c.fillRect(cx - s, cy - s, 2 * s, 2 * s);
        c.strokeRect(cx - s, cy - s, 2 * s, 2 * s);
        c.beginPath();
        c.moveTo(cx - s, cy - s); c.lineTo(cx + s, cy + s);
        c.moveTo(cx + s, cy - s); c.lineTo(cx - s, cy + s);
        c.stroke();
      } else if (kind === 1) {
        c.beginPath();
        c.arc(cx, cy, s * 0.95, 0, Math.PI * 2);
        c.fill();
        c.stroke();
        c.beginPath();
        c.arc(cx, cy, s * 0.55, 0, Math.PI * 2);
        c.stroke();
      } else {
        c.beginPath();
        c.ellipse(cx, cy, s * 1.05, s * 0.8, horiz ? 0 : Math.PI / 2, 0, Math.PI * 2);
        c.fill();
        c.stroke();
        c.beginPath();
        c.moveTo(cx - s * 0.2, cy - s * 0.6);
        c.lineTo(cx + s * 0.1, cy + s * 0.6);
        c.stroke();
      }
    }
  }

  // The gold barge's pennant: a mast near the bow (the end that faces the gate), a red flag.
  function pennant(c, v, sc, x, y, ww, hh, horiz, P) {
    var side = sc.gate[0];
    var mx, my, back;
    if (horiz) { my = y + hh / 2; mx = side === 1 ? x + ww * 0.7 : x + ww * 0.3; back = side === 1 ? -1 : 1; }
    else { mx = x + ww / 2; my = side === 2 ? y + hh * 0.7 : y + hh * 0.3; back = side === 2 ? -1 : 1; }
    var s = Math.min(ww, hh);
    var wave = S() && !S().reduced ? Math.sin(sc.now / 260) * s * 0.06 : 0;
    c.fillStyle = P.pennant;
    c.strokeStyle = '#3a120b';
    c.lineWidth = 1.5;
    c.beginPath();
    if (horiz) {
      c.moveTo(mx, my - s * 0.08);
      c.lineTo(mx + back * s * 0.9, my - s * 0.05 + wave);
      c.lineTo(mx, my + s * 0.3);
    } else {
      c.moveTo(mx - s * 0.08, my);
      c.lineTo(mx - s * 0.05 + wave, my + back * s * 0.9);
      c.lineTo(mx + s * 0.3, my);
    }
    c.closePath();
    c.fill();
    c.stroke();
    c.fillStyle = '#3a2a12';
    c.beginPath();
    c.arc(mx, my, s * 0.11, 0, Math.PI * 2);
    c.fill();
  }

  function drawNight(c, v, sc) {
    c.fillStyle = 'rgba(6,12,30,0.38)';
    c.fillRect(0, 0, v.w, v.h);
    var lamps = [[v.q / 2, v.q / 2], [v.w - v.q / 2, v.q / 2], [v.q / 2, v.h - v.q / 2], [v.w - v.q / 2, v.h - v.q / 2]];
    var gg = gateGeom(v, sc);
    lamps.push([gg.g.x + gg.n.x * v.q * 0.5 + gg.t.x * v.cell * 0.9, gg.g.y + gg.n.y * v.q * 0.5 + gg.t.y * v.cell * 0.9]);
    c.save();
    c.globalCompositeOperation = 'lighter';
    lamps.forEach(function (L) {
      var R = v.cell * 2.2;
      var g = c.createRadialGradient(L[0], L[1], 2, L[0], L[1], R);
      g.addColorStop(0, 'rgba(255,190,90,0.35)');
      g.addColorStop(1, 'rgba(255,190,90,0)');
      c.fillStyle = g;
      c.fillRect(L[0] - R, L[1] - R, 2 * R, 2 * R);
    });
    c.restore();
    lamps.forEach(function (L) {
      c.fillStyle = '#ffd98a';
      c.beginPath();
      c.arc(L[0], L[1], Math.max(3, v.q * 0.18), 0, Math.PI * 2);
      c.fill();
      c.strokeStyle = '#3a2f22';
      c.lineWidth = 1.5;
      c.stroke();
    });
  }

  function drawScene(c, v, sc) {
    var P = sc.night ? NIGHT : DAY;
    drawQuay(c, v, sc, P);
    drawWinch(c, v, sc, P);
    drawPosts(c, v, sc, P);
    var top = sc.top === undefined ? -1 : sc.top;
    for (var i = sc.pieces.length - 1; i >= 0; i--) if (i !== top) drawPiece(c, v, sc, i, P);
    if (top >= 0) drawPiece(c, v, sc, top, P);
    drawGate(c, v, sc, P);
    if (sc.night) drawNight(c, v, sc);
  }

  function liveScene(now) {
    var p = B.p, off = {}, k;
    for (k in B.off) off[k] = { x: B.off[k].x, y: B.off[k].y };
    var top = -1;
    if (B.slide) {
      var e = (now - B.slide.t) / B.slide.dur;
      if (e < 1) {
        var f = 1 - ease(e);
        var o = off[B.slide.piece] || { x: 0, y: 0 };
        off[B.slide.piece] = { x: o.x + B.slide.fx * f, y: o.y + B.slide.fy * f };
        top = B.slide.piece;
      }
    }
    if (B.down && B.down.piece >= 0) top = B.down.piece;
    var sail = 0;
    if (B.sail) sail = S().reduced ? 1 : ease((now - B.sail.t) / 1000);
    return {
      cols: p.n, rows: p.n, gate: p.gate, winch: p.winch, posts: p.posts, pieces: p.pieces, pos: B.a, off: off, top: top,
      gateOpen: gateValue(now), barred: p.winch >= 0, sel: B.held ? B.held.piece : B.sel,
      flash: B.flash && now < B.flash.until ? B.flash.piece : -1, sail: B.sail ? Math.max(0, sail) : 0,
      night: p.ch === 5, now: now
    };
  }

  function draw(c, now) {
    B.lastDraw = now;
    var v = B.view;
    drawScene(c, v, liveScene(now));
    if (B.keyboard && B.cursor >= 0 && !B.sail) {
      var cs = v.cell, x = v.x0 + (B.cursor % v.cols) * cs, y = v.y0 + ((B.cursor / v.cols) | 0) * cs;
      c.strokeStyle = '#fff4dc';
      c.lineWidth = 2.5;
      c.setLineDash(B.held ? [] : [6, 4]);
      c.strokeRect(x + 2, y + 2, cs - 4, cs - 4);
      c.setLineDash([]);
    }
  }

  // ---------- moves ----------
  function snapshot() { return { a: B.a.slice(), m: B.moves }; }
  function pxOf(i, anchors) {
    var v = B.view, a = anchors[i];
    return { x: (a % v.cols) * v.cell, y: ((a / v.cols) | 0) * v.cell };
  }
  // Apply a move with a slide animation; extraX/Y: where the piece is drawn now, relative to its old cell.
  function applyRaw(mv, extraX, extraY) {
    var now = S().now(), old = pxOf(mv[0], B.a);
    B.a = BW.applyMove(B.p, B.a, mv);
    B.moves++;
    var nw = pxOf(mv[0], B.a);
    B.off = {};
    B.slide = { piece: mv[0], fx: old.x + (extraX || 0) - nw.x, fy: old.y + (extraY || 0) - nw.y, t: now, dur: Math.min(260, 90 + 45 * mv[2]) };
    S().sound('slide');
    updateGate(now);
    if (BW.isGoal(B.p, B.a)) B.sail = { t: now + 220 };
  }
  function doMove(mv, ex, ey) {
    var before = snapshot();
    applyRaw(mv, ex, ey);
    B.sel = -1;
    S().commit(before);
  }
  function moveToward(i, cell) {
    var p = B.p, n = p.n, a = B.a[i], pc = p.pieces[i], L = pc[1];
    var pr = (a / n) | 0, pcol = a % n, r = (cell / n) | 0, col = cell % n, mv = null;
    if (pc[0] === 'f') {
      if (r === pr && col !== pcol) mv = [i, col > pcol ? 1 : 3, Math.abs(col - pcol)];
      else if (col === pcol && r !== pr) mv = [i, r > pr ? 2 : 0, Math.abs(r - pr)];
    } else if (pc[2]) {
      if (r === pr && col > pcol + L - 1) mv = [i, 1, col - (pcol + L - 1)];
      else if (r === pr && col < pcol) mv = [i, 3, pcol - col];
    } else {
      if (col === pcol && r > pr + L - 1) mv = [i, 2, r - (pr + L - 1)];
      else if (col === pcol && r < pr) mv = [i, 0, pr - r];
    }
    return mv && BW.legalMove(p, B.a, mv) ? mv : null;
  }
  function putDown() {
    var h = B.held;
    B.held = null;
    B.sel = -1;
    if (h && h.dist > 0) S().commit(h.before);
  }
  function heldStep(d) {
    var h = B.held, i = h.piece, now = S().now();
    if (BW.canSlide(B.p, B.a, i, d) < 1) { S().sound('blocked'); return; }
    var back = h.dist > 0 && d === ((h.dir + 2) & 3);
    if (!back && h.dist > 0 && d !== h.dir) {
      // a new direction is a new move
      S().commit(h.before);
      h.before = snapshot();
      h.dist = 0;
    }
    var old = pxOf(i, B.a);
    B.a = BW.applyMove(B.p, B.a, [i, d, 1]);
    var nw = pxOf(i, B.a);
    B.slide = { piece: i, fx: old.x - nw.x, fy: old.y - nw.y, t: now, dur: 110 };
    B.cursor += DR[d] * B.p.n + DC[d];
    if (back) {
      h.dist--;
      if (h.dist === 0) { B.moves--; h.dir = -1; }
    } else {
      if (h.dist === 0) B.moves++;
      h.dist++;
      h.dir = d;
    }
    S().sound('slide');
    updateGate(now);
    if (BW.isGoal(B.p, B.a)) { B.sail = { t: now + 220 }; putDown(); }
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
    var L = { id: 'daily-' + date, n: e[0], gate: e[1], winch: e[2], posts: e[3], pieces: e[4], start: e[5], par: e[6], sol: e[7], ch: -1 };
    var s = L.start.slice();
    for (var k = 0; k < L.sol.length; k++) {
      if (!BW.legalMove(L, s, L.sol[k])) return null;
      s = BW.applyMove(L, s, L.sol[k]);
    }
    return L.sol.length === L.par && BW.isGoal(L, s) && !BW.isGoal(L, L.start) ? L : null;
  }
  function validAnchors(L, a) {
    if (!a || a.length !== L.pieces.length) return false;
    var n = L.n, used = {};
    (L.posts || []).forEach(function (c) { used[c] = true; });
    for (var i = 0; i < a.length; i++) {
      var pc = L.pieces[i], r = (a[i] / n) | 0, c = a[i] % n, s0 = L.start[i];
      if (!(a[i] >= 0 && a[i] < n * n)) return false;
      if (pc[0] !== 'f' && (pc[2] ? r !== ((s0 / n) | 0) : c !== s0 % n)) return false;
      if (pc[0] !== 'f' && (pc[2] ? c + pc[1] > n : r + pc[1] > n)) return false;
      var cells = BW.pieceCells(L, i, a[i]);
      for (var k = 0; k < cells.length; k++) { if (used[cells[k]]) return false; used[cells[k]] = true; }
    }
    return true;
  }

  // ---------- how to play: three small animated basins ----------
  var HOW = [
    { L: { n: 4, gate: [1, 1], winch: -1, posts: [], pieces: [['g', 2, 1], ['b', 2, 0], ['b', 2, 1]], start: [4, 2, 12] }, moves: [[1, 2, 2], [0, 1, 2]] },
    { L: { n: 4, gate: [1, 2], winch: -1, posts: [15], pieces: [['g', 2, 1], ['f', 1, 0], ['b', 3, 1]], start: [8, 10, 0] }, moves: [[1, 0, 1], [0, 1, 2]] },
    { L: { n: 4, gate: [1, 1], winch: 13, posts: [8], pieces: [['g', 2, 1], ['f', 1, 0]], start: [4, 15] }, moves: [[1, 3, 2], [0, 1, 2]] }
  ];
  var HOW_TEXT = [
    'Slide a barge along its length. It stops at the first thing in its way. One move = one piece slid any distance in one direction.',
    'Ferries are small and slide up, down, left or right. Clear a path and sail the gold barge out through the lock gate.',
    'A barred gate opens only while a boat stands on the winch square. Each level shows your moves and the fewest possible.'
  ];
  var HOW_LEAD = 900, HOW_STEP = 1100, HOW_SAIL = 1300, HOW_HOLD = 900;
  function howFrame(c, w, h, step, t) {
    var H = HOW[step], L = H.L, n = H.moves.length;
    var period = HOW_LEAD + n * HOW_STEP + HOW_SAIL + HOW_HOLD;
    var tt = t >= 1e8 ? period - 1 : t % period;
    var v = fitView(L.n, L.n, w, h, 80);
    var a = L.start.slice(), off = {}, top = -1, gate = gateTarget(L, a), gateAt = -1e9, gateFrom = gate;
    for (var k = 0; k < n; k++) {
      var at = HOW_LEAD + k * HOW_STEP;
      if (tt < at) break;
      var mv = H.moves[k], i = mv[0];
      var old = { x: (a[i] % L.n) * v.cell, y: ((a[i] / L.n) | 0) * v.cell };
      a = BW.applyMove(L, a, mv);
      var e = (tt - at) / 380;
      if (e < 1) {
        var nw = { x: (a[i] % L.n) * v.cell, y: ((a[i] / L.n) | 0) * v.cell };
        off[i] = { x: (old.x - nw.x) * (1 - ease(e)), y: (old.y - nw.y) * (1 - ease(e)) };
        top = i;
      }
      var g2 = gateTarget(L, a);
      if (g2 !== gate) { gateFrom = gate; gate = g2; gateAt = at + 200; }
    }
    var gv = gateFrom + (gate - gateFrom) * ease((tt - gateAt) / 450);
    var sailStart = HOW_LEAD + n * HOW_STEP;
    var sail = tt > sailStart ? ease((tt - sailStart) / 1000) : 0;
    var ox = Math.round((w - v.w) / 2), oy = Math.round((h - v.h) / 2);
    c.save();
    c.translate(ox, oy);
    drawScene(c, v, { cols: L.n, rows: L.n, gate: L.gate, winch: L.winch, posts: L.posts, pieces: L.pieces, pos: a, off: off,
      top: top, gateOpen: gv, barred: L.winch >= 0, sel: -1, flash: -1, sail: sail, night: false, now: tt });
    // the finger: a ring on the piece about to move
    for (k = 0; k < n; k++) {
      var d = HOW_LEAD + k * HOW_STEP - tt;
      if (d > 0 && d < 450) {
        var pa = k === 0 ? L.start : null;
        var b = L.start.slice();
        for (var j = 0; j < k; j++) b = BW.applyMove(L, b, H.moves[j]);
        pa = b[H.moves[k][0]];
        var px = v.x0 + (pa % L.n + 0.5) * v.cell, py = v.y0 + (((pa / L.n) | 0) + 0.5) * v.cell;
        c.strokeStyle = '#fff4dc';
        c.globalAlpha = 1 - d / 450;
        c.lineWidth = 3;
        c.beginPath();
        c.arc(px, py, v.cell * 0.34, 0, Math.PI * 2);
        c.stroke();
        c.globalAlpha = 1;
      }
    }
    c.restore();
  }

  // ---------- store covers (a basin drawn only for the covers, never a shipped level) ----------
  var COVER = {
    cols: 6, rows: 4, gate: [1, 1], winch: -1, posts: [5, 23],
    pieces: [['g', 2, 1], ['b', 3, 1], ['b', 2, 0], ['b', 2, 0], ['b', 2, 1], ['f', 1, 0], ['b', 2, 0]],
    pos: [10, 1, 6, 15, 18, 13, 17]
  };
  function drawCover(c, w, h) {
    var bg = c.createLinearGradient(0, 0, w, h);
    bg.addColorStop(0, '#173438');
    bg.addColorStop(1, '#245a60');
    c.fillStyle = bg;
    c.fillRect(0, 0, w, h);
    var land = w / h > 1.2, square = !land && w / h > 0.85;
    var m = Math.round(Math.min(w, h) * 0.08);
    var area = land ? { x: w * 0.45, y: m, w: w * 0.55 - m, h: h - 2 * m }
      : square ? { x: m, y: h * 0.36, w: w - 2 * m, h: h * 0.64 - m } : { x: m, y: h * 0.34, w: w - 2 * m, h: h * 0.66 - m };
    // The basin plus the canal beyond its east gate, where the gold barge is sailing out.
    var EXT = 1.6;
    var fv = fitView(COVER.cols + EXT, COVER.rows, area.w, area.h, 400);
    var v = fitView(COVER.cols, COVER.rows, 1e6, 1e6, fv.cell);
    var ext = Math.round(EXT * v.cell), cw = v.w + ext;
    var bx = Math.round(area.x + (area.w - cw) / 2), by = Math.round(area.y + (area.h - v.h) / 2);
    var lane = { y: v.y0 + COVER.gate[1] * v.cell, h: v.cell };
    var canal = { x: v.w - v.q, y: lane.y - v.q, w: ext + v.q, h: lane.h + 2 * v.q };
    c.save();
    c.translate(bx, by);
    c.shadowColor = 'rgba(0,0,0,0.45)';
    c.shadowBlur = Math.max(6, v.cell * 0.4);
    c.fillStyle = DAY.quay;
    c.fillRect(0, 0, v.w, v.h);
    c.fillRect(canal.x, canal.y, canal.w, canal.h);
    c.shadowBlur = 0;
    // canal walls and water
    c.strokeStyle = DAY.quayLine;
    c.lineWidth = 1;
    var bh = Math.max(8, v.q / 2);
    c.beginPath();
    for (var yy = canal.y; yy < canal.y + canal.h; yy += bh) {
      c.moveTo(canal.x, yy + 0.5);
      c.lineTo(canal.x + canal.w, yy + 0.5);
      for (var xx = canal.x + ((yy - canal.y) / bh % 2 ? bh * 0.8 : 0); xx < canal.x + canal.w; xx += bh * 1.9) {
        c.moveTo(xx + 0.5, yy);
        c.lineTo(xx + 0.5, Math.min(yy + bh, canal.y + canal.h));
      }
    }
    c.stroke();
    c.fillStyle = DAY.water;
    c.fillRect(v.w - 2, lane.y, ext + 2, lane.h);
    c.strokeStyle = DAY.quayEdge;
    c.lineWidth = 3;
    c.beginPath();
    c.moveTo(v.w, lane.y - 1.5); c.lineTo(cw, lane.y - 1.5);
    c.moveTo(v.w, lane.y + lane.h + 1.5); c.lineTo(cw, lane.y + lane.h + 1.5);
    c.stroke();
    c.beginPath();
    c.rect(0, 0, v.w, v.h);
    c.rect(v.w, lane.y, ext, lane.h);
    c.clip();
    drawScene(c, v, { cols: COVER.cols, rows: COVER.rows, gate: COVER.gate, winch: -1, posts: COVER.posts, pieces: COVER.pieces,
      pos: COVER.pos, off: { 0: { x: v.cell * 1.3, y: 0 } }, top: 0, gateOpen: 1, barred: false, sel: -1, flash: -1, sail: 0,
      night: false, now: 0 });
    // a wake behind the barge
    c.strokeStyle = 'rgba(255,255,255,0.28)';
    c.lineWidth = Math.max(1.5, v.cell * 0.035);
    for (var wk = 0; wk < 3; wk++) {
      var wx0 = v.x0 + (4.5 - wk * 0.5) * v.cell, wy = lane.y + lane.h * (0.22 + wk * 0.28);
      c.beginPath();
      c.moveTo(wx0, wy);
      c.quadraticCurveTo(wx0 + v.cell * 0.35, wy - v.cell * 0.06, wx0 + v.cell * 0.7, wy);
      c.stroke();
    }
    c.restore();
    var tArea = land ? { x: m, y: m, w: w * 0.42 - m, h: h - 2 * m } : { x: m, y: m, w: w - 2 * m, h: (square ? h * 0.33 : h * 0.31) - m };
    var fs = Math.floor(Math.min(tArea.h * 0.6, tArea.w / 4.6));
    var font = function (s) { return '900 ' + s + 'px "Inter Display", Inter, Arial, sans-serif'; };
    c.font = font(fs);
    var tw = c.measureText('Bargeway').width;
    if (tw > tArea.w) { fs = Math.floor(fs * tArea.w / tw); c.font = font(fs); tw = c.measureText('Bargeway').width; }
    c.textBaseline = 'alphabetic';
    c.textAlign = 'left';
    var tx = land ? tArea.x : Math.round((w - tw) / 2);
    var ty = Math.round(tArea.y + tArea.h / 2 + fs * 0.32);
    c.fillStyle = DAY.ink;
    c.shadowColor = 'rgba(0,0,0,0.5)';
    c.shadowBlur = fs * 0.1;
    c.fillText('Bargeway', tx, ty);
    c.shadowBlur = 0;
    // a gold wake under the title
    var uy = ty + fs * 0.22, lw = Math.max(3, fs * 0.07);
    c.strokeStyle = DAY.gold;
    c.lineWidth = lw;
    c.lineCap = 'round';
    c.beginPath();
    c.moveTo(tx, uy);
    for (var k = 1; k <= 8; k++) c.lineTo(tx + (tw * 0.62 * k) / 8, uy + (k % 2 ? -lw * 0.6 : lw * 0.6));
    c.stroke();
  }

  // ---------- the interface the shell drives ----------
  function chapterInfo(ci) {
    var ch = DATA.chapters[ci], dims = {}, f = { posts: 0, ferry: 0, winch: 0, long: 0 }, lo = 1e9, hi = 0;
    for (var id = ch.first; id < ch.first + ch.count; id++) {
      var p = DATA.levels[id - 1];
      dims[p.n + ' x ' + p.n] = true;
      if (p.posts.length) f.posts = 1;
      if (p.winch >= 0) f.winch = 1;
      p.pieces.forEach(function (pc) { if (pc[0] === 'f') f.ferry = 1; if (pc[1] === 3) f.long = 1; });
      lo = Math.min(lo, p.par);
      hi = Math.max(hi, p.par);
    }
    var parts = [];
    if (f.long) parts.push('long barges');
    if (f.posts) parts.push('mooring posts');
    if (f.ferry) parts.push('ferries');
    if (f.winch) parts.push('a winch');
    var txt = Object.keys(dims).join(' and ') + ' basins' + (parts.length ? ' with ' + parts.join(', ') : '');
    return txt + (ci === 5 ? ', at night' : '') + '. Fewest moves ' + lo + ' to ' + hi + '.';
  }

  window.GAME = {
    id: 'bargeway',
    title: 'Bargeway',
    levels: DATA,
    fonts: ['900 40px "Inter Display"', '400 16px Inter', '600 16px Inter'],
    makingText: "Making today's basin.",
    cardDelay: 1400,
    restartDialog: { title: 'Start this basin again?', text: 'Every boat goes back to where it began. Undo brings it back.', ok: 'Start again' },
    tips: {
      1: 'Drag the gold barge to the open gate.',
      2: 'Drag a barge along its length to clear the way.',
      3: 'Or tap a boat, then tap the water where it should go.',
      4: 'The fewest moves is shown at the top. Undo is free.'
    },
    begin: function (p, saved) {
      B.p = p;
      var ok = saved && validAnchors(p, saved.a) && !BW.isGoal(p, saved.a);
      B.a = ok ? saved.a.slice() : p.start.slice();
      B.moves = ok && saved.m > 0 ? saved.m | 0 : 0;
      B.sel = -1;
      B.down = null;
      B.held = null;
      B.cursor = -1;
      B.keyboard = false;
      B.off = {};
      B.slide = null;
      B.flash = null;
      B.sail = null;
      B.gateTo = B.gateFrom = gateTarget(p, B.a);
      B.gateT = -1e9;
    },
    subtitle: function (p, chName) { return (chName ? chName + ' · ' : '') + p.n + ' x ' + p.n; },
    chapterInfo: chapterInfo,
    dailyInfo: function (date) {
      var s = BW.DAILY[BW.weekday(date)];
      var extra = s.winch ? ' with a winch' : s.ferries[1] ? ' with a ferry' : '';
      return s.n + ' x ' + s.n + ' basin' + extra + ', fewest moves ' + s.par[0] + ' to ' + s.par[1] + '.';
    },
    dailyFromTable: dailyFromTable,
    dailyMake: function (date) { var L = BW.daily(date); L.ch = -1; return L; },
    dailyTableInfo: function () { var T = window.GAME_DAILIES || {}; return { start: T.start || '', days: (T.days || []).length }; },
    boardData: function () { return { a: B.a.slice(), m: B.moves }; },
    snapshot: snapshot,
    restore: function (s) {
      B.a = s.a.slice();
      B.moves = s.m;
      B.held = null;
      B.sel = -1;
      B.off = {};
      B.slide = null;
      B.sail = null;
      updateGate(S().now());
    },
    reset: function () {
      B.a = B.p.start.slice();
      B.moves = 0;
      B.held = null;
      B.sel = -1;
      B.off = {};
      B.slide = null;
      B.sail = null;
      updateGate(S().now());
    },
    isSolved: function () { return BW.isGoal(B.p, B.a); },
    hint: function () {
      if (B.held) putDown();
      var mv = BW.nextMove(B.p, B.a);
      if (!mv) return false;
      applyRaw(mv, 0, 0);
      B.sel = -1;
      B.flash = { piece: mv[0], until: S().now() + 900 };
      return true;
    },
    layout: function (roomW, roomH) {
      var n = B.p.n;
      B.view = fitView(n, n, roomW, roomH, Math.min(104, Math.floor(700 / n)));
      return { w: B.view.w, h: B.view.h };
    },
    draw: draw,
    animating: function (now) {
      if (B.down) return true;
      if (B.slide && now - B.slide.t < B.slide.dur + 30) return true;
      if (now - B.gateT < 500) return true;
      if (B.sail) return now - B.sail.t < 1100;
      if (B.flash && now < B.flash.until + 50) return true;
      // slow ripples and the pennant: about 15 frames a second
      return !S().reduced && now - B.lastDraw > 66;
    },
    pointerDown: function (x, y, e) {
      if (e.button !== 0) return false;
      var cell = cellAt(x, y);
      if (cell < 0) return false;
      if (B.held) putDown();
      B.keyboard = false;
      B.slide = null;
      var piece = pieceAtCell(cell);
      var lim = null;
      if (piece >= 0) lim = [0, 1, 2, 3].map(function (d) { return BW.canSlide(B.p, B.a, piece, d); });
      B.down = { x: x, y: y, cell: cell, piece: piece, lim: lim, axis: null, off: 0, moved: false };
      return true;
    },
    pointerMove: function (x, y) {
      var d = B.down;
      if (!d) return;
      var dx = x - d.x, dy = y - d.y;
      if (!d.moved && Math.abs(dx) + Math.abs(dy) > 8) d.moved = true;
      if (d.piece < 0 || !d.moved) return;
      var pc = B.p.pieces[d.piece];
      if (!d.axis) d.axis = pc[0] === 'f' ? (Math.abs(dx) > Math.abs(dy) ? 'h' : 'v') : pc[2] ? 'h' : 'v';
      var cs = B.view.cell, raw = d.axis === 'h' ? dx : dy;
      var pos = d.axis === 'h' ? d.lim[1] : d.lim[2], neg = d.axis === 'h' ? d.lim[3] : d.lim[0];
      d.off = Math.max(-neg * cs, Math.min(pos * cs, raw));
      B.off = {};
      B.off[d.piece] = d.axis === 'h' ? { x: d.off, y: 0 } : { x: 0, y: d.off };
    },
    pointerUp: function (x, y, e, cancelled) {
      var d = B.down;
      B.down = null;
      if (!d) return;
      if (cancelled) { B.off = {}; return; }
      if (d.moved) {
        if (d.piece < 0 || !d.axis) { B.off = {}; return; }
        var cs = B.view.cell, k = Math.round(d.off / cs);
        var ex = d.axis === 'h' ? d.off - k * cs : 0, ey = d.axis === 'v' ? d.off - k * cs : 0;
        if (k !== 0) {
          var dir = d.axis === 'h' ? (k > 0 ? 1 : 3) : (k > 0 ? 2 : 0);
          doMove([d.piece, dir, Math.abs(k)], ex, ey);
        } else {
          B.off = {};
          B.slide = { piece: d.piece, fx: ex, fy: ey, t: S().now(), dur: 90 };
        }
        return;
      }
      // a tap: pick a boat, or send the picked boat to this water cell
      if (d.piece >= 0) {
        B.sel = B.sel === d.piece ? -1 : d.piece;
        S().sound('pick');
        return;
      }
      if (B.sel >= 0) {
        var mv = moveToward(B.sel, d.cell);
        if (mv) doMove(mv, 0, 0);
        else S().sound('blocked');
      }
    },
    cancelInput: function () {
      B.down = null;
      B.off = {};
      if (B.held) putDown();
    },
    key: function (k, e) {
      var dirs = { ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3 };
      var n = B.p.n;
      if (k in dirs) {
        if (!B.keyboard || B.cursor < 0) {
          B.keyboard = true;
          if (B.cursor < 0) B.cursor = B.a[0];
          return true;
        }
        if (B.held) { heldStep(dirs[k]); return true; }
        var r = (B.cursor / n) | 0, c = B.cursor % n, d = dirs[k];
        r = Math.max(0, Math.min(n - 1, r + DR[d]));
        c = Math.max(0, Math.min(n - 1, c + DC[d]));
        B.cursor = r * n + c;
        return true;
      }
      if (k === ' ' || k === 'Enter') {
        if (!B.keyboard || B.cursor < 0) { B.keyboard = true; if (B.cursor < 0) B.cursor = B.a[0]; return true; }
        if (B.held) { putDown(); return true; }
        var piece = pieceAtCell(B.cursor);
        if (piece < 0) { S().sound('blocked'); return true; }
        B.held = { piece: piece, dir: -1, dist: 0, before: snapshot() };
        S().sound('pick');
        return true;
      }
      return false;
    },
    stat: function () { return ['Moves ' + B.moves, 'fewest ' + B.p.par]; },
    record: function () { return { m: B.moves }; },
    cardLines: function () { return ['Moves ' + B.moves + ', fewest ' + B.p.par]; },
    badge: function (c, hints) {
      if (hints || B.moves > B.p.par) return false;
      c.strokeStyle = '#3a2a12';
      c.lineWidth = 3;
      c.lineCap = 'round';
      c.beginPath();
      c.moveTo(22, 58);
      c.lineTo(22, 8);
      c.stroke();
      c.fillStyle = DAY.pennant;
      c.strokeStyle = '#3a120b';
      c.lineWidth = 2;
      c.beginPath();
      c.moveTo(23, 10);
      c.quadraticCurveTo(40, 14, 54, 20);
      c.quadraticCurveTo(40, 26, 23, 32);
      c.closePath();
      c.fill();
      c.stroke();
      c.fillStyle = DAY.gold;
      c.beginPath();
      c.arc(22, 7, 4, 0, Math.PI * 2);
      c.fill();
      return true;
    },
    howto: {
      text: HOW_TEXT,
      fit: function (maxW, maxH) {
        var v = fitView(4, 4, Math.min(maxW, 400), Math.min(maxH, 320), 80);
        return { w: v.w, h: v.h };
      },
      frame: howFrame
    },
    cover: drawCover,
    test: {
      anchors: function () { return B.a.slice(); },
      moves: function () { return B.moves; },
      par: function () { return B.p.par; },
      // Moves that solve the basin from where it stands (the stored path when on it, else searches).
      solution: function () {
        var out = [], a = B.a.slice();
        for (var g = 0; g < 200 && !BW.isGoal(B.p, a); g++) {
          var mv = BW.nextMove(B.p, a);
          if (!mv) break;
          out.push(mv);
          a = BW.applyMove(B.p, a, mv);
        }
        return out;
      },
      cellCenter: function (cell) {
        var r = S().canvas.getBoundingClientRect(), v = B.view;
        return { x: r.left + v.x0 + ((cell % v.cols) + 0.5) * v.cell, y: r.top + v.y0 + (((cell / v.cols) | 0) + 0.5) * v.cell };
      },
      // Drags for the solution: from the middle of each boat's first square, k squares along.
      actions: function () {
        var api = window.__qpp, a = B.a.slice(), cs = B.view.cell, acts = [];
        api.solution().forEach(function (mv) {
          var p0 = api.cellCenter(a[mv[0]]);
          acts.push({ type: 'drag', pts: [p0, { x: p0.x + DC[mv[1]] * mv[2] * cs, y: p0.y + DR[mv[1]] * mv[2] * cs }] });
          a = BW.applyMove(B.p, a, mv);
        });
        return acts;
      },
      // Taps for the solution: the boat, then the water square its front reaches.
      tapActions: function () {
        var api = window.__qpp, a = B.a.slice(), n = B.p.n, acts = [];
        api.solution().forEach(function (mv) {
          var i = mv[0], pc = B.p.pieces[i], L = pc[0] === 'f' ? 1 : pc[1];
          var front = a[i];
          if (mv[1] === 1) front = a[i] + (pc[2] ? L - 1 : 0);
          if (mv[1] === 2) front = a[i] + (pc[2] ? 0 : (L - 1) * n);
          var target = front + (DR[mv[1]] * n + DC[mv[1]]) * mv[2];
          var p0 = api.cellCenter(a[i]), p1 = api.cellCenter(target);
          acts.push({ type: 'tap', x: p0.x, y: p0.y });
          acts.push({ type: 'tap', x: p1.x, y: p1.y });
          a = BW.applyMove(B.p, a, mv);
        });
        return acts;
      },
      // Keys for the solution: arrows to the boat, Space, arrows to slide it, Space.
      keyPlan: function () {
        var keys = [], n = B.p.n, a = B.a.slice(), cur = B.cursor;
        if (!B.keyboard || cur < 0) { keys.push('ArrowRight'); cur = cur < 0 ? a[0] : cur; }
        var names = ['ArrowUp', 'ArrowRight', 'ArrowDown', 'ArrowLeft'];
        window.__qpp.solution().forEach(function (mv) {
          var t = a[mv[0]], r0 = (cur / n) | 0, c0 = cur % n, r1 = (t / n) | 0, c1 = t % n;
          for (; r0 < r1; r0++) keys.push('ArrowDown');
          for (; r0 > r1; r0--) keys.push('ArrowUp');
          for (; c0 < c1; c0++) keys.push('ArrowRight');
          for (; c0 > c1; c0--) keys.push('ArrowLeft');
          keys.push('Space');
          for (var k = 0; k < mv[2]; k++) keys.push(names[mv[1]]);
          keys.push('Space');
          a = BW.applyMove(B.p, a, mv);
          cur = t + (DR[mv[1]] * n + DC[mv[1]]) * mv[2];
        });
        return keys;
      }
    }
  };
})();
