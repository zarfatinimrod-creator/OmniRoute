#!/usr/bin/env node
/* Writes js/dailies.js: the daily puzzle Q.daily(date) for DAYS consecutive dates from START, so
   the game opens a daily puzzle at once instead of making it on the device (up to a second or two
   on a slow phone). Each entry is [size, doors, marks, solution]; the game rebuilds rows and
   columns from the solution and checks the entry with Q.check before using it.
   Usage: node tools/gen_dailies.js --start YYYY-MM-DD --days N --out FILE
   Prints one JSON line: {start, days, bytes, worst_ms}. */
'use strict';
const fs = require('fs');
const path = require('path');
const Q = require('../game/js/engine.js');

const argv = process.argv.slice(2);
function arg(name) { const i = argv.indexOf(name); return i >= 0 ? argv[i + 1] : null; }
const start = arg('--start');
const days = +arg('--days');
const out = arg('--out');
if (!/^\d{4}-\d{2}-\d{2}$/.test(start || '') || !(days >= 1 && days <= 2000) || !out) {
  console.error('usage: node tools/gen_dailies.js --start YYYY-MM-DD --days N --out FILE');
  process.exit(2);
}

const lines = [];
let t = Date.UTC(+start.slice(0, 4), +start.slice(5, 7) - 1, +start.slice(8, 10));
let worst = 0;
for (let i = 0; i < days; i++, t += 86400000) {
  const d = new Date(t).toISOString().slice(0, 10);
  const t0 = process.hrtime.bigint();
  const p = Q.daily(d);
  worst = Math.max(worst, Number(process.hrtime.bigint() - t0) / 1e6);
  if (!p || !Q.check(p, Q.pathSegments(p.solution)).solved) {
    console.error('daily puzzle failed for ' + d);
    process.exit(1);
  }
  lines.push(JSON.stringify([p.size, p.doors, p.marks, p.solution]));
}
const text = '/* Written by tools/build.py (tools/gen_dailies.js): Q.daily(date) for ' + days +
  ' days from ' + start + '. Do not edit by hand. */\nvar QPP_DAILIES = {"start":"' + start + '","days":[\n' +
  lines.join(',\n') + '\n]};\n';
fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
fs.writeFileSync(out, text);
console.log(JSON.stringify({ start, days, bytes: Buffer.byteLength(text), worst_ms: Math.round(worst) }));
