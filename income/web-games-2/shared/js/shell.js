/* Adapted from income/puzzle-web-games/game/js/ui.js (2026-12-06).
   The shared shell of both games: screens, saving, undo, the hint economy, daily puzzles, ads and the
   portal glue, the frame loop and the test API. The game's own js/ui.js defines window.GAME (board
   drawing and input) before this file loads; this file gives it window.SHELL.
   Depends on GAME, GAME_LEVELS, QStore, QAudio, QPP_PORTAL, GAME_CONFIG. */
(function () {
  'use strict';
  var GAME = window.GAME;
  var DATA = GAME.levels;
  var LEVELS = DATA.levels;
  var CHAPTERS = DATA.chapters;
  var CFG = window.GAME_CONFIG || { version: 'dev', target: 'itch' };
  var portal = window.QPP_PORTAL;
  var params = new URLSearchParams(location.search);
  var CAPTURE = params.get('capture');
  var REDUCED = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var LAND_GAP = 32; // gap between board and side column in landscape (#app.land gap in base.css)
  var HINT_COOLDOWN = 60000;
  var OPEN_AFTER = 8; // a chapter opens after 8 of the 12 levels before it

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
  function pad2(n) { return ('0' + n).slice(-2); }
  function localDate(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  function prevDate(d) {
    var p = d.split('-');
    var t = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]) - 86400000);
    return t.getUTCFullYear() + '-' + pad2(t.getUTCMonth() + 1) + '-' + pad2(t.getUTCDate());
  }
  function today() { return params.get('date') || localDate(new Date()); }

  // ---------- save ----------
  var save = null;
  function defaults() {
    return { v: 1, cur: 1, solved: {}, daily: {}, streak: { last: '', n: 0 }, board: null, settings: { sound: true, music: true } };
  }
  var saveTimer = 0;
  function persist(immediately) {
    clearTimeout(saveTimer);
    if (immediately) { writeSave(); return; }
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
  function chapterOpen(ci) { return ci === 0 || solvedIn(ci - 1) >= OPEN_AFTER; }
  // First unsolved level in an open chapter, searching from `from` and wrapping; 0 if there is none.
  function nextCur(from) {
    for (var k = 0; k < LEVELS.length; k++) {
      var id = ((from - 1 + k) % LEVELS.length) + 1;
      if (!save.solved[id] && chapterOpen(LEVELS[id - 1].ch)) return id;
    }
    return 0;
  }
  function streakNow() {
    var t = today();
    return save.streak.last === t || save.streak.last === prevDate(t) ? save.streak.n : 0;
  }

  // ---------- puzzle state (the board itself lives in GAME) ----------
  var G = { mode: 'level', id: 1, date: '', p: null, undo: [], hints: 0, lastHint: -Infinity, elapsed: 0, solved: false, cardAt: 0, cardTime: 0 };
  var view = { w: 0, h: 0, dpr: 1 };
  var screen = 'game';
  var stack = [];
  var adActive = false, adShown = false;

  function pushUndo(snap) {
    G.undo.push(snap);
    if (G.undo.length > 1000) G.undo.shift();
  }
  function boardKey() { return G.mode === 'daily' ? 'D' + G.date : 'L' + G.id; }
  function storeBoard() {
    // hd: wall-clock time when the hint wait ends, so a reload does not reset the cooldown.
    var w = G.p ? hintWait() : 0;
    save.board = { k: boardKey(), b: GAME.boardData(), t: Math.round(G.elapsed), h: G.hints, hd: w > 0 ? Date.now() + w : 0 };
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
    G.undo = [];
    G.hints = 0;
    G.lastHint = -Infinity;
    G.elapsed = 0;
    G.solved = false;
    G.cardAt = 0;
    $('card').hidden = true;
    var b = save.board, saved = null;
    if (b && b.k === boardKey()) {
      saved = b.b || null;
      G.elapsed = b.t || 0;
      G.hints = b.h || 0;
      if (G.hints) {
        var left = Math.min(HINT_COOLDOWN, Math.max(0, (b.hd || 0) - Date.now()));
        G.lastHint = now() - (HINT_COOLDOWN - left);
      }
    }
    GAME.begin(G.p, saved, { mode: mode, id: G.id, date: G.date });
    storeBoard();
    $('lv-title').textContent = mode === 'level' ? 'Level ' + G.id : 'Daily puzzle';
    $('lv-sub').textContent = GAME.subtitle(G.p, mode === 'level' ? CHAPTERS[G.p.ch].name : '');
    G.solved = GAME.isSolved();
    setTip();
    layout();
    draw();
    updateStat();
    updateHintButton();
  }

  // Daily puzzles: the build writes js/dailies.js for a year ahead, so the puzzle opens at once. A
  // date outside that table is made on the device (up to a few seconds on a slow phone), behind a
  // short message; see withDaily().
  var dailyCache = {};
  function dailyPuzzle(date) {
    if (!dailyCache[date]) dailyCache[date] = GAME.dailyFromTable(date) || GAME.dailyMake(date);
    return dailyCache[date];
  }
  function withDaily(date, fn) {
    if (dailyCache[date] || (dailyCache[date] = GAME.dailyFromTable(date))) { fn(); return; }
    $('blocker-text').textContent = GAME.makingText;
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
      else t = GAME.tips[G.id] || '';
    }
    if ($('tip').textContent !== t) $('tip').textContent = t;
  }

  // ---------- layout and drawing ----------
  function layout() {
    if (!G.p) return; // nothing open yet (title screen Play opens the puzzle right after)
    var W = window.innerWidth, H = window.innerHeight, land = W > H;
    app.classList.toggle('land', land);
    canvas.style.width = '1px';
    canvas.style.height = '1px';
    // In landscape the stage shrinks to the board, so the board and the side column sit together as
    // one centred group (base.css); the room for the board is what the column and the gap leave.
    var sw = land ? W - $('side').offsetWidth - LAND_GAP : stage.clientWidth, sh = stage.clientHeight;
    var size = GAME.layout(Math.max(80, sw - 16), Math.max(80, sh - 8), land);
    view.w = size.w;
    view.h = size.h;
    view.dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.style.width = view.w + 'px';
    canvas.style.height = view.h + 'px';
    canvas.width = Math.round(view.w * view.dpr);
    canvas.height = Math.round(view.h * view.dpr);
  }
  function draw() {
    if (!G.p) return;
    ctx.setTransform(view.dpr, 0, 0, view.dpr, 0, 0);
    ctx.clearRect(0, 0, view.w, view.h);
    GAME.draw(ctx, now());
  }
  var lastStat = null;
  function updateStat() {
    var s = G.p ? GAME.stat() : ['', ''];
    var key = s.join('|');
    if (key === lastStat) return;
    lastStat = key;
    $('stat-a').textContent = s[0];
    $('stat-b').textContent = s[1];
  }

  // ---------- frame loop ----------
  var lastFrame = 0;
  function frame() {
    var t = now();
    var dt = lastFrame ? t - lastFrame : 0;
    lastFrame = t;
    if (screen === 'game' && !G.solved && !adActive && $('dlg').hidden && !document.hidden && G.p) {
      G.elapsed += CAPTURE ? dt : Math.min(dt, 1000);
    }
    if (screen === 'game' && G.p && GAME.animating(t)) draw();
    if (G.p) updateStat();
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
    return screen === 'game' && !adActive && $('dlg').hidden && $('card').hidden && !G.solved && !!G.p;
  }
  // GAME calls commit(snapshotBefore) after every move it made.
  function commit(before) {
    if (before !== undefined && before !== null) pushUndo(before);
    afterEdit();
  }
  function afterEdit() {
    storeBoard();
    updateStat();
    if (!G.solved && GAME.isSolved()) onSolved();
    draw();
  }
  function undo() {
    if (!inGameInput() || !G.undo.length) return;
    GAME.restore(G.undo.pop());
    window.QAudio.play('undo');
    storeBoard();
    updateStat();
    draw();
  }
  function restart() {
    if (!inGameInput()) return;
    var d = GAME.restartDialog;
    dialog(d.title, d.text, [
      { label: d.ok, primary: true, fn: function () {
        pushUndo(GAME.snapshot());
        GAME.reset();
        window.QAudio.play('undo');
        storeBoard();
        updateStat();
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
    var before = GAME.snapshot();
    var res = GAME.hint();
    if (!res) return;
    pushUndo(before);
    G.hints++;
    G.lastHint = now();
    if (typeof res === 'string') setTip(res);
    afterEdit();
  }
  function onHint() {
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
      buttons.push({ label: VIDEO_ICON + 'Watch a short ad for a hint now', html: true, primary: true, up: true, fn: function () {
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
  function better(prev, cur) {
    if (!prev) return cur;
    var out = {};
    Object.keys(cur).forEach(function (k) { out[k] = typeof prev[k] === 'number' ? Math.min(prev[k], cur[k]) : cur[k]; });
    return out;
  }
  function onSolved() {
    G.solved = true;
    var t = Math.round(G.elapsed / 1000);
    var rec = { t: t, h: G.hints };
    var extra = GAME.record ? GAME.record() : {};
    Object.keys(extra).forEach(function (k) { rec[k] = extra[k]; });
    var chapterDone = false;
    if (G.mode === 'level') {
      var ch = G.p.ch, before = solvedIn(ch);
      save.solved[G.id] = better(save.solved[G.id], rec);
      if (before < CHAPTERS[ch].count && solvedIn(ch) === CHAPTERS[ch].count) chapterDone = true;
      var nc = nextCur(G.id < LEVELS.length ? G.id + 1 : 1);
      if (nc) save.cur = nc;
    } else if (!save.daily[G.date]) {
      save.daily[G.date] = rec;
      if (save.streak.last !== G.date) {
        save.streak.n = save.streak.last === prevDate(G.date) ? save.streak.n + 1 : 1;
        save.streak.last = G.date;
      }
    }
    save.board = null;
    persist(true);
    portal.gameplayStop();
    window.QAudio.play('solve');
    if (chapterDone) portal.happytime();
    setTip();
    G.cardAt = now() + (REDUCED ? 500 : GAME.cardDelay);
    G.cardTime = t;
  }

  function showCard(t) {
    var lines = (GAME.cardLines ? GAME.cardLines() : []).slice();
    lines.push('Time ' + fmtTime(t * 1000));
    lines.push(G.hints ? 'Hints used: ' + G.hints : 'No hints');
    var next = $('b-next');
    if (G.mode === 'level') {
      $('c-title').textContent = 'Level ' + G.id + ' solved';
      next.textContent = G.id < LEVELS.length ? 'Next level' : 'Levels';
    } else {
      $('c-title').textContent = 'Daily puzzle solved';
      var s = streakNow();
      lines.push('Solved ' + s + (s === 1 ? ' day' : ' days') + ' in a row');
      next.textContent = 'Menu';
    }
    $('b-card-levels').textContent = 'Levels';
    $('c-lines').innerHTML = '';
    lines.forEach(function (l, i) {
      if (i) $('c-lines').appendChild(document.createElement('br'));
      $('c-lines').appendChild(document.createTextNode(l));
    });
    var badge = $('c-badge');
    var bc = badge.getContext('2d');
    bc.setTransform(1, 0, 0, 1, 0, 0);
    bc.clearRect(0, 0, badge.width, badge.height);
    bc.setTransform(badge.width / 64, 0, 0, badge.height / 64, 0, 0);
    badge.hidden = !GAME.badge(bc, G.hints);
    $('card').hidden = false;
  }

  function onNext(viaPointer) {
    $('card').hidden = true;
    if (G.mode === 'daily') { show('menu', true); return; }
    var nextId = G.id + 1;
    if (nextId > LEVELS.length) { show('levels', true); return; }
    var go = function () {
      var ci = LEVELS[nextId - 1].ch;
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

  // ---------- ads ----------
  var adHooks = {
    start: function () {
      adShown = true;
      if (adActive) return;
      adActive = true;
      portal.gameplayStop();
      window.QAudio.setAdMute(true);
      if (GAME.cancelInput) GAME.cancelInput();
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
    if (G.p && screen === 'game' && !G.solved && $('dlg').hidden && $('card').hidden && !adActive) portal.gameplayStart();
  }

  // ---------- dialogs and screens ----------
  var dlgKind = '';
  function dialog(title, text, buttons, kind) {
    dlgKind = kind || '';
    if (GAME.cancelInput) GAME.cancelInput();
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
        window.QAudio.play('click');
        b.fn();
      };
      if (b.up) {
        // Ads may only start from a real pointer gesture; Enter or Space on this button closes the panel.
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

  var levelsTab = 0;
  function show(name, replace) {
    if (!replace && screen !== name) stack.push(screen);
    screen = name;
    ['title', 'menu', 'levels', 'daily', 'howto', 'about'].forEach(function (s) {
      $('s-' + s).hidden = s !== name;
    });
    if (name === 'game') {
      app.classList.remove('hide-until-ready');
      layout();
      draw();
      resumePlay();
    } else {
      portal.gameplayStop();
      if (GAME.cancelInput) GAME.cancelInput();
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
    var ch = CHAPTERS[levelsTab], open = chapterOpen(levelsTab);
    $('ch-name').textContent = ch.name;
    $('ch-count').textContent = 'Chapter ' + (levelsTab + 1) + ' of ' + CHAPTERS.length + (open ? '' : ', locked');
    $('ch-prev').disabled = levelsTab === 0;
    $('ch-next').disabled = levelsTab === CHAPTERS.length - 1;
    $('ch-info').textContent = open
      ? GAME.chapterInfo(levelsTab) + ' Solved ' + solvedIn(levelsTab) + ' of ' + ch.count + '.'
      : 'Solve ' + OPEN_AFTER + ' levels in ' + CHAPTERS[levelsTab - 1].name + ' to open ' + ch.name + ' (' + solvedIn(levelsTab - 1) + ' of ' + OPEN_AFTER + ' so far).';
    var grid = $('grid');
    grid.innerHTML = '';
    for (var id = ch.first; id < ch.first + ch.count; id++) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'lv' + (save.solved[id] ? ' done' : '') + (id === save.cur ? ' current' : '');
      b.textContent = String(id);
      b.disabled = !open;
      b.setAttribute('aria-label', 'Level ' + id + (save.solved[id] ? ', solved' : ''));
      (function (lid) {
        b.addEventListener('click', function () {
          window.QAudio.play('click');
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
  function weekday(d) {
    var p = d.split('-');
    return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])).getUTCDay();
  }
  function renderDaily() {
    var d = today(), p = d.split('-');
    $('d-date').textContent = DAYS[weekday(d)] + ' ' + (+p[2]) + ' ' + MONTHS[+p[1] - 1] + ' ' + p[0];
    $('d-size').textContent = GAME.dailyInfo(d) + ' A new puzzle every day, made from the date.';
    var s = streakNow();
    $('d-streak').textContent = 'Solved ' + s + (s === 1 ? ' day' : ' days') + ' in a row.';
    $('b-daily-play').textContent = save.daily[d] ? 'Solved today. Open again' : "Play today's puzzle";
  }

  var howStep = 0, howStart = 0;
  function renderHowto() {
    howStart = now();
    $('howto-text').textContent = GAME.howto.text[howStep];
    $('howto-step').textContent = howStep + 1 + ' of 3';
    $('b-how-prev').disabled = howStep === 0;
    $('b-how-next').textContent = howStep === 2 ? 'Done' : 'Next';
    var cv = $('howto-canvas');
    cv.style.width = '1px';
    cv.style.height = '1px';
    var panel = cv.parentNode;
    var free = window.innerHeight - 24 - (panel.offsetHeight - cv.offsetHeight);
    var size = GAME.howto.fit(Math.max(60, panel.clientWidth - 4), Math.max(60, free));
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    cv.style.width = size.w + 'px';
    cv.style.height = size.h + 'px';
    cv.width = Math.round(size.w * dpr);
    cv.height = Math.round(size.h * dpr);
    cv._v = { w: size.w, h: size.h, dpr: dpr };
    howtoFrame();
  }
  function howtoFrame() {
    var cv = $('howto-canvas'), v = cv._v;
    if (!v) return;
    var c = cv.getContext('2d');
    c.setTransform(v.dpr, 0, 0, v.dpr, 0, 0);
    c.clearRect(0, 0, v.w, v.h);
    GAME.howto.frame(c, v.w, v.h, howStep, REDUCED ? 1e9 : now() - howStart);
  }

  // ---------- input ----------
  function tap(el, fn, dropFocus) {
    el.addEventListener('click', function (e) {
      window.QAudio.unlock();
      window.QAudio.play('click');
      fn(e);
      if (dropFocus && e.detail > 0) el.blur();
    });
  }
  function tapUp(el, fn) {
    el.addEventListener('pointerup', function (e) {
      e.preventDefault();
      window.QAudio.unlock();
      window.QAudio.play('click');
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
  function canvasPoint(e) {
    var r = canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }
  var pointerId = null;
  canvas.addEventListener('pointerdown', function (e) {
    window.QAudio.unlock();
    if (!inGameInput() || pointerId !== null) return;
    e.preventDefault();
    var pt = canvasPoint(e);
    if (!GAME.pointerDown(pt.x, pt.y, e)) return;
    pointerId = e.pointerId;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* old browsers */ }
    draw();
  });
  canvas.addEventListener('pointermove', function (e) {
    if (e.pointerId !== pointerId) return;
    var pt = canvasPoint(e);
    GAME.pointerMove(pt.x, pt.y, e);
    draw();
  });
  function endPointer(e, cancelled) {
    window.QAudio.unlock();
    if (e.pointerId !== pointerId) return;
    pointerId = null;
    var pt = canvasPoint(e);
    GAME.pointerUp(pt.x, pt.y, e, cancelled || !inGameInput());
    draw();
  }
  canvas.addEventListener('pointerup', function (e) { endPointer(e, false); });
  canvas.addEventListener('pointercancel', function (e) { endPointer(e, true); });
  canvas.addEventListener('contextmenu', function (e) { e.preventDefault(); });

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
  tap($('ch-prev'), function () { if (levelsTab > 0) { levelsTab--; renderLevels(); } });
  tap($('ch-next'), function () { if (levelsTab < CHAPTERS.length - 1) { levelsTab++; renderLevels(); } });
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
    if (G.mode === 'level') levelsTab = G.p.ch;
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

  // Keys: never Escape or Tab (focus traps inside portal frames).
  document.addEventListener('keydown', function (e) {
    window.QAudio.unlock();
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (!inGameInput()) return;
    var k = e.key;
    var lower = k.length === 1 ? k.toLowerCase() : k;
    if ((k === ' ' || k === 'Enter') && document.activeElement && document.activeElement.tagName === 'BUTTON') return;
    if (lower === 'z') { e.preventDefault(); undo(); return; }
    if (lower === 'h') { e.preventDefault(); onHint(); return; }
    if (lower === 'r') { e.preventDefault(); restart(); return; }
    if (GAME.key(lower, e)) { e.preventDefault(); draw(); }
  });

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

  // ---------- what the game may call ----------
  window.SHELL = {
    now: now,
    commit: commit,
    sound: function (name) { window.QAudio.play(name); },
    tip: setTip,
    redraw: draw,
    inGame: inGameInput,
    reduced: REDUCED,
    capture: CAPTURE,
    canvas: canvas,
    view: view
  };

  // ---------- store covers ----------
  function drawCover(w, h) {
    var cv = document.createElement('canvas');
    document.body.innerHTML = '';
    document.body.appendChild(cv);
    cv.style.display = 'block';
    cv.width = w;
    cv.height = h;
    GAME.cover(cv.getContext('2d'), w, h);
    document.title = 'cover-ready';
    window.__coverReady = true;
  }

  // ---------- test API (used by tools/verify.js and tools/capture.js) ----------
  var api = {
    ready: false,
    screen: function () { return screen; },
    level: function () { return G.mode === 'level' ? G.id : 'daily-' + G.date; },
    puzzle: function () { return JSON.parse(JSON.stringify(G.p)); },
    solved: function () { return G.solved; },
    board: function () { return JSON.parse(JSON.stringify(GAME.boardData())); },
    canvasRect: function () { var r = canvas.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; },
    tick: function (ms) { manualTime += ms; frame(); },
    goLevel: function (id) { stack = []; show('game', true); startPuzzle('level', id); resumePlay(); },
    goDaily: function (date) { stack = []; show('game', true); startPuzzle('daily', date || today()); resumePlay(); },
    open: function (name) { show(name); },
    setLevelsTab: function (ci) { levelsTab = ci; if (screen === 'levels') renderLevels(); },
    setHowStep: function (k) { howStep = k; renderHowto(); },
    save: function () { return JSON.parse(JSON.stringify(save)); },
    setSave: function (s) { save = s; persist(true); },
    storeKind: function () { return window.QStore.kind; },
    storeWrites: function () { return window.QStore.writes; },
    audio: function () { return window.QAudio.state(); },
    portal: function () { return { name: portal.name, ready: portal.ready, log: portal.log.slice() }; },
    hintWait: hintWait,
    hints: function () { return G.hints; },
    adActive: function () { return adActive; },
    dailyTable: function () { return GAME.dailyTableInfo(); },
    dailyFromTable: function (d) { return JSON.parse(JSON.stringify(GAME.dailyFromTable(d))); },
    dailyMake: function (d) { return JSON.parse(JSON.stringify(GAME.dailyMake(d))); }
  };
  if (GAME.test) Object.keys(GAME.test).forEach(function (k) { api[k] = GAME.test[k]; });
  window.__qpp = api;

  // ---------- boot ----------
  function boot() {
    portal.onMute(function (m) { window.QAudio.setPortalMute(m); });
    window.QStore.init(portal.ready ? portal.storage : null);
    save = window.QStore.load() || defaults();
    if (!save.settings) save.settings = { sound: true, music: true };
    if (!save.solved) save.solved = {};
    if (!save.daily) save.daily = {};
    if (!save.streak) save.streak = { last: '', n: 0 };
    if (!(save.cur >= 1 && save.cur <= LEVELS.length)) save.cur = 1;
    if (!chapterOpen(LEVELS[save.cur - 1].ch)) save.cur = nextCur(1) || 1;
    window.QAudio.setSound(save.settings.sound);
    window.QAudio.setMusic(CAPTURE ? false : save.settings.music);
    if (GAME.boot) GAME.boot();
    if (CAPTURE === 'cover') {
      drawCover(+params.get('w') || innerWidth, +params.get('h') || innerHeight);
      return;
    }
    // Some portals lose anything saved before their SDK reports it has loaded: hold writes until then.
    var gate = portal.loadingStop();
    if (gate && gate.then) window.QStore.hold(gate);
    var ready = function () {
      api.ready = true;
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
    ? Promise.all(GAME.fonts.map(function (f) { return document.fonts.load(f); })).catch(function () {})
    : Promise.resolve();
  var fontTimeout = new Promise(function (resolve) { setTimeout(resolve, 2500); });

  portal.init().then(function () {
    portal.loadingStart();
    return Promise.race([fontsReady, fontTimeout]);
  }, function () {
    return Promise.race([fontsReady, fontTimeout]);
  }).then(function () {
    portal.progress(80);
    boot();
  });
})();
