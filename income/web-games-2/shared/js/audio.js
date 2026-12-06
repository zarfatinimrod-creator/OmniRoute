/* Adapted from income/puzzle-web-games/game/js/audio.js (2026-12-06).
   Sound made in code with WebAudio; no audio files. This file is the shared part: the context, the
   sound and music buses, the switches, and the mute rules. Each game's js/audio.js registers its own
   voices with QAudio.define({sfx: {name: fn(A)}, music: fn(A, when) -> seconds to the next phrase}).
   The AudioContext is created only inside a user gesture (unlock). It is suspended while the page is
   hidden, during ads and when the portal mutes the game. */
(function (root) {
  'use strict';
  var ctx = null, master = null, sfx = null, music = null, noise = null, delay = null;
  var want = { sound: true, music: true };
  var portalMute = false, adMute = false, hidden = false;
  var musicTimer = 0, nextNote = 0;
  var voices = { sfx: {}, music: null, musicLevel: 0.5, seed: 'w2' };
  var rngs = {};

  function rand(name) {
    var key = name || 'sfx';
    if (!rngs[key]) {
      var R = root.GAME_RNG;
      rngs[key] = R ? new R(voices.seed + '-' + key) : { next: function () { return 0.5; } };
    }
    return rngs[key].next();
  }

  function apply() {
    if (!ctx) return;
    var silent = portalMute || adMute;
    var t = ctx.currentTime;
    sfx.gain.setTargetAtTime(want.sound && !silent ? 1 : 0, t, 0.02);
    music.gain.setTargetAtTime(want.music && !silent ? voices.musicLevel : 0, t, 0.2);
    if (hidden || silent) {
      if (ctx.state === 'running') ctx.suspend().catch(function () {});
    } else if (ctx.state === 'suspended') {
      ctx.resume().catch(function () {});
    }
  }

  function unlock() {
    if (ctx) {
      if (ctx.state === 'suspended' && !hidden && !portalMute && !adMute) ctx.resume().catch(function () {});
      return;
    }
    var AC = root.AudioContext || root.webkitAudioContext;
    if (!AC) return;
    try {
      ctx = new AC();
    } catch (e) {
      ctx = null;
      return;
    }
    master = ctx.createGain();
    master.gain.value = 0.9;
    master.connect(ctx.destination);
    sfx = ctx.createGain();
    sfx.gain.value = 0;
    sfx.connect(master);
    music = ctx.createGain();
    music.gain.value = 0;
    delay = ctx.createDelay(1.5);
    delay.delayTime.value = 0.38;
    var fb = ctx.createGain();
    fb.gain.value = 0.3;
    var wet = ctx.createGain();
    wet.gain.value = 0.32;
    music.connect(master);
    music.connect(delay);
    delay.connect(fb);
    fb.connect(delay);
    delay.connect(wet);
    wet.connect(master);
    var len = Math.floor(ctx.sampleRate * 0.5);
    noise = ctx.createBuffer(1, len, ctx.sampleRate);
    var data = noise.getChannelData(0);
    for (var i = 0; i < len; i++) data[i] = rand('noise') * 2 - 1;
    nextNote = ctx.currentTime + 0.8;
    musicTimer = root.setInterval(scheduleMusic, 250);
    apply();
  }

  function env(g, t, peak, attack, decay) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
  }
  function tone(freq, t, peak, attack, decay, type, dest) {
    var o = ctx.createOscillator();
    o.type = type || 'sine';
    o.frequency.value = freq;
    var g = ctx.createGain();
    env(g, t, peak, attack, decay);
    o.connect(g);
    g.connect(dest || sfx);
    o.start(t);
    o.stop(t + attack + decay + 0.05);
    return o;
  }
  // Filtered noise burst: kind 'lowpass' | 'bandpass' | 'highpass'.
  function burst(t, peak, attack, decay, kind, freq, q, rate, dest) {
    var src = ctx.createBufferSource();
    src.buffer = noise;
    src.playbackRate.value = rate || 1;
    var f = ctx.createBiquadFilter();
    f.type = kind || 'bandpass';
    f.frequency.value = freq || 1000;
    f.Q.value = q || 0.8;
    var g = ctx.createGain();
    env(g, t, peak, attack, decay);
    src.connect(f);
    f.connect(g);
    g.connect(dest || sfx);
    src.start(t, rand('noise-offset') * 0.2, attack + decay + 0.05);
    return f;
  }

  var A = {
    get ctx() { return ctx; },
    get sfx() { return sfx; },
    get music() { return music; },
    tone: function () { return tone.apply(null, arguments); },
    burst: function () { return burst.apply(null, arguments); },
    env: env,
    rand: rand
  };

  function scheduleMusic() {
    if (!ctx || ctx.state !== 'running' || !voices.music) return;
    var now = ctx.currentTime;
    if (nextNote < now) nextNote = now + 0.1;
    while (nextNote < now + 1.0) nextNote += Math.max(0.25, voices.music(A, nextNote));
  }

  function play(name) {
    if (!ctx || ctx.state !== 'running' || !voices.sfx[name]) return;
    try { voices.sfx[name](A); } catch (e) { /* a sound never stops the game */ }
  }

  root.QAudio = {
    define: function (v) {
      voices.sfx = v.sfx || {};
      voices.music = v.music || null;
      voices.musicLevel = v.musicLevel || 0.5;
      voices.seed = v.seed || 'w2';
    },
    unlock: unlock,
    play: play,
    setSound: function (on) { want.sound = !!on; apply(); },
    setMusic: function (on) { want.music = !!on; apply(); },
    setPortalMute: function (on) { portalMute = !!on; apply(); },
    setAdMute: function (on) { adMute = !!on; apply(); },
    setHidden: function (on) { hidden = !!on; apply(); },
    state: function () {
      return {
        created: !!ctx,
        running: !!ctx && ctx.state === 'running',
        sfxOn: !!ctx && want.sound && !portalMute && !adMute,
        musicOn: !!ctx && want.music && !portalMute && !adMute,
        portalMute: portalMute,
        adMute: adMute,
        hidden: hidden
      };
    }
  };
})(typeof self !== 'undefined' ? self : this);
