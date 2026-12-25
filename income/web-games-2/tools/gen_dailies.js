#!/usr/bin/env node
/* Adapted from income/puzzle-web-games/tools/gen_dailies.js (2026-12-06). */
/* Writes <game>/js/dailies.js for a build: the daily puzzle of DAYS consecutive dates from START,
   so the game opens a daily puzzle at once instead of making it on the device. The game checks
   every entry before using it (Rootlace: RL.check on the stored answer; Bargeway: the stored
   shortest solution replayed to the gate).
   Rootlace entry: [w, h, kinds, colours, solution, start, pins]
   Bargeway entry: [n, gate, winch, posts, pieces, start, par, solution]
   Usage: node tools/gen_dailies.js --game rootlace|bargeway --start YYYY-MM-DD --days N --out FILE
   Prints one JSON line: {game, start, days, bytes, worst_ms, mean_ms}. */
'use strict';
const fs = require('fs');
const path = require('path');

const argv = process.argv.slice(2);
function arg(name) { const i = argv.indexOf(name); return i >= 0 ? argv[i + 1] : null; }
const game = arg('--game');
const start = arg('--start');
const days = +arg('--days');
const out = arg('--out');
if (!/^(rootlace|bargeway)$/.test(game || '') || !/^\d{4}-\d{2}-\d{2}$/.test(start || '') ||
    !(days >= 1 && days <= 2000) || !out) {
  console.error('usage: node tools/gen_dailies.js --game rootlace|bargeway --start YYYY-MM-DD --days N --out FILE');
  process.exit(2);
}
const E = require(path.join(__dirname, '..', game, 'game', 'js', 'engine.js'));

function entry(d) {
  if (game === 'rootlace') {
    const p = E.daily(d);
    if (!E.check(p, p.sol).solved || E.check(p, p.start).solved) return null;
    return [p.w, p.h, p.k, p.c, p.sol, p.start, p.pins || []];
  }
  const L = E.daily(d);
  let s = L.start.slice();
  for (const mv of L.sol) {
    if (!E.legalMove(L, s, mv)) return null;
    s = E.applyMove(L, s, mv);
  }
  if (L.sol.length !== L.par || !E.isGoal(L, s) || E.isGoal(L, L.start)) return null;
  return [L.n, L.gate, L.winch, L.posts, L.pieces, L.start, L.par, L.sol];
}

const lines = [];
let t = Date.UTC(+start.slice(0, 4), +start.slice(5, 7) - 1, +start.slice(8, 10));
let worst = 0, total = 0;
for (let i = 0; i < days; i++, t += 86400000) {
  const d = new Date(t).toISOString().slice(0, 10);
  const t0 = process.hrtime.bigint();
  const e = entry(d);
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  worst = Math.max(worst, ms);
  total += ms;
  if (!e) {
    console.error('daily puzzle failed for ' + d);
    process.exit(1);
  }
  lines.push(JSON.stringify(e));
}
const text = '/* Written by tools/build.py (tools/gen_dailies.js): the daily puzzle for ' + days +
  ' days from ' + start + '. Do not edit by hand. */\nvar GAME_DAILIES = {"start":"' + start + '","days":[\n' +
  lines.join(',\n') + '\n]};\n';
fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
fs.writeFileSync(out, text);
console.log(JSON.stringify({ game, start, days, bytes: Buffer.byteLength(text), worst_ms: Math.round(worst),
  mean_ms: Math.round(total / days) }));
