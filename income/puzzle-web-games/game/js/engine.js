/* Margin Line engine: puzzle model, rule check, solver, generator, grader and daily puzzle.
   Plain ES2017, no dependencies, no Math.random and no clock: every limit is a node count,
   so one seed gives the same puzzle on every device.
   UMD: module.exports in Node, window.QPP in the browser. */
(function (root, factory) {
  'use strict';
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.QPP = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // Directions of travel: 0 up (N), 1 right (E), 2 down (S), 3 left (W).
  var DR = [-1, 0, 1, 0];
  var DC = [0, 1, 0, -1];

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

  function Rng(seedStr) {
    this.next = mulberry32(fnv1a(String(seedStr)));
  }
  Rng.prototype.int = function (n) {
    return Math.floor(this.next() * n);
  };
  Rng.prototype.shuffle = function (a) {
    for (var i = a.length - 1; i > 0; i--) {
      var j = this.int(i + 1);
      var t = a[i];
      a[i] = a[j];
      a[j] = t;
    }
    return a;
  };

  // ---------- grid helpers ----------

  function neighbor(n, cell, d) {
    var r = (cell / n) | 0;
    var c = cell % n;
    var nr = r + DR[d];
    var nc = c + DC[d];
    if (nr < 0 || nr >= n || nc < 0 || nc >= n) return -1;
    return nr * n + nc;
  }

  function dirBetween(n, a, b) {
    var ar = (a / n) | 0, ac = a % n, br = (b / n) | 0, bc = b % n;
    for (var d = 0; d < 4; d++) {
      if (ar + DR[d] === br && ac + DC[d] === bc) return d;
    }
    return -1;
  }

  function outerSides(n, cell) {
    var r = (cell / n) | 0, c = cell % n, out = [];
    if (r === 0) out.push(0);
    if (c === n - 1) out.push(1);
    if (r === n - 1) out.push(2);
    if (c === 0) out.push(3);
    return out;
  }

  function doorCell(p, k) {
    return p.doors[k][0] * p.size + p.doors[k][1];
  }

  function markMap(p) {
    var m = {};
    (p.marks || []).forEach(function (mk) {
      m[mk[0] * p.size + mk[1]] = mk[2];
    });
    return m;
  }

  function kindOf(din, dout) {
    return din === dout ? 's' : 't';
  }

  // Kind ('t' turn or 's' straight) of every square along a path that starts at door 0.
  function pathKinds(p, path) {
    var n = p.size, kinds = [];
    for (var i = 0; i < path.length; i++) {
      var din = i === 0 ? (p.doors[0][2] + 2) % 4 : dirBetween(n, path[i - 1], path[i]);
      var dout = i === path.length - 1 ? p.doors[1][2] : dirBetween(n, path[i], path[i + 1]);
      kinds.push(kindOf(din, dout));
    }
    return kinds;
  }

  function segKey(a, b) {
    return a < b ? a + '-' + b : b + '-' + a;
  }

  function pathSegments(path) {
    var out = [];
    for (var i = 1; i < path.length; i++) out.push([path[i - 1], path[i]]);
    return out;
  }

  function lineCounts(p, path) {
    var n = p.size, rows = [], cols = [];
    for (var i = 0; i < n; i++) {
      rows.push(0);
      cols.push(0);
    }
    path.forEach(function (cell) {
      rows[(cell / n) | 0]++;
      cols[cell % n]++;
    });
    return { rows: rows, cols: cols };
  }

  // ---------- rule check (judges by the rules, never by a stored answer) ----------

  function check(p, segs) {
    var n = p.size, N = n * n, i;
    var adj = [];
    for (i = 0; i < N; i++) adj.push([]);
    var res = { solved: false, reason: '', rows: [], cols: [], deg: [], marks: [] };
    var seen = {};
    var bad = false;
    (segs || []).forEach(function (s) {
      var a = s[0], b = s[1];
      if (!(a >= 0 && a < N && b >= 0 && b < N) || dirBetween(n, a, b) < 0 || seen[segKey(a, b)]) {
        bad = true;
        return;
      }
      seen[segKey(a, b)] = true;
      adj[a].push(b);
      adj[b].push(a);
    });
    var A = doorCell(p, 0), B = doorCell(p, 1);
    var doorSide = {};
    doorSide[A] = p.doors[0][2];
    doorSide[B] = p.doors[1][2];
    for (i = 0; i < n; i++) {
      res.rows.push(0);
      res.cols.push(0);
    }
    var deg2 = 0, branch = false, open = false;
    for (i = 0; i < N; i++) {
      var d = adj[i].length + (i === A ? 1 : 0) + (i === B ? 1 : 0);
      res.deg.push(d);
      if (d > 0) {
        res.rows[(i / n) | 0]++;
        res.cols[i % n]++;
      }
      if (d > 2) branch = true;
      if (d === 1) open = true;
      if (d === 2) deg2++;
    }
    // Direction set of each square (door counts as a direction), for the mark display.
    var marks = markMap(p);
    Object.keys(marks).forEach(function (key) {
      var cell = +key, dirs = adj[cell].map(function (o) { return dirBetween(n, cell, o); });
      if (doorSide[cell] !== undefined) dirs.push(doorSide[cell]);
      var state = 'open';
      if (dirs.length === 2) {
        var straight = (dirs[0] + 2) % 4 === dirs[1];
        state = (straight ? 's' : 't') === marks[cell] ? 'ok' : 'bad';
      } else if (dirs.length > 2) {
        state = 'bad';
      }
      res.marks.push({ r: (cell / n) | 0, c: cell % n, k: marks[cell], state: state });
    });
    if (bad) { res.reason = 'bad-segment'; return res; }
    if (branch) { res.reason = 'branch'; return res; }
    if (open) { res.reason = 'open-end'; return res; }
    // Walk from door 0.
    var prev = -1, cur = A, steps = 1, path = [A];
    while (cur !== B) {
      var nxt = -1;
      for (var k = 0; k < adj[cur].length; k++) {
        if (adj[cur][k] !== prev) { nxt = adj[cur][k]; break; }
      }
      if (nxt < 0 || steps > N) { res.reason = 'broken'; return res; }
      prev = cur;
      cur = nxt;
      path.push(cur);
      steps++;
    }
    if (steps !== deg2) { res.reason = 'loop'; return res; }
    for (i = 0; i < n; i++) {
      if (res.rows[i] !== p.rows[i] || res.cols[i] !== p.cols[i]) { res.reason = 'counts'; return res; }
    }
    var kinds = pathKinds(p, path), at = {};
    path.forEach(function (cell, j) { at[cell] = j; });
    var markOk = Object.keys(marks).every(function (key) {
      return at[key] !== undefined && kinds[at[key]] === marks[key];
    });
    if (!markOk) { res.reason = 'marks'; return res; }
    res.solved = true;
    res.path = path;
    return res;
  }

  // ---------- solver: depth-first search over paths with pruning ----------

  function countSolutions(p, limit, nodeBudget) {
    limit = limit || 2;
    nodeBudget = nodeBudget || 2000000;
    var n = p.size, N = n * n, i;
    var rowLeft = p.rows.slice(), colLeft = p.cols.slice();
    var total = 0, totalC = 0;
    for (i = 0; i < n; i++) { total += rowLeft[i]; totalC += colLeft[i]; }
    var out = { count: 0, solutions: [], nodes: 0, overBudget: false };
    if (total !== totalC || total < 2) return out;
    var marks = markMap(p);
    var markCells = Object.keys(marks).map(Number);
    var A = doorCell(p, 0), B = doorCell(p, 1);
    if (A === B) return out;
    var sideB = p.doors[1][2];
    var Br = (B / n) | 0, Bc = B % n;
    var visited = new Uint8Array(N);
    var seenAt = new Int32Array(N);
    var queue = new Int32Array(N);
    var rowReach = new Int32Array(n), colReach = new Int32Array(n);
    var stamp = 0, nodes = 0, over = false;
    var path = [];
    var sols = out.solutions;

    function feasible(cur, remaining) {
      var r = (cur / n) | 0, c = cur % n;
      if (Math.abs(r - Br) + Math.abs(c - Bc) > remaining) return false;
      stamp++;
      var qh = 0, qt = 0, cnt = 0, reachB = false;
      for (var j = 0; j < n; j++) { rowReach[j] = 0; colReach[j] = 0; }
      queue[qt++] = cur;
      seenAt[cur] = stamp;
      while (qh < qt) {
        var x = queue[qh++];
        for (var d = 0; d < 4; d++) {
          var y = neighbor(n, x, d);
          if (y < 0 || seenAt[y] === stamp || visited[y]) continue;
          var yr = (y / n) | 0, yc = y % n;
          if (rowLeft[yr] === 0 || colLeft[yc] === 0) continue;
          seenAt[y] = stamp;
          rowReach[yr]++;
          colReach[yc]++;
          cnt++;
          if (y === B) { reachB = true; continue; }
          queue[qt++] = y;
        }
      }
      if (!reachB || cnt < remaining) return false;
      for (j = 0; j < n; j++) {
        if (rowReach[j] < rowLeft[j] || colReach[j] < colLeft[j]) return false;
      }
      for (j = 0; j < markCells.length; j++) {
        var m = markCells[j];
        if (!visited[m] && seenAt[m] !== stamp) return false;
      }
      return true;
    }

    function dfs(cur, din, remaining) {
      if (++nodes > nodeBudget) { over = true; return; }
      var mk = marks[cur];
      if (cur === B) {
        if (mk && kindOf(din, sideB) !== mk) return;
        for (var j = 0; j < markCells.length; j++) if (!visited[markCells[j]]) return;
        sols.push(path.slice());
        return;
      }
      for (var dout = 0; dout < 4; dout++) {
        if (dout === (din + 2) % 4) continue;
        if (mk && kindOf(din, dout) !== mk) continue;
        var nx = neighbor(n, cur, dout);
        if (nx < 0 || visited[nx]) continue;
        var nr = (nx / n) | 0, nc = nx % n;
        if (rowLeft[nr] === 0 || colLeft[nc] === 0) continue;
        if (nx === B ? remaining !== 1 : remaining <= 1) continue;
        visited[nx] = 1;
        rowLeft[nr]--;
        colLeft[nc]--;
        path.push(nx);
        if (nx === B || feasible(nx, remaining - 1)) dfs(nx, dout, remaining - 1);
        path.pop();
        visited[nx] = 0;
        rowLeft[nr]++;
        colLeft[nc]++;
        if (over || sols.length >= limit) return;
      }
    }

    visited[A] = 1;
    rowLeft[(A / n) | 0]--;
    colLeft[A % n]--;
    path.push(A);
    if (rowLeft[(A / n) | 0] >= 0 && colLeft[A % n] >= 0 && feasible(A, total - 1)) {
      dfs(A, (p.doors[0][2] + 2) % 4, total - 1);
    }
    out.count = sols.length;
    out.nodes = nodes;
    out.overBudget = over;
    return out;
  }

  // ---------- generator ----------

  function randomPath(rng, n, L, nodeLimit) {
    var N = n * n, border = [];
    for (var i = 0; i < N; i++) if (outerSides(n, i).length) border.push(i);
    var start = border[rng.int(border.length)];
    var visited = new Uint8Array(N);
    var path = [start];
    visited[start] = 1;
    var nodes = 0;
    function rec() {
      if (++nodes > nodeLimit) return false;
      var cur = path[path.length - 1];
      if (path.length === L) return cur !== start && outerSides(n, cur).length > 0;
      var dirs = rng.shuffle([0, 1, 2, 3]);
      for (var k = 0; k < 4; k++) {
        var nb = neighbor(n, cur, dirs[k]);
        if (nb < 0 || visited[nb]) continue;
        visited[nb] = 1;
        path.push(nb);
        if (rec()) return true;
        path.pop();
        visited[nb] = 0;
        if (nodes > nodeLimit) return false;
      }
      return false;
    }
    return rec() ? path : null;
  }

  function samePath(a, b) {
    if (a.length !== b.length) return false;
    for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  }

  function isUnique(p, budget) {
    var res = countSolutions(p, 2, budget);
    return !res.overBudget && res.count === 1;
  }

  function tryGenerate(seed, o) {
    var rng = new Rng(seed);
    var n = o.size, N = n * n;
    var lmin = Math.max(3, Math.ceil(o.minFrac * N));
    var lmax = Math.max(lmin, Math.floor(o.maxFrac * N));
    var L = lmin + rng.int(lmax - lmin + 1);
    var path = randomPath(rng, n, L, o.pathNodes || 20000);
    if (!path) return null;
    var A = path[0], B = path[path.length - 1];
    var sa = outerSides(n, A), sb = outerSides(n, B);
    var counts = lineCounts({ size: n }, path);
    var p = {
      id: '',
      size: n,
      doors: [
        [(A / n) | 0, A % n, sa[rng.int(sa.length)]],
        [(B / n) | 0, B % n, sb[rng.int(sb.length)]]
      ],
      rows: counts.rows,
      cols: counts.cols,
      marks: [],
      solution: path,
      grade: 0,
      seed: seed
    };
    var budget = o.nodeBudget || 400000;
    var kinds = pathKinds(p, path);
    var marked = {};
    var unique = false;
    for (var it = 0; it < 40; it++) {
      var res = countSolutions(p, 2, budget);
      if (res.overBudget || res.count === 0) return null;
      if (res.count === 1) {
        if (!samePath(res.solutions[0], path)) return null;
        unique = true;
        break;
      }
      if (o.noMarks) return null;
      var alt = samePath(res.solutions[0], path) ? res.solutions[1] : res.solutions[0];
      var altKinds = pathKinds(p, alt), altAt = {};
      alt.forEach(function (cell, j) { altAt[cell] = j; });
      var diff = [];
      for (var i = 0; i < path.length; i++) {
        var cell = path[i];
        if (marked[cell]) continue;
        var j = altAt[cell];
        if (j === undefined || altKinds[j] !== kinds[i]) diff.push(i);
      }
      if (!diff.length) return null;
      var pick = diff[rng.int(diff.length)];
      marked[path[pick]] = true;
      p.marks.push([(path[pick] / n) | 0, path[pick] % n, kinds[pick]]);
    }
    if (!unique) return null;
    // Remove marks that are not needed (hard levels keep only what makes the answer unique).
    var order = rng.shuffle(p.marks.slice());
    order.forEach(function (mk) {
      var keep = p.marks;
      p.marks = keep.filter(function (m) { return m !== mk; });
      if (!isUnique(p, budget)) p.marks = keep;
    });
    if (o.needMarks && p.marks.length === 0) return null;
    // Easy levels get extra true marks.
    var extra = o.extraMarks || 0;
    var have = {};
    p.marks.forEach(function (m) { have[m[0] * n + m[1]] = true; });
    for (var e = 0; e < extra; e++) {
      var free = [];
      for (var q = 0; q < path.length; q++) if (!have[path[q]]) free.push(q);
      if (!free.length) break;
      var f = free[rng.int(free.length)];
      have[path[f]] = true;
      p.marks.push([(path[f] / n) | 0, path[f] % n, kinds[f]]);
    }
    p.marks.sort(function (a, b) { return a[0] * n + a[1] - (b[0] * n + b[1]); });
    if (o.maxGrade) {
      p.grade = grade(p);
      if (p.grade < 0 || p.grade > o.maxGrade) return null;
    }
    return p;
  }

  // opts: seed, size, minFrac, maxFrac, extraMarks, noMarks, needMarks, nodeBudget, maxTries,
  // maxGrade (0 = do not grade)
  function generate(opts) {
    var o = {
      seed: String(opts.seed),
      size: opts.size,
      minFrac: opts.minFrac === undefined ? 0.45 : opts.minFrac,
      maxFrac: opts.maxFrac === undefined ? 0.8 : opts.maxFrac,
      extraMarks: opts.extraMarks || 0,
      noMarks: !!opts.noMarks,
      needMarks: !!opts.needMarks,
      nodeBudget: opts.nodeBudget || 400000,
      pathNodes: opts.pathNodes || 20000,
      maxGrade: opts.maxGrade || 0
    };
    var tries = opts.maxTries || 200;
    for (var k = 0; k < tries; k++) {
      var p = tryGenerate(k === 0 ? o.seed : o.seed + '#' + k, o);
      if (p) return p;
    }
    return null;
  }

  // ---------- grader: a rule-based "human" solver ----------
  // Grade = rounds of simple deductions needed, +100 for every trial step (assume, find a
  // contradiction, take the other branch), +1000 if even that stalls.

  function makeGrader(p) {
    var n = p.size, N = n * n, H = n * (n - 1), E = H + (n - 1) * n;
    var A = doorCell(p, 0), B = doorCell(p, 1);
    var doorSide = new Int8Array(N).fill(-1);
    var doorSide2 = new Int8Array(N).fill(-1);
    doorSide[A] = p.doors[0][2];
    if (doorSide[B] < 0) doorSide[B] = p.doors[1][2]; else doorSide2[B] = p.doors[1][2];
    var marks = markMap(p);
    var total = p.rows.reduce(function (s, v) { return s + v; }, 0);
    var edgeAt = []; // edgeAt[cell*4+d] = internal edge index, -1 border
    var ends = []; // ends[e] = [a, b]
    for (var cell = 0; cell < N; cell++) {
      for (var d = 0; d < 4; d++) {
        var nb = neighbor(n, cell, d), e = -1;
        if (nb >= 0) {
          var r = (cell / n) | 0, c = cell % n;
          if (d === 1) e = r * (n - 1) + c;
          else if (d === 3) e = r * (n - 1) + c - 1;
          else if (d === 2) e = H + r * n + c;
          else e = H + (r - 1) * n + c;
          ends[e] = cell < nb ? [cell, nb] : [nb, cell];
        }
        edgeAt.push(e);
      }
    }
    var lines = []; // rows then columns: list of cells and clue
    for (var i = 0; i < n; i++) {
      var rowCells = [], colCells = [];
      for (var j = 0; j < n; j++) { rowCells.push(i * n + j); colCells.push(j * n + i); }
      lines.push({ cells: rowCells, clue: p.rows[i] });
      lines.push({ cells: colCells, clue: p.cols[i] });
    }

    function fresh() {
      var st = { cs: new Int8Array(N), es: new Int8Array(E), bad: false, changed: false };
      st.cs[A] = 1;
      st.cs[B] = 1;
      return st;
    }
    function clone(st) {
      return { cs: st.cs.slice(), es: st.es.slice(), bad: false, changed: false };
    }
    function setE(st, e, v) {
      if (st.es[e] === v) return;
      if (st.es[e] !== 0) { st.bad = true; return; }
      st.es[e] = v;
      st.changed = true;
    }
    function setC(st, cell, v) {
      if (st.cs[cell] === v) return;
      if (st.cs[cell] !== 0) { st.bad = true; return; }
      st.cs[cell] = v;
      st.changed = true;
    }
    function ev(st, cell, d) {
      if (doorSide[cell] === d || doorSide2[cell] === d) return 1;
      var e = edgeAt[cell * 4 + d];
      return e < 0 ? 2 : st.es[e];
    }
    function setDir(st, cell, d, v) {
      var cur = ev(st, cell, d);
      if (cur === v) return;
      if (cur !== 0) { st.bad = true; return; }
      setE(st, edgeAt[cell * 4 + d], v);
    }

    var parent = new Int32Array(N), size = new Int32Array(N);
    var reach = new Uint8Array(N), queue = new Int32Array(N);
    function find(x) {
      while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; }
      return x;
    }

    function round(st) {
      st.changed = false;
      var cell, d, k;
      // Squares.
      for (cell = 0; cell < N && !st.bad; cell++) {
        var yes = 0, unk = 0;
        for (d = 0; d < 4; d++) {
          var v = ev(st, cell, d);
          if (v === 1) yes++; else if (v === 0) unk++;
        }
        var cs = st.cs[cell];
        if (yes > 2 || (cs === 1 && yes + unk < 2) || (cs === 2 && yes > 0)) { st.bad = true; break; }
        if (yes >= 1) setC(st, cell, 1);
        if (yes + unk < 2) setC(st, cell, 2);
        cs = st.cs[cell];
        if (yes === 2 || cs === 2) {
          for (d = 0; d < 4; d++) if (ev(st, cell, d) === 0) setDir(st, cell, d, 2);
        } else if (cs === 1 && yes + unk === 2) {
          for (d = 0; d < 4; d++) if (ev(st, cell, d) === 0) setDir(st, cell, d, 1);
        }
        var mk = marks[cell];
        if (mk) {
          setC(st, cell, 1);
          if (mk === 't') {
            for (k = 0; k < 2; k++) { // pairs (N,S) and (E,W)
              var a = ev(st, cell, k), b = ev(st, cell, k + 2);
              if (a === b && a !== 0) { st.bad = true; break; }
              if (a === 1) setDir(st, cell, k + 2, 2);
              else if (a === 2) setDir(st, cell, k + 2, 1);
              if (b === 1) setDir(st, cell, k, 2);
              else if (b === 2) setDir(st, cell, k, 1);
            }
          } else {
            for (k = 0; k < 2; k++) {
              var x1 = ev(st, cell, k), x2 = ev(st, cell, k + 2);
              var o = 1 - k;
              if (x1 === 1 || x2 === 1) {
                setDir(st, cell, k, 1); setDir(st, cell, k + 2, 1);
                setDir(st, cell, o, 2); setDir(st, cell, o + 2, 2);
              } else if (x1 === 2 || x2 === 2) {
                setDir(st, cell, k, 2); setDir(st, cell, k + 2, 2);
                setDir(st, cell, o, 1); setDir(st, cell, o + 2, 1);
              }
            }
          }
        }
      }
      // Rows and columns.
      for (k = 0; k < lines.length && !st.bad; k++) {
        var ln = lines[k], on = 0, un = 0;
        for (var q = 0; q < ln.cells.length; q++) {
          var s = st.cs[ln.cells[q]];
          if (s === 1) on++; else if (s === 0) un++;
        }
        if (on > ln.clue || on + un < ln.clue) { st.bad = true; break; }
        if (un && (on === ln.clue || on + un === ln.clue)) {
          var fill = on === ln.clue ? 2 : 1;
          for (q = 0; q < ln.cells.length; q++) if (st.cs[ln.cells[q]] === 0) setC(st, ln.cells[q], fill);
        }
      }
      if (st.bad) return;
      // No closed loop, and no early join of the two door ends.
      for (cell = 0; cell < N; cell++) { parent[cell] = cell; size[cell] = 1; }
      for (var e = 0; e < E; e++) {
        if (st.es[e] !== 1) continue;
        var ra = find(ends[e][0]), rb = find(ends[e][1]);
        if (ra === rb) { st.bad = true; return; }
        parent[ra] = rb;
        size[rb] += size[ra];
      }
      var rA = find(A), rB = find(B);
      if (rA === rB && size[rA] !== total) { st.bad = true; return; }
      // Squares the line can no longer reach from door 0 stay empty.
      reach.fill(0);
      var qh = 0, qt = 0;
      queue[qt++] = A;
      reach[A] = 1;
      while (qh < qt) {
        var x = queue[qh++];
        for (d = 0; d < 4; d++) {
          var y = neighbor(n, x, d);
          if (y < 0 || reach[y] || st.cs[y] === 2 || ev(st, x, d) === 2) continue;
          reach[y] = 1;
          queue[qt++] = y;
        }
      }
      for (cell = 0; cell < N; cell++) {
        if (reach[cell]) continue;
        if (st.cs[cell] === 1) { st.bad = true; return; }
        if (st.cs[cell] === 0) setC(st, cell, 2);
      }
      for (e = 0; e < E; e++) {
        if (st.es[e] !== 0) continue;
        var fa = find(ends[e][0]), fb = find(ends[e][1]);
        if (fa === fb) { setE(st, e, 2); continue; }
        if ((fa === rA && fb === rB) || (fa === rB && fb === rA)) {
          if (size[fa] + size[fb] !== total) setE(st, e, 2);
        }
      }
    }

    function complete(st) {
      for (var e = 0; e < E; e++) if (st.es[e] === 0) return false;
      return true;
    }
    function segsOf(st) {
      var out = [];
      for (var e = 0; e < E; e++) if (st.es[e] === 1) out.push(ends[e]);
      return out;
    }
    function settle(st, cap) {
      for (var i = 0; i < cap; i++) {
        round(st);
        if (st.bad) return -1;
        if (complete(st)) return check(p, segsOf(st)).solved ? 1 : -1;
        if (!st.changed) return 0;
      }
      return 0;
    }
    function trial(st) {
      var e, v, t;
      for (e = 0; e < E; e++) {
        if (st.es[e] !== 0) continue;
        for (v = 1; v <= 2; v++) {
          t = clone(st);
          setE(t, e, v);
          if (settle(t, 60) === -1) { setE(st, e, 3 - v); return true; }
        }
      }
      for (var cell = 0; cell < N; cell++) {
        if (st.cs[cell] !== 0) continue;
        for (v = 1; v <= 2; v++) {
          t = clone(st);
          setC(t, cell, v);
          if (settle(t, 60) === -1) { setC(st, cell, 3 - v); return true; }
        }
      }
      return false;
    }
    return { fresh: fresh, round: round, complete: complete, trial: trial, segsOf: segsOf };
  }

  function grade(p) {
    var g = makeGrader(p);
    var st = g.fresh();
    var rounds = 0, trials = 0, stuck = 0;
    while (!g.complete(st) && rounds < 400) {
      g.round(st);
      if (st.bad) return -1;
      if (st.changed) { rounds++; continue; }
      if (!g.trial(st)) { stuck = 1; break; }
      trials++;
      if (st.bad) return -1;
    }
    if (!stuck && !check(p, g.segsOf(st)).solved) return -1;
    return rounds + 100 * trials + 1000 * stuck;
  }

  // ---------- daily puzzle ----------

  var DAILY_SIZES = [7, 5, 5, 6, 6, 6, 7]; // by UTC weekday of the date string: Sun..Sat

  function weekday(dateStr) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateStr);
    if (!m) throw new Error('date must be YYYY-MM-DD');
    return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])).getUTCDay();
  }

  function daily(dateStr) {
    var p = generate({
      seed: 'margin-line-daily:' + dateStr,
      size: DAILY_SIZES[weekday(dateStr)],
      minFrac: 0.5,
      maxFrac: 0.75,
      nodeBudget: 300000,
      maxGrade: 999,
      maxTries: 100
    });
    if (p) p.id = 'daily-' + dateStr;
    return p;
  }

  function localDate(d) {
    var y = d.getFullYear(), m = d.getMonth() + 1, day = d.getDate();
    return y + '-' + (m < 10 ? '0' : '') + m + '-' + (day < 10 ? '0' : '') + day;
  }

  // Next hint: remove a wrong piece if there is one, else the first missing solution piece
  // walking from door 0 (it always touches the door or a correct piece already drawn).
  function nextHint(p, segs) {
    var sol = {}, path = p.solution;
    for (var i = 1; i < path.length; i++) sol[segKey(path[i - 1], path[i])] = true;
    for (var k = 0; k < segs.length; k++) {
      if (!sol[segKey(segs[k][0], segs[k][1])]) return { type: 'remove', seg: [segs[k][0], segs[k][1]] };
    }
    var have = {};
    segs.forEach(function (s) { have[segKey(s[0], s[1])] = true; });
    for (i = 1; i < path.length; i++) {
      if (!have[segKey(path[i - 1], path[i])]) return { type: 'add', seg: [path[i - 1], path[i]] };
    }
    return null;
  }

  return {
    version: 1,
    DR: DR,
    DC: DC,
    fnv1a: fnv1a,
    Rng: Rng,
    neighbor: neighbor,
    dirBetween: dirBetween,
    outerSides: outerSides,
    doorCell: doorCell,
    pathKinds: pathKinds,
    pathSegments: pathSegments,
    segKey: segKey,
    lineCounts: lineCounts,
    check: check,
    countSolutions: countSolutions,
    generate: generate,
    grade: grade,
    daily: daily,
    weekday: weekday,
    localDate: localDate,
    nextHint: nextHint,
    DAILY_SIZES: DAILY_SIZES
  };
});
