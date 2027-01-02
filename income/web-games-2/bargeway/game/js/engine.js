/* Bargeway engine: basin model, moves, breadth-first solver, generator, daily puzzle and hints.
   Plain ES2017, no dependencies, no Math.random and no clock: every limit is a node count, so one
   seed gives the same basin on every device. UMD: module.exports in Node, window.BW in the browser.
   The seeded random numbers (FNV-1a + mulberry32) are adapted from
   income/puzzle-web-games/game/js/engine.js (2026-12-06). */
(function (root, factory) {
  'use strict';
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.BW = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // Directions: 0 north, 1 east, 2 south, 3 west.
  var DR = [-1, 0, 1, 0];
  var DC = [0, 1, 0, -1];
  var MAX_STATES = 150000;

  // ---------- seeded random numbers ----------
  function fnv1a(str) {
    var h = 0x811c9dc5;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return h >>> 0;
  }
  function mulberry32(seed) {
    var a = seed | 0;
    return function () {
      a = (a + 0x6d2b79f5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function Rng(seedStr) { this.next = mulberry32(fnv1a(String(seedStr))); }
  Rng.prototype.int = function (n) { return Math.floor(this.next() * n); };
  Rng.prototype.pick = function (a) { return a[this.int(a.length)]; };
  Rng.prototype.range = function (lohi) { return lohi[0] + this.int(lohi[1] - lohi[0] + 1); };
  Rng.prototype.shuffle = function (a) {
    for (var i = a.length - 1; i > 0; i--) {
      var j = this.int(i + 1), t = a[i];
      a[i] = a[j];
      a[j] = t;
    }
    return a;
  };

  // ---------- level model ----------
  // A basin L: {n, gate: [side, lane], winch: cell or -1, posts: [cells], pieces: [[type, len, horizontal]],
  // start: [anchor cell per piece]}. Piece 0 is the gold barge ('g'); 'b' barge, 'f' ferry (1x1, any
  // direction). The anchor is the top-left cell. The gate is on `side` of the quay at row/column `lane`.
  function compile(L) {
    if (L._c) return L._c;
    var n = L.n, np = L.pieces.length, i;
    var C = { n: n, np: np, type: [], len: [], horiz: [], line: [], radix: [], mult: [], base: new Uint8Array(n * n),
      winch: L.winch === undefined ? -1 : L.winch, exit: 0 };
    (L.posts || []).forEach(function (c) { C.base[c] = 255; });
    var m = 1;
    for (i = 0; i < np; i++) {
      var pc = L.pieces[i], a = L.start[i];
      C.type.push(pc[0]);
      C.len.push(pc[1]);
      C.horiz.push(pc[2] ? 1 : 0);
      if (pc[0] === 'f') { C.line.push(-1); C.radix.push(n * n); }
      else if (pc[2]) { C.line.push((a / n) | 0); C.radix.push(n - pc[1] + 1); }
      else { C.line.push(a % n); C.radix.push(n - pc[1] + 1); }
      C.mult.push(m);
      m *= C.radix[i];
    }
    C.total = m;
    var side = L.gate[0], lane = L.gate[1];
    // Exit coordinate of the gold barge (its anchor column or row when its bow touches the gate).
    C.exit = side === 1 || side === 2 ? n - C.len[0] : 0;
    C.side = side;
    C.lane = lane;
    L._c = C;
    Object.defineProperty(L, '_c', { enumerable: false });
    return C;
  }
  function coordOf(C, i, anchor) {
    if (C.type[i] === 'f') return anchor;
    return C.horiz[i] ? anchor % C.n : (anchor / C.n) | 0;
  }
  function anchorOf(C, i, coord) {
    if (C.type[i] === 'f') return coord;
    return C.horiz[i] ? C.line[i] * C.n + coord : coord * C.n + C.line[i];
  }
  function encode(C, anchors) {
    var k = 0;
    for (var i = 0; i < C.np; i++) k += coordOf(C, i, anchors[i]) * C.mult[i];
    return k;
  }
  function decode(C, key, out) {
    out = out || new Array(C.np);
    for (var i = 0; i < C.np; i++) out[i] = anchorOf(C, i, Math.floor(key / C.mult[i]) % C.radix[i]);
    return out;
  }
  function cellsOf(C, i, anchor) {
    var out = [anchor], step = C.horiz[i] ? 1 : C.n;
    for (var k = 1; k < C.len[i]; k++) out.push(anchor + k * step);
    return out;
  }
  function fill(C, anchors, grid) {
    grid.set(C.base);
    for (var i = 0; i < C.np; i++) {
      var a = anchors[i], step = C.horiz[i] ? 1 : C.n;
      for (var k = 0; k < C.len[i]; k++) grid[a + k * step] = i + 1;
    }
    return grid;
  }
  function gateOpen(C, grid) { return C.winch < 0 || (grid[C.winch] > 0 && grid[C.winch] < 255); }
  function isGoalAnchors(C, anchors, grid) {
    if (coordOf(C, 0, anchors[0]) !== C.exit) return false;
    if (C.winch < 0) return true;
    fill(C, anchors, grid);
    return gateOpen(C, grid);
  }

  // Free cells in direction d from piece i (how far it can slide).
  function slideMax(C, anchors, grid, i, d) {
    if (C.type[i] !== 'f') {
      if (C.horiz[i] && (d === 0 || d === 2)) return 0;
      if (!C.horiz[i] && (d === 1 || d === 3)) return 0;
    }
    var n = C.n, a = anchors[i], r = (a / n) | 0, c = a % n, L = C.len[i];
    var fr = r, fc = c; // the cell at the front in direction d
    if (d === 1 && C.horiz[i]) fc = c + L - 1;
    if (d === 2 && !C.horiz[i] && C.type[i] !== 'f') fr = r + L - 1;
    var k = 0;
    for (;;) {
      var nr = fr + DR[d] * (k + 1), nc = fc + DC[d] * (k + 1);
      if (nr < 0 || nr >= n || nc < 0 || nc >= n || grid[nr * n + nc]) break;
      k++;
    }
    return k;
  }
  // Every move from a state: [piece, dir, dist]. One move = one piece slid any distance in one direction.
  function moves(C, anchors, grid) {
    fill(C, anchors, grid);
    var out = [];
    for (var i = 0; i < C.np; i++) {
      for (var d = 0; d < 4; d++) {
        var mx = slideMax(C, anchors, grid, i, d);
        for (var k = 1; k <= mx; k++) out.push([i, d, k]);
      }
    }
    return out;
  }
  function applyMove(C, anchors, mv) {
    var out = anchors.slice();
    out[mv[0]] += (DR[mv[1]] * C.n + DC[mv[1]]) * mv[2];
    return out;
  }
  function keyDelta(C, mv) {
    var i = mv[0], d = mv[1], k = mv[2], sgn = d === 1 || d === 2 ? 1 : -1;
    if (C.type[i] === 'f') return sgn * k * (d === 0 || d === 2 ? C.n : 1) * C.mult[i];
    return sgn * k * C.mult[i];
  }

  // ---------- a small open-addressing hash map: integer state key -> int32 value ----------
  // (about three times faster than Map for the hundred thousand states a basin can have)
  function KeyMap(capacity) {
    var size = 1 << 12;
    while (size < capacity * 2) size <<= 1;
    this.mask = size - 1;
    this.keys = new Float64Array(size).fill(-1);
    this.vals = new Int32Array(size);
    this.size = 0;
  }
  function slot(m, key) {
    var lo = key % 4294967296 | 0, hi = (key / 4294967296) | 0;
    var h = Math.imul(lo ^ Math.imul(hi, 0x27d4eb2d), 0x9e3779b1);
    return (h ^ (h >>> 15)) & m.mask;
  }
  KeyMap.prototype.get = function (key) {
    for (var i = slot(this, key); ; i = (i + 1) & this.mask) {
      var k = this.keys[i];
      if (k === key) return this.vals[i];
      if (k === -1) return -1;
    }
  };
  // Set if absent; returns true when the key was new.
  KeyMap.prototype.add = function (key, val) {
    for (var i = slot(this, key); ; i = (i + 1) & this.mask) {
      var k = this.keys[i];
      if (k === key) return false;
      if (k === -1) {
        if (this.size * 2 > this.mask) this.grow();
        else { this.keys[i] = key; this.vals[i] = val; this.size++; return true; }
        return this.add(key, val);
      }
    }
  };
  KeyMap.prototype.grow = function () {
    var ok = this.keys, ov = this.vals;
    this.mask = this.mask * 2 + 1;
    this.keys = new Float64Array(this.mask + 1).fill(-1);
    this.vals = new Int32Array(this.mask + 1);
    this.size = 0;
    for (var i = 0; i < ok.length; i++) if (ok[i] !== -1) this.add(ok[i], ov[i]);
  };

  // ---------- breadth-first search over states (numeric keys) ----------
  // Visit callback per state; the expansion uses keys only (no arrays per state).
  function expand(C, key, anchors, grid, fn) {
    decode(C, key, anchors);
    fill(C, anchors, grid);
    var n = C.n;
    for (var i = 0; i < C.np; i++) {
      var a = anchors[i], r = (a / n) | 0, c = a % n, L = C.len[i], m = C.mult[i], k, x;
      if (C.type[i] === 'f') {
        for (k = 1; r - k >= 0 && !grid[a - k * n]; k++) fn(key - k * n * m, i, 0, k);
        for (k = 1; c + k < n && !grid[a + k]; k++) fn(key + k * m, i, 1, k);
        for (k = 1; r + k < n && !grid[a + k * n]; k++) fn(key + k * n * m, i, 2, k);
        for (k = 1; c - k >= 0 && !grid[a - k]; k++) fn(key - k * m, i, 3, k);
      } else if (C.horiz[i]) {
        for (k = 1; c + L - 1 + k < n && !grid[a + L - 1 + k]; k++) fn(key + k * m, i, 1, k);
        for (k = 1; c - k >= 0 && !grid[a - k]; k++) fn(key - k * m, i, 3, k);
      } else {
        for (k = 1; r - k >= 0 && !grid[a - k * n]; k++) fn(key - k * m, i, 0, k);
        for (k = 1, x = a + (L - 1 + k) * n; r + L - 1 + k < n && !grid[x]; k++, x += n) fn(key + k * m, i, 2, k);
      }
    }
  }
  function goalKey(C, key, anchors, grid) {
    if (Math.floor(key / C.mult[0]) % C.radix[0] !== C.exit) return false;
    if (C.winch < 0) return true;
    decode(C, key, anchors);
    fill(C, anchors, grid);
    return gateOpen(C, grid);
  }

  // Shortest solution from `anchors`: {dist, first: [piece, dir, dist] or null, nodes}; dist -1 if none
  // within `cap` states.
  function solveFrom(L, anchors, cap) {
    var C = compile(L), start = encode(C, anchors), grid = new Uint8Array(C.n * C.n), tmp = new Array(C.np);
    var tmp2 = new Array(C.np), grid2 = new Uint8Array(C.n * C.n);
    if (goalKey(C, start, tmp2, grid2)) return { dist: 0, first: null, nodes: 1 };
    cap = cap || MAX_STATES;
    // value per state: first move code (piece * 64 + dir * 16 + dist) of the path that reached it
    var seen = new KeyMap(4096), queue = [start], depth = [0];
    seen.add(start, -1);
    var head = 0, found = -1, foundDepth = -1;
    while (head < queue.length && found < 0) {
      var key = queue[head], dk = depth[head], first = seen.get(key);
      head++;
      expand(C, key, tmp, grid, function (nk, i, d, k) {
        if (found >= 0) return;
        var f = first < 0 ? i * 64 + d * 16 + k : first;
        if (!seen.add(nk, f)) return;
        if (goalKey(C, nk, tmp2, grid2)) { found = f; foundDepth = dk + 1; return; }
        queue.push(nk);
        depth.push(dk + 1);
      });
      if (seen.size > cap) return { dist: -1, first: null, nodes: seen.size };
    }
    if (found < 0) return { dist: -1, first: null, nodes: seen.size };
    return { dist: foundDepth, first: [found >> 6, (found >> 4) & 3, found & 15], nodes: seen.size };
  }

  // Whole reachable set from `anchors` with each state's distance to the nearest goal (moves are
  // reversible, so this is a multi-source search from the goals inside the set). null if over `cap`.
  function analyse(L, anchors, cap) {
    var C = compile(L), grid = new Uint8Array(C.n * C.n), tmp = new Array(C.np), tmp2 = new Array(C.np);
    var grid2 = new Uint8Array(C.n * C.n);
    cap = cap || MAX_STATES;
    var start = encode(C, anchors), index = new KeyMap(Math.min(cap, 40000)), keys = [start];
    // Neighbour lists in one growing array (state h's neighbours are adj[off[h] .. off[h + 1]]).
    var adj = new Int32Array(1 << 16), na = 0, off = [0];
    index.add(start, 0);
    function push(v) {
      if (na === adj.length) { var g = new Int32Array(adj.length * 2); g.set(adj); adj = g; }
      adj[na++] = v;
    }
    for (var h = 0; h < keys.length; h++) {
      expand(C, keys[h], tmp, grid, function (nk) {
        var ix = index.get(nk);
        if (ix < 0) { ix = keys.length; index.add(nk, ix); keys.push(nk); }
        push(ix);
      });
      off.push(na);
      if (keys.length > cap) return null;
    }
    var dist = new Int16Array(keys.length).fill(-1), q = new Int32Array(keys.length), qt = 0;
    for (var j = 0; j < keys.length; j++) if (goalKey(C, keys[j], tmp2, grid2)) { dist[j] = 0; q[qt++] = j; }
    var goals = qt;
    for (var qh = 0; qh < qt; qh++) {
      var cur = q[qh], dc = dist[cur] + 1;
      for (var e = off[cur]; e < off[cur + 1]; e++) {
        var ix2 = adj[e];
        if (dist[ix2] < 0) { dist[ix2] = dc; q[qt++] = ix2; }
      }
    }
    return { C: C, keys: keys, index: index, dist: dist, goals: goals };
  }

  // One optimal path from state index `ix` (moves in a fixed order: the first that lowers the distance).
  function pathFrom(A, ix) {
    var C = A.C, out = [], tmp = new Array(C.np), grid = new Uint8Array(C.n * C.n);
    while (A.dist[ix] > 0) {
      var best = null, bestIx = -1;
      expand(C, A.keys[ix], tmp, grid, function (nk, i, d, k) {
        if (best) return;
        var j = A.index.get(nk);
        if (A.dist[j] === A.dist[ix] - 1) { best = [i, d, k]; bestIx = j; }
      });
      out.push(best);
      ix = bestIx;
    }
    return out;
  }

  // ---------- symmetry (to place the gate on any side and to reject mirrored duplicates) ----------
  // Transform t in 0..7 maps (r, c) in an n x n basin; directions follow the same map.
  function tf(t, n, r, c) {
    var m = n - 1, rr, cc;
    switch (t & 3) {
      case 0: rr = r; cc = c; break;
      case 1: rr = c; cc = m - r; break; // quarter turn clockwise
      case 2: rr = m - r; cc = m - c; break;
      default: rr = m - c; cc = r; break;
    }
    if (t & 4) cc = m - cc; // mirror
    return [rr, cc];
  }
  function tfDir(t, d) {
    var a = tf(t, 3, 1, 1), b = tf(t, 3, 1 + DR[d], 1 + DC[d]);
    for (var k = 0; k < 4; k++) if (DR[k] === b[0] - a[0] && DC[k] === b[1] - a[1]) return k;
    return -1;
  }
  function transformLevel(L, t) {
    var n = L.n, i;
    function cell(x) { var p = tf(t, n, (x / n) | 0, x % n); return p[0] * n + p[1]; }
    var side = tfDir(t, L.gate[0]);
    // The lane: the gold barge's row/column after the move. Take the transformed exit cell of the gate.
    var C = compile(L), exitAnchor = anchorOf(C, 0, C.exit), exitCells = cellsOf(C, 0, exitAnchor).map(cell);
    var lane = side === 0 || side === 2 ? exitCells[0] % n : (exitCells[0] / n) | 0;
    var out = { n: n, gate: [side, lane], winch: L.winch >= 0 ? cell(L.winch) : -1,
      posts: (L.posts || []).map(cell).sort(function (a, b) { return a - b; }), pieces: [], start: [] };
    for (i = 0; i < L.pieces.length; i++) {
      var cs = cellsOf(C, i, L.start[i]).map(cell).sort(function (a, b) { return a - b; });
      var horiz = L.pieces[i][0] === 'f' ? 0 : (cs.length > 1 && cs[1] - cs[0] === 1 ? 1 : 0);
      out.pieces.push([L.pieces[i][0], L.pieces[i][1], horiz]);
      out.start.push(cs[0]);
    }
    if (L.sol) out.sol = L.sol.map(function (mv) { return [mv[0], tfDir(t, mv[1]), mv[2]]; });
    ['par', 'states', 'ch', 'id', 'seed'].forEach(function (k) { if (L[k] !== undefined) out[k] = L[k]; });
    return out;
  }
  // A string that is the same for a basin and all its turned and mirrored copies.
  function canonical(L) {
    var best = null;
    for (var t = 0; t < 8; t++) {
      var T = transformLevel(L, t), C = compile(T), n = T.n, g = [];
      for (var x = 0; x < n * n; x++) g.push('.');
      (T.posts || []).forEach(function (c) { g[c] = 'p'; });
      if (T.winch >= 0) g[T.winch] = 'w';
      for (var i = 0; i < T.pieces.length; i++) {
        var cs = cellsOf(C, i, T.start[i]);
        cs.forEach(function (c, k) { g[c] = T.pieces[i][0] + (T.pieces[i][2] ? 'h' : 'v') + T.pieces[i][1] + k + (g[c] === 'w' ? 'w' : ''); });
      }
      var s = n + '|' + T.gate.join(',') + '|' + g.join(' ');
      if (best === null || s < best) best = s;
    }
    return best;
  }

  // ---------- generator ----------
  // opts: {seed, n, barges [lo, hi], long (share of 1x3 barges), ferries [lo, hi], posts [lo, hi], winch (bool),
  //        par [lo, hi], minPieces, maxStates, attempts, sides (allowed gate sides)}
  // opts.firstAttempt starts the search at a recorded attempt (tools/levels.seed.json keeps them so the
  // level file is rebuilt in seconds; the result is the same as searching from attempt 0).
  function generate(opts) {
    var attempts = opts.attempts || 3000;
    for (var a = opts.firstAttempt || 0; a < attempts; a++) {
      var rng = new Rng(opts.seed + '#' + a);
      var L = tryGenerate(opts, rng);
      if (L) { L.attempt = a; return L; }
    }
    return null;
  }

  function tryGenerate(o, rng) {
    var n = o.n, lane = 1 + rng.int(n - 2), grid = new Uint8Array(n * n), i;
    var L = { n: n, gate: [1, lane], winch: -1, posts: [], pieces: [['g', 2, 1]], start: [] };
    // Gold barge somewhere on its lane, away from the gate.
    var gc = rng.int(n - 3);
    L.start.push(lane * n + gc);
    grid[lane * n + gc] = grid[lane * n + gc + 1] = 1;
    function free(c) { return !grid[c]; }
    var nPosts = o.posts ? rng.range(o.posts) : 0;
    for (i = 0; i < 40 && L.posts.length < nPosts; i++) {
      var pc = rng.int(n * n);
      if (((pc / n) | 0) === lane || !free(pc)) continue;
      grid[pc] = 255;
      L.posts.push(pc);
    }
    if (o.winch) {
      for (i = 0; i < 40; i++) {
        var wc = rng.int(n * n);
        if (((wc / n) | 0) !== lane && free(wc)) { L.winch = wc; break; }
      }
      if (L.winch < 0) return null;
    }
    var nB = rng.range(o.barges), nF = o.ferries ? rng.range(o.ferries) : 0;
    for (var b = 0, tries = 0; b < nB && tries < 300; tries++) {
      var len = rng.next() < (o.long || 0) ? 3 : 2, horiz = rng.next() < 0.45 ? 1 : 0;
      var r = rng.int(horiz ? n : n - len + 1), c = rng.int(horiz ? n - len + 1 : n);
      if (horiz && r === lane) continue; // a barge across the gold lane would block the gate for good
      var cells = [];
      for (var k = 0; k < len; k++) cells.push(horiz ? r * n + c + k : (r + k) * n + c);
      if (!cells.every(function (x) { return free(x) && x !== L.winch; })) continue;
      cells.forEach(function (x) { grid[x] = 2; });
      L.pieces.push(['b', len, horiz]);
      L.start.push(cells[0]);
      b++;
    }
    if (b < nB) return null;
    for (var f = 0, t2 = 0; f < nF && t2 < 200; t2++) {
      var fc = rng.int(n * n);
      if (!free(fc) || fc === L.winch) continue;
      grid[fc] = 3;
      L.pieces.push(['f', 1, 0]);
      L.start.push(fc);
      f++;
    }
    if (f < nF) return null;
    // Sort the other pieces into a fixed order (barges by anchor, then ferries) for a stable file.
    var rest = L.pieces.slice(1).map(function (p, j) { return { p: p, a: L.start[j + 1] }; });
    rest.sort(function (x, y) { return (x.p[0] === 'f') - (y.p[0] === 'f') || x.a - y.a; });
    L.pieces = [L.pieces[0]].concat(rest.map(function (x) { return x.p; }));
    L.start = [L.start[0]].concat(rest.map(function (x) { return x.a; }));
    var A = analyse(L, L.start, o.maxStates || MAX_STATES);
    if (!A || !A.goals) return null;
    var maxD = 0, j;
    for (j = 0; j < A.dist.length; j++) if (A.dist[j] > maxD) maxD = A.dist[j];
    var target = Math.min(maxD, o.par[1]);
    if (target < o.par[0]) return null;
    var cands = [];
    for (j = 0; j < A.dist.length; j++) if (A.dist[j] === target) cands.push(j);
    var ix = cands[rng.int(cands.length)];
    var start = decode(A.C, A.keys[ix]);
    var sol = pathFrom(A, ix);
    var movedPieces = {};
    sol.forEach(function (mv) { movedPieces[mv[0]] = 1; });
    if (Object.keys(movedPieces).length < (o.minPieces || 1)) return null;
    var out = { n: n, gate: L.gate, winch: L.winch, posts: L.posts.slice().sort(function (x, y) { return x - y; }),
      pieces: L.pieces, start: start, par: target, states: A.keys.length, sol: sol };
    // Every piece the solution needs, and a winch level must need a boat on the winch at the end.
    if (o.winch) {
      var g0 = new Uint8Array(n * n), C0 = compile(out);
      fill(C0, start, g0);
      if (g0[out.winch]) return null; // the winch starts covered: the gate would already be open
    }
    var sides = o.sides || [0, 1, 2, 3];
    var side = sides[rng.int(sides.length)];
    // Turn (and maybe mirror) so the gate lands on `side`.
    var options = [];
    for (var t = 0; t < 8; t++) if (tfDir(t, 1) === side) options.push(t);
    return transformLevel(out, options[rng.int(options.length)]);
  }

  // ---------- daily puzzle ----------
  function weekday(date) {
    var a = date.split('-');
    return new Date(Date.UTC(+a[0], +a[1] - 1, +a[2])).getUTCDay();
  }
  function localDate(d) {
    return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  }
  // Sunday .. Saturday. Par bands rise from Monday to Sunday.
  var DAILY = [
    { n: 6, barges: [10, 12], long: 0.3, ferries: [0, 0], posts: [0, 1], winch: false, par: [18, 26] },
    { n: 6, barges: [9, 11], long: 0.25, ferries: [0, 0], posts: [0, 1], winch: false, par: [8, 12] },
    { n: 6, barges: [9, 11], long: 0.25, ferries: [0, 0], posts: [1, 2], winch: false, par: [10, 14] },
    { n: 6, barges: [9, 11], long: 0.25, ferries: [1, 1], posts: [0, 1], winch: false, par: [12, 16] },
    { n: 6, barges: [9, 11], long: 0.25, ferries: [0, 0], posts: [0, 1], winch: true, par: [13, 18] },
    { n: 6, barges: [10, 12], long: 0.3, ferries: [0, 1], posts: [0, 1], winch: false, par: [14, 20] },
    { n: 6, barges: [10, 12], long: 0.3, ferries: [0, 0], posts: [0, 1], winch: true, par: [16, 22] }
  ];
  var DAILY_STATES = 40000;
  function daily(date) {
    var s = DAILY[weekday(date)];
    var L = generate({ seed: 'bargeway-daily:' + date, n: s.n, barges: s.barges, long: s.long, ferries: s.ferries,
      posts: s.posts, winch: s.winch, par: s.par, minPieces: 3, maxStates: DAILY_STATES, attempts: 100000 });
    L.id = 'daily-' + date;
    return L;
  }

  // ---------- helpers for the game ----------
  function isGoal(L, anchors) {
    var C = compile(L);
    return isGoalAnchors(C, anchors, new Uint8Array(C.n * C.n));
  }
  function gridOf(L, anchors) { var C = compile(L); return fill(C, anchors, new Uint8Array(C.n * C.n)); }
  function canSlide(L, anchors, i, d) {
    var C = compile(L), g = fill(C, anchors, new Uint8Array(C.n * C.n));
    return slideMax(C, anchors, g, i, d);
  }
  function legalMove(L, anchors, mv) { return mv[2] >= 1 && canSlide(L, anchors, mv[0], mv[1]) >= mv[2]; }
  function pieceCells(L, i, anchor) { return cellsOf(compile(L), i, anchor); }
  function exitAnchor(L) { var C = compile(L); return anchorOf(C, 0, C.exit); }
  // The next move of a shortest solution from `anchors` (or null when solved / out of reach).
  function hint(L, anchors) { return solveFrom(L, anchors, MAX_STATES); }
  // The game's hint: when the board stands on the stored shortest solution, its next step (every
  // tail of a shortest path is itself shortest); otherwise a fresh search. [piece, dir, dist] or null.
  function nextMove(L, anchors) {
    if (L.sol && L.start) {
      var C = compile(L), key = encode(C, anchors), s = L.start.slice();
      for (var k = 0; k < L.sol.length; k++) {
        if (encode(C, s) === key) return L.sol[k].slice();
        s = applyMove(C, s, L.sol[k]);
      }
    }
    return solveFrom(L, anchors, MAX_STATES).first;
  }

  return {
    DR: DR, DC: DC, MAX_STATES: MAX_STATES, Rng: Rng, compile: compile, encode: encode, decode: decode,
    moves: function (L, anchors) { var C = compile(L); return moves(C, anchors, new Uint8Array(C.n * C.n)); },
    applyMove: function (L, anchors, mv) { return applyMove(compile(L), anchors, mv); }, keyDelta: keyDelta,
    solveFrom: solveFrom, analyse: analyse, pathFrom: pathFrom, tf: tf, tfDir: tfDir, transformLevel: transformLevel,
    canonical: canonical, generate: generate, daily: daily, DAILY: DAILY, weekday: weekday, localDate: localDate,
    isGoal: isGoal, gridOf: gridOf, canSlide: canSlide, legalMove: legalMove, pieceCells: pieceCells,
    exitAnchor: exitAnchor, hint: hint, nextMove: nextMove
  };
});
