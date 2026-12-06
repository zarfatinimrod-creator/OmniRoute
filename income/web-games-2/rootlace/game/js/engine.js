/* Rootlace engine: garden model, rule check, solver, generator, grader, daily puzzle and hints.
   Plain ES2017, no dependencies, no Math.random and no clock: every limit is a node count, so one
   seed gives the same garden on every device. UMD: module.exports in Node, window.RL in the browser.
   The seeded random numbers (FNV-1a + mulberry32) are adapted from
   income/puzzle-web-games/game/js/engine.js (2026-12-06). */
(function (root, factory) {
  'use strict';
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.RL = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // Directions: 0 north, 1 east, 2 south, 3 west. A root mask has bit (1 << d) for an arm toward d.
  var DR = [-1, 0, 1, 0];
  var DC = [0, 1, 0, -1];
  var BIT = [1, 2, 4, 8];
  var GOLD = 0, VIOLET = 1;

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
  Rng.prototype.shuffle = function (a) {
    for (var i = a.length - 1; i > 0; i--) {
      var j = this.int(i + 1), t = a[i];
      a[i] = a[j];
      a[j] = t;
    }
    return a;
  };

  // ---------- masks ----------
  function rotCW(m) { return ((m << 1) | (m >> 3)) & 15; }
  function rotCCW(m) { return ((m >> 1) | (m << 3)) & 15; }
  function rotate(m, k) { for (var i = 0; i < ((k % 4) + 4) % 4; i++) m = rotCW(m); return m; }
  function pop4(m) { return (m & 1) + ((m >> 1) & 1) + ((m >> 2) & 1) + ((m >> 3) & 1); }
  function popBits(x) { var n = 0; while (x) { x &= x - 1; n++; } return n; }
  var WITH = [0, 0, 0, 0];
  for (var mm = 0; mm < 16; mm++) for (var dd = 0; dd < 4; dd++) if (mm & BIT[dd]) WITH[dd] |= 1 << mm;
  function rotSet(m) { var s = 0; for (var k = 0; k < 4; k++) { s |= 1 << m; m = rotCW(m); } return s; }
  function distinctRots(m) {
    var out = [];
    for (var k = 0; k < 4; k++) { if (out.indexOf(m) < 0) out.push(m); m = rotCW(m); }
    return out;
  }
  // Clockwise quarter turns from mask a to mask b (b is a rotation of a), or -1.
  function turnsBetween(a, b) {
    for (var k = 0; k < 4; k++) { if (a === b) return k; a = rotCW(a); }
    return -1;
  }
  function kindOf(mask, isSeed) {
    if (isSeed) return 'S';
    var n = pop4(mask);
    if (n === 1) return 'B';
    if (n === 3) return 'T';
    if (n === 4) return 'X';
    if (n === 0) return 'O';
    return mask === 5 || mask === 10 ? 'I' : 'L';
  }

  // ---------- puzzle helpers ----------
  // A garden p: {id, w, h, k: kind string, c: colour string, sol: [masks], start: [masks], pins: [cells]}.
  // Kinds: S seed, B bud, I straight, L bend, T fork, X stone bridge, O pebble. Colours: 0 gold, 1 violet, . none.
  function prep(p) {
    if (p._prep) return p._prep;
    var w = p.w, h = p.h, N = w * h, i, d;
    var nbr = new Int32Array(N * 4);
    var ei = new Int32Array(N * 4);
    var HE = h * (w - 1);
    for (i = 0; i < N; i++) {
      var r = (i / w) | 0, c = i % w;
      for (d = 0; d < 4; d++) {
        var nr = r + DR[d], nc = c + DC[d];
        nbr[i * 4 + d] = nr < 0 || nr >= h || nc < 0 || nc >= w ? -1 : nr * w + nc;
      }
      ei[i * 4 + 1] = c < w - 1 ? r * (w - 1) + c : -1;
      ei[i * 4 + 3] = c > 0 ? r * (w - 1) + c - 1 : -1;
      ei[i * 4 + 2] = r < h - 1 ? HE + r * w + c : -1;
      ei[i * 4 + 0] = r > 0 ? HE + (r - 1) * w + c : -1;
    }
    var pin = new Uint8Array(N);
    (p.pins || []).forEach(function (x) { pin[x] = 1; });
    var colour = new Int8Array(N), seeds = [];
    for (i = 0; i < N; i++) {
      colour[i] = p.c.charAt(i) === '.' ? -1 : +p.c.charAt(i);
      if (p.k.charAt(i) === 'S') seeds.push(i);
    }
    var fixed = new Uint8Array(N);
    for (i = 0; i < N; i++) fixed[i] = p.k.charAt(i) === 'O' || p.k.charAt(i) === 'X' || pin[i] ? 1 : 0;
    p._prep = { w: w, h: h, N: N, nbr: nbr, ei: ei, E: HE + (h - 1) * w, pin: pin, colour: colour, seeds: seeds, fixed: fixed };
    Object.defineProperty(p, '_prep', { enumerable: false });
    return p._prep;
  }
  function isPebble(p, i) { return p.k.charAt(i) === 'O'; }
  function isBridge(p, i) { return p.k.charAt(i) === 'X'; }
  // Node of cell i on side d: a stone bridge is two nodes (north-south pass = i, east-west pass = i + N).
  function nodeOf(p, i, d) { return p.k.charAt(i) === 'X' && (d & 1) ? i + p.w * p.h : i; }

  function makeUF(n) {
    var parent = new Int32Array(n);
    for (var i = 0; i < n; i++) parent[i] = i;
    function find(x) {
      while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; }
      return x;
    }
    return { find: find, union: function (a, b) {
      var ra = find(a), rb = find(b);
      if (ra === rb) return false;
      parent[ra] = rb;
      return true;
    } };
  }

  // ---------- rule check (by the rules, never against the stored answer) ----------
  // Returns {solved, loose: per cell mask of arms that meet nothing, glow: per node colour or -1,
  // bloom: per cell 1 if a bud is joined to the seed of its colour, loops, conflicts}.
  function check(p, rot) {
    var P = prep(p), N = P.N, uf = makeUF(2 * N), i, d;
    var loose = new Array(N).fill(0), edges = [];
    for (i = 0; i < N; i++) {
      if (isPebble(p, i)) continue;
      var m = rot[i];
      for (d = 0; d < 4; d++) {
        if (!(m & BIT[d])) continue;
        var b = P.nbr[i * 4 + d];
        if (b < 0 || isPebble(p, b) || !(rot[b] & BIT[(d + 2) & 3])) { loose[i] |= BIT[d]; continue; }
        if (i < b) edges.push([nodeOf(p, i, d), nodeOf(p, b, (d + 2) & 3)]);
      }
    }
    edges.forEach(function (e) { uf.union(e[0], e[1]); });
    var info = {};
    function at(node) {
      var r = uf.find(node);
      if (!info[r]) info[r] = { nodes: 0, edges: 0, seeds: [], colours: 0 };
      return info[r];
    }
    for (i = 0; i < N; i++) {
      if (isPebble(p, i)) continue;
      at(i).nodes++;
      if (isBridge(p, i)) at(i + N).nodes++;
      if (p.k.charAt(i) === 'S') at(i).seeds.push(P.colour[i]);
      if (p.k.charAt(i) === 'B') at(i).colours |= 1 << P.colour[i];
    }
    edges.forEach(function (e) { at(e[0]).edges++; });
    var glow = new Int8Array(2 * N).fill(-1), bloom = new Uint8Array(N);
    var loops = 0, conflicts = 0, seedless = 0, anyLoose = loose.some(function (x) { return x; });
    Object.keys(info).forEach(function (r) {
      var f = info[r];
      if (f.edges >= f.nodes) loops++;
      if (f.seeds.length !== 1) { if (f.seeds.length === 0) seedless++; else conflicts++; }
      else if (f.colours & ~(1 << f.seeds[0])) conflicts++;
    });
    for (i = 0; i < 2 * N; i++) {
      var cell = i % N;
      if (isPebble(p, cell) || (i >= N && !isBridge(p, cell))) continue;
      var g = info[uf.find(i)];
      if (g.seeds.length === 1 && g.edges === g.nodes - 1) glow[i] = g.seeds[0];
    }
    for (i = 0; i < N; i++) if (p.k.charAt(i) === 'B' && glow[i] === P.colour[i] && !loose[i]) bloom[i] = 1;
    return { solved: !anyLoose && !loops && !conflicts && !seedless, loose: loose, glow: glow, bloom: bloom,
      loops: loops, conflicts: conflicts, seedless: seedless };
  }

  // ---------- solver ----------
  // State: dom[i] = 16-bit set of masks still possible for cell i; e[k] = edge state (-1 unknown, 0 off, 1 on).
  function initState(p) {
    var P = prep(p), dom = new Int32Array(P.N), i;
    for (i = 0; i < P.N; i++) {
      if (isPebble(p, i)) dom[i] = 1;
      else if (P.fixed[i]) dom[i] = 1 << p.sol[i];
      else dom[i] = rotSet(p.sol[i]);
    }
    var e = new Int8Array(P.E).fill(-1);
    return { dom: dom, e: e };
  }

  function propagate(p, st, queue) {
    var P = prep(p), dom = st.dom, e = st.e;
    var inQ = new Uint8Array(P.N);
    queue.forEach(function (i) { inQ[i] = 1; });
    while (queue.length) {
      var i = queue.pop(), d, k;
      inQ[i] = 0;
      var D = dom[i];
      for (d = 0; d < 4; d++) {
        k = P.ei[i * 4 + d];
        if (k < 0) D &= ~WITH[d];
        else if (e[k] === 1) D &= WITH[d];
        else if (e[k] === 0) D &= ~WITH[d];
      }
      if (!D) return false;
      dom[i] = D;
      for (d = 0; d < 4; d++) {
        k = P.ei[i * 4 + d];
        if (k < 0 || e[k] !== -1) continue;
        var on = D & WITH[d], off = D & ~WITH[d] & 0xffff, v = -1;
        if (!off) v = 1; else if (!on) v = 0;
        if (v < 0) continue;
        e[k] = v;
        var b = P.nbr[i * 4 + d];
        if (!inQ[b]) { inQ[b] = 1; queue.push(b); }
      }
    }
    return true;
  }

  // Loops, two seeds meeting, gold meeting violet, and closed groups without a seed are impossible.
  function globalOK(p, st) {
    var P = prep(p), N = P.N, uf = makeUF(2 * N), i, d, k, b;
    for (i = 0; i < N; i++) {
      for (d = 1; d <= 2; d++) {
        k = P.ei[i * 4 + d];
        if (k < 0 || st.e[k] !== 1) continue;
        b = P.nbr[i * 4 + d];
        if (!uf.union(nodeOf(p, i, d), nodeOf(p, b, (d + 2) & 3))) return false;
      }
    }
    var seeds = {}, cols = {}, open = {}, has = {};
    for (i = 0; i < N; i++) {
      if (isPebble(p, i)) continue;
      var r = uf.find(i);
      has[r] = 1;
      if (p.k.charAt(i) === 'S') {
        seeds[r] = (seeds[r] || 0) + 1;
        if (seeds[r] > 1) return false;
      }
      if (P.colour[i] >= 0) {
        cols[r] = (cols[r] || 0) | (1 << P.colour[i]);
        if (cols[r] === 3) return false;
      }
      if (!isBridge(p, i)) {
        for (d = 0; d < 4; d++) {
          k = P.ei[i * 4 + d];
          if (k >= 0 && st.e[k] === -1) open[r] = 1;
        }
      } else {
        has[uf.find(i + N)] = 1;
      }
    }
    var openSeedless = false, closedSeeded = 0, roots = Object.keys(has);
    for (var j = 0; j < roots.length; j++) {
      var rr = roots[j];
      if (!open[rr]) {
        if (!seeds[rr]) return false;
        closedSeeded++;
      } else if (!seeds[rr]) {
        openSeedless = true;
      }
    }
    // Every seed sits in a closed group but some soil is still unjoined: that soil can never reach a seed.
    if (closedSeeded === P.seeds.length && openSeedless) return false;
    return true;
  }

  function cloneState(st) { return { dom: st.dom.slice(), e: st.e.slice() }; }

  function pickCell(st) {
    var best = -1, bestN = 99;
    for (var i = 0; i < st.dom.length; i++) {
      var n = popBits(st.dom[i]);
      if (n > 1 && n < bestN) { bestN = n; best = i; if (n === 2) break; }
    }
    return best;
  }

  function stateMasks(st) {
    var out = [];
    for (var i = 0; i < st.dom.length; i++) out.push(31 - Math.clz32(st.dom[i]));
    return out;
  }

  // Count solutions (as edge sets) up to `limit`; `budget` caps the search nodes.
  function countSolutions(p, limit, budget) {
    var P = prep(p), nodes = 0, sols = [], aborted = false;
    var st0 = initState(p), q = [];
    for (var i = 0; i < P.N; i++) q.push(i);
    function rec(st, queue) {
      if (sols.length >= limit || aborted) return;
      if (++nodes > budget) { aborted = true; return; }
      if (!propagate(p, st, queue)) return;
      if (!globalOK(p, st)) return;
      var cell = pickCell(st);
      if (cell < 0) {
        var masks = stateMasks(st);
        if (check(p, masks).solved) sols.push(masks);
        return;
      }
      var D = st.dom[cell];
      for (var m = 0; m < 16; m++) {
        if (!(D & (1 << m))) continue;
        var s2 = cloneState(st);
        s2.dom[cell] = 1 << m;
        rec(s2, [cell]);
        if (sols.length >= limit || aborted) return;
      }
    }
    rec(st0, q);
    return { count: sols.length, solutions: sols, nodes: nodes, complete: !aborted };
  }

  // ---------- grader: a rule-based human solver ----------
  // Each round looks at every undecided square and drops each turn that breaks a rule at once: an arm
  // into the edge, a pebble or a square that cannot answer it, two buds facing, a loop, two seeds or
  // two colours meeting, or a closed group without a seed. Grade = rounds, +100 for every trial step.
  // Rounds are waves: every square is judged against what was known when the round began, so the
  // count measures how far the deductions have to travel across the garden. A round that needs only
  // the local rules (edges, pebbles, the neighbour's possible turns, two buds facing) counts 1; a round
  // that needs the group rules (loops, seeds and colours meeting, closed groups) counts 3.
  function grade(p) {
    var P = prep(p), st = initState(p), i, d, rounds = 0, trials = 0, deep = 0, score = 0;
    function deriveEdges() {
      for (i = 0; i < P.N; i++) {
        for (d = 1; d <= 2; d++) {
          var k = P.ei[i * 4 + d];
          if (k < 0 || st.e[k] !== -1) continue;
          var b = P.nbr[i * 4 + d], od = (d + 2) & 3;
          var aOn = st.dom[i] & WITH[d], aOff = st.dom[i] & ~WITH[d] & 0xffff;
          var bOn = st.dom[b] & WITH[od], bOff = st.dom[b] & ~WITH[od] & 0xffff;
          if (!aOff || !bOff) st.e[k] = 1;
          else if (!aOn || !bOn) st.e[k] = 0;
        }
      }
    }
    function wave(useGroups) {
      var snap = cloneState(st), changed = 0, undecided = [];
      for (i = 0; i < P.N; i++) if (popBits(st.dom[i]) > 1) undecided.push(i);
      undecided.forEach(function (cell) {
        var D = snap.dom[cell];
        for (var dd = 0; dd < 4; dd++) {
          var k = P.ei[cell * 4 + dd];
          if (k < 0) D &= ~WITH[dd];
          else if (snap.e[k] === 1) D &= WITH[dd];
          else if (snap.e[k] === 0) D &= ~WITH[dd];
        }
        var keep = D;
        for (var m = 0; m < 16; m++) {
          if (!(D & (1 << m))) continue;
          var t = cloneState(snap);
          t.dom[cell] = 1 << m;
          if (!localOK(p, t, cell, useGroups)) keep &= ~(1 << m);
        }
        if (!keep) keep = 1 << p.sol[cell]; // cannot happen on a solvable garden; stay safe
        if (keep !== st.dom[cell]) { st.dom[cell] = keep; changed++; }
      });
      var before = st.e.join('');
      deriveEdges();
      return changed > 0 || st.e.join('') !== before;
    }
    deriveEdges();
    for (var guard = 0; guard < 500; guard++) {
      var left = 0;
      for (i = 0; i < P.N; i++) if (popBits(st.dom[i]) > 1) left++;
      if (!left) break;
      rounds++;
      if (wave(false)) { score += 1; continue; }
      if (wave(true)) { score += 3; deep++; continue; }
      // Stuck: one trial step (the solver sets one square from the answer and goes on).
      trials++;
      for (i = 0; i < P.N; i++) if (popBits(st.dom[i]) > 1) { st.dom[i] = 1 << p.sol[i]; break; }
      deriveEdges();
    }
    return { grade: score + 100 * trials, rounds: rounds, deep: deep, trials: trials };
  }
  // The immediate consequences of one turn: its four edges, the neighbours' answers, and the groups.
  function localOK(p, st, cell, useGroups) {
    var P = prep(p), m = 31 - Math.clz32(st.dom[cell]);
    for (var d = 0; d < 4; d++) {
      var k = P.ei[cell * 4 + d], want = (m & BIT[d]) ? 1 : 0;
      if (k < 0) { if (want) return false; continue; }
      if (st.e[k] !== -1 && st.e[k] !== want) return false;
      st.e[k] = want;
      var b = P.nbr[cell * 4 + d];
      var od = (d + 2) & 3, Db = st.dom[b] & (want ? WITH[od] : ~WITH[od]);
      if (!Db) return false;
      // Two buds facing each other make a group that can never reach a seed.
      if (want && p.k.charAt(cell) === 'B' && p.k.charAt(b) === 'B') return false;
    }
    return useGroups ? globalOK(p, st) : true;
  }

  // ---------- generator ----------
  // opts: {seed, w, h, seeds (1|2), pebbles [lo, hi], bridges [lo, hi], wrong ('n:3' | 'frac:0.45' | 'min:0.6'),
  //        maxPinFrac, budget, attempts}
  function generate(opts) {
    var attempts = opts.attempts || 400;
    for (var a = 0; a < attempts; a++) {
      var p = tryGenerate(opts, new Rng(opts.seed + '#' + a));
      if (p) { p.attempt = a; return p; }
    }
    return null;
  }

  function connected(w, h, blocked) {
    var N = w * h, start = -1, i, seen = new Uint8Array(N), cnt = 0, total = 0;
    for (i = 0; i < N; i++) if (!blocked[i]) { total++; if (start < 0) start = i; }
    if (start < 0) return false;
    var st = [start];
    seen[start] = 1;
    while (st.length) {
      var x = st.pop(), r = (x / w) | 0, c = x % w;
      cnt++;
      for (var d = 0; d < 4; d++) {
        var nr = r + DR[d], nc = c + DC[d];
        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
        var y = nr * w + nc;
        if (!blocked[y] && !seen[y]) { seen[y] = 1; st.push(y); }
      }
    }
    return cnt === total;
  }

  function tryGenerate(o, rng) {
    var w = o.w, h = o.h, N = w * h, i, d;
    var blocked = new Uint8Array(N), bridge = new Uint8Array(N);
    var np = o.pebbles ? o.pebbles[0] + rng.int(o.pebbles[1] - o.pebbles[0] + 1) : 0;
    var nb = o.bridges ? o.bridges[0] + rng.int(o.bridges[1] - o.bridges[0] + 1) : 0;
    function nbrs(x) {
      var r = (x / w) | 0, c = x % w, out = [];
      for (var dd = 0; dd < 4; dd++) {
        var nr = r + DR[dd], nc = c + DC[dd];
        out.push(nr < 0 || nr >= h || nc < 0 || nc >= w ? -1 : nr * w + nc);
      }
      return out;
    }
    // Pebbles: never cut the garden in two, never leave a square with one open side only.
    var cells = rng.shuffle(Array.from({ length: N }, function (_, k) { return k; }));
    for (i = 0; i < cells.length && np > 0; i++) {
      var x = cells[i];
      blocked[x] = 1;
      var ok = connected(w, h, blocked);
      if (ok) {
        for (var y = 0; y < N && ok; y++) {
          if (blocked[y]) continue;
          var free = nbrs(y).filter(function (z) { return z >= 0 && !blocked[z]; }).length;
          if (free < 1) ok = false;
        }
      }
      if (!ok) blocked[x] = 0; else np--;
    }
    if (np > 0) return null;
    // Stone bridges: inside the border, four open neighbours, never next to another bridge.
    cells = rng.shuffle(Array.from({ length: N }, function (_, k) { return k; }));
    for (i = 0; i < cells.length && nb > 0; i++) {
      var b = cells[i], r = (b / w) | 0, c = b % w;
      if (r < 1 || r > h - 2 || c < 1 || c > w - 2 || blocked[b]) continue;
      var nn = nbrs(b), good = true;
      nn.forEach(function (z) { if (blocked[z] || bridge[z]) good = false; });
      for (var dr = -1; dr <= 1 && good; dr++) for (var dc = -1; dc <= 1; dc++) {
        var rr = r + dr, cc = c + dc;
        if (rr >= 0 && rr < h && cc >= 0 && cc < w && bridge[rr * w + cc]) good = false;
      }
      if (!good) continue;
      bridge[b] = 1;
      nb--;
    }
    if (nb > 0) return null;
    // Seeds.
    var open = [];
    for (i = 0; i < N; i++) if (!blocked[i] && !bridge[i]) open.push(i);
    var seeds = [rng.pick(open)];
    if (o.seeds === 2) {
      var far = open.filter(function (x2) {
        var a0 = seeds[0];
        return Math.abs(((x2 / w) | 0) - ((a0 / w) | 0)) + Math.abs((x2 % w) - (a0 % w)) >= Math.ceil((w + h) / 2);
      });
      if (!far.length) return null;
      seeds.push(rng.pick(far));
    }
    // Random spanning forest over nodes (a bridge = a north-south pass node b and an east-west pass node b + N).
    var tree = new Int8Array(2 * N).fill(-1), deg = new Uint8Array(2 * N);
    var edgeSet = [];
    var nodeCount = 0, inCount = 0;
    for (i = 0; i < N; i++) if (!blocked[i]) nodeCount += bridge[i] ? 2 : 1;
    function node(x, dir) { return bridge[x] && (dir & 1) ? x + N : x; }
    var lastAdded = [[], []];
    function add(t, nd) { tree[nd] = t; inCount++; lastAdded[t].push(nd); }
    seeds.forEach(function (s, t) { add(t, s); });
    var size = [1, seeds.length > 1 ? 1 : 0];
    var bend = o.winding === undefined ? 0.55 : o.winding;
    for (var guard = 0; guard < 4 * N && inCount < nodeCount; guard++) {
      var t = seeds.length === 1 ? 0 : (size[0] <= size[1] ? (rng.next() < 0.7 ? 0 : 1) : (rng.next() < 0.7 ? 1 : 0));
      var front = frontier(t);
      if (!front.length && seeds.length === 2) { t = 1 - t; front = frontier(t); }
      if (!front.length) break;
      var pickF;
      var bridgeF = front.filter(function (f) { return f.bridge; });
      if (bridgeF.length && rng.next() < 0.85) pickF = rng.pick(bridgeF);
      else {
        var lastNodes = lastAdded[t].slice(-2);
        var recent = front.filter(function (f) { return lastNodes.indexOf(f.from) >= 0; });
        pickF = recent.length && rng.next() < bend ? rng.pick(recent) : rng.pick(front);
      }
      var f = pickF;
      edgeSet.push([f.cell, f.dir]);
      deg[f.from]++;
      if (f.bridge) {
        var pass = node(f.to, f.dir), beyond = f.beyond;
        add(t, pass);
        deg[pass] = 2;
        edgeSet.push([f.to, f.dir]);
        add(t, beyond);
        deg[beyond] = 1;
        size[t] += 2;
      } else {
        add(t, f.to);
        deg[f.to] = 1;
        size[t]++;
      }
    }
    function frontier(t) {
      var out = [];
      for (var nd = 0; nd < 2 * N; nd++) {
        if (tree[nd] !== t || nd >= N) continue;
        var x3 = nd;
        if (bridge[x3]) continue;
        if (deg[nd] >= 3) continue;
        var nb3 = nbrs(x3);
        for (var dir = 0; dir < 4; dir++) {
          var to = nb3[dir];
          if (to < 0 || blocked[to]) continue;
          if (bridge[to]) {
            var pass = node(to, dir);
            if (tree[pass] >= 0) continue;
            var beyond = nbrs(to)[dir];
            if (beyond < 0 || blocked[beyond] || tree[beyond] >= 0) continue;
            out.push({ from: nd, cell: x3, dir: dir, to: to, bridge: true, beyond: beyond });
          } else if (tree[to] < 0) {
            out.push({ from: nd, cell: x3, dir: dir, to: to, bridge: false });
          }
        }
      }
      return out;
    }
    if (inCount < nodeCount) return null;
    // Masks, kinds and colours.
    var sol = new Array(N).fill(0);
    edgeSet.forEach(function (ed) {
      var x4 = ed[0], dir = ed[1], to = nbrs(x4)[dir];
      sol[x4] |= BIT[dir];
      sol[to] |= BIT[(dir + 2) & 3];
    });
    var kinds = '', cols = '';
    for (i = 0; i < N; i++) {
      if (blocked[i]) { kinds += 'O'; cols += '.'; continue; }
      if (bridge[i]) { sol[i] = 15; kinds += 'X'; cols += '.'; continue; }
      var si = seeds.indexOf(i);
      if (si >= 0 && sol[i] === 0) return null;
      var kd = kindOf(sol[i], si >= 0);
      if (kd === 'O' || kd === 'X') return null;
      kinds += kd;
      cols += si >= 0 || kd === 'B' ? String(o.seeds === 2 ? tree[i] : 0) : '.';
    }
    var p = { id: '', w: w, h: h, k: kinds, c: cols, sol: sol, start: sol.slice(), pins: [] };
    // Unique: while a second edge set exists, nail one square that tells the two apart.
    var maxPins = Math.floor((o.maxPinFrac || 0.15) * N);
    for (var it = 0; it < 60; it++) {
      delete p._prep;
      var res = countSolutions(p, 2, o.budget || 60000);
      if (!res.complete) return null;
      if (res.count === 1) break;
      if (res.count === 0) return null;
      var diff = [];
      res.solutions.forEach(function (s) {
        for (var q = 0; q < N; q++) if (s[q] !== sol[q] && !p.pins.includes(q) && diff.indexOf(q) < 0) diff.push(q);
      });
      if (!diff.length) return null;
      p.pins.push(rng.pick(diff));
      p.pins.sort(function (a1, b1) { return a1 - b1; });
      if (p.pins.length > maxPins) return null;
    }
    delete p._prep;
    if (countSolutions(p, 2, o.budget || 60000).count !== 1) return null;
    scramble(p, o.wrong, rng);
    var gr = grade(p);
    if (o.noTrials && gr.trials) return null;
    p.grade = gr.grade;
    p.deep = gr.deep;
    p.trials = gr.trials;
    return p;
  }

  // Turn the turnable squares away from the answer. spec: 'n:K' exactly K wrong, 'frac:F' that share
  // wrong, 'min:F' at least that share wrong (the rest at random). Pins and fixed squares stay right.
  function scramble(p, spec, rng) {
    var P = prep(p), N = P.N, i, turn = [];
    for (i = 0; i < N; i++) if (!P.fixed[i]) turn.push(i);
    var part = String(spec || 'min:0.6').split(':'), T = turn.length, wrongN;
    if (part[0] === 'n') wrongN = +part[1];
    else if (part[0] === 'frac') wrongN = Math.round(T * +part[1]);
    else { var lo = Math.ceil(T * +part[1]); wrongN = lo + rng.int(Math.max(1, T - lo + 1)); }
    wrongN = Math.max(1, Math.min(T, wrongN));
    var start = p.sol.slice();
    rng.shuffle(turn.slice()).slice(0, wrongN).forEach(function (x) {
      var alts = distinctRots(p.sol[x]).filter(function (m) { return m !== p.sol[x]; });
      start[x] = rng.pick(alts);
    });
    p.start = start;
    return p;
  }

  function wrongCount(p) {
    var P = prep(p), n = 0;
    for (var i = 0; i < P.N; i++) if (!P.fixed[i] && p.start[i] !== p.sol[i]) n++;
    return n;
  }
  function turnableCount(p) {
    var P = prep(p), n = 0;
    for (var i = 0; i < P.N; i++) if (!P.fixed[i]) n++;
    return n;
  }

  // ---------- daily puzzle ----------
  function weekday(date) {
    var a = date.split('-');
    return new Date(Date.UTC(+a[0], +a[1] - 1, +a[2])).getUTCDay();
  }
  function localDate(d) {
    return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  }
  // Sunday .. Saturday: Mon/Tue 5x5, Wed-Fri 6x6, Sat/Sun 6x7 with two seeds.
  var DAILY = [
    { w: 6, h: 7, seeds: 2, pebbles: [0, 2], bridges: [0, 1] },
    { w: 5, h: 5, seeds: 1, pebbles: [0, 1], bridges: [0, 0] },
    { w: 5, h: 5, seeds: 1, pebbles: [0, 1], bridges: [0, 0] },
    { w: 6, h: 6, seeds: 1, pebbles: [1, 3], bridges: [0, 0] },
    { w: 6, h: 6, seeds: 1, pebbles: [0, 2], bridges: [0, 1] },
    { w: 6, h: 6, seeds: 2, pebbles: [0, 2], bridges: [0, 0] },
    { w: 6, h: 7, seeds: 2, pebbles: [0, 2], bridges: [1, 2] }
  ];
  function daily(date) {
    var s = DAILY[weekday(date)];
    var p = generate({ seed: 'rootlace-daily:' + date, w: s.w, h: s.h, seeds: s.seeds, pebbles: s.pebbles,
      bridges: s.bridges, wrong: 'min:0.6', maxPinFrac: 0.15, budget: 60000, attempts: 2000, noTrials: true });
    p.id = 'daily-' + date;
    return p;
  }

  // ---------- hint ----------
  // The square to put right: a wrong square next to a joined (glowing) one first, else the first wrong one.
  function nextHint(p, rot) {
    var P = prep(p), res = check(p, rot), best = -1, bestScore = -1;
    for (var i = 0; i < P.N; i++) {
      if (P.fixed[i] || rot[i] === p.sol[i]) continue;
      var score = 0;
      for (var d = 0; d < 4; d++) {
        var b = P.nbr[i * 4 + d];
        if (b >= 0 && res.glow[b] >= 0) score += 2;
        if (b >= 0 && (P.fixed[b] || rot[b] === p.sol[b])) score += 1;
      }
      if (score > bestScore) { bestScore = score; best = i; }
    }
    return best < 0 ? null : { cell: best, mask: p.sol[best] };
  }

  return {
    DR: DR, DC: DC, BIT: BIT, GOLD: GOLD, VIOLET: VIOLET, Rng: Rng, rotCW: rotCW, rotCCW: rotCCW, rotate: rotate,
    distinctRots: distinctRots, turnsBetween: turnsBetween, kindOf: kindOf, prep: prep, nodeOf: nodeOf,
    check: check, countSolutions: countSolutions, grade: grade, generate: generate, wrongCount: wrongCount,
    turnableCount: turnableCount, daily: daily, DAILY: DAILY, weekday: weekday, localDate: localDate,
    nextHint: nextHint, scramble: scramble, isPebble: isPebble, isBridge: isBridge
  };
});
