#!/usr/bin/env node
/* Test helper: runs the games' JS engines in Node on data sent by the Python tests.
   Usage: node tests/js_probe.js < request.json   (prints one JSON value)
   Requests:
     {"op": "rl-check", "levels": [...]}            -> [{sol, start, wrong, turnable}] (RL.check, RL.wrongCount)
     {"op": "bw-hint", "items": [{"level": L, "anchors": [...]}]} -> [[piece, dir, dist] | null] (BW.nextMove)
     {"op": "bw-canon", "levels": [...]}            -> [canonical key] (BW.canonical)
     {"op": "daily", "game": "rootlace"|"bargeway", "dates": [...]} -> [puzzle JSON string] (E.daily) */
'use strict';
const path = require('path');

const req = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const engine = (game) => require(path.join(__dirname, '..', game, 'game', 'js', 'engine.js'));
let out;
if (req.op === 'rl-check') {
  const RL = engine('rootlace');
  out = req.levels.map((p) => ({
    sol: RL.check(p, p.sol).solved,
    start: RL.check(p, p.start).solved,
    wrong: RL.wrongCount(p),
    turnable: RL.turnableCount(p),
  }));
} else if (req.op === 'bw-hint') {
  const BW = engine('bargeway');
  out = req.items.map((it) => BW.nextMove(it.level, it.anchors));
} else if (req.op === 'bw-canon') {
  const BW = engine('bargeway');
  out = req.levels.map((L) => BW.canonical(L));
} else if (req.op === 'daily') {
  const E = engine(req.game);
  out = req.dates.map((d) => {
    const p = E.daily(d);
    return JSON.stringify(req.game === 'rootlace'
      ? [p.w, p.h, p.k, p.c, p.sol, p.start, p.pins || []]
      : [p.n, p.gate, p.winch, p.posts, p.pieces, p.start, p.par, p.sol]);
  });
} else {
  throw new Error('unknown op ' + req.op);
}
process.stdout.write(JSON.stringify(out));
