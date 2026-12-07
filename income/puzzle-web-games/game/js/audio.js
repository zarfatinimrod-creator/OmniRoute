/* Sound made in code with WebAudio: pencil scratch, eraser, click, chime, and quiet generative
   music. No audio files. The AudioContext is created only inside a user gesture (unlock). */
(function (root) {
  'use strict';
  var ctx = null, master = null, sfx = null, music = null, noise = null, delay = null;
  var want = { sound: true, music: true };
  var portalMute = false, adMute = false, hidden = false;
  var musicTimer = 0, nextNote = 0;
  var rng = null;
  var SCALE = [261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33]; // C major pentatonic, C4..D5

  function rand() {
    if (!rng) rng = root.QPP ? new root.QPP.Rng('margin-line-music') : { next: function () { return 0.5; } };
    return rng.next();
  }

  function apply() {
    if (!ctx) return;
    var silent = portalMute || adMute;
    var t = ctx.currentTime;
    sfx.gain.setTargetAtTime(want.sound && !silent ? 1 : 0, t, 0.02);
    music.gain.setTargetAtTime(want.music && !silent ? 0.55 : 0, t, 0.2);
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
    delay.delayTime.value = 0.42;
    var fb = ctx.createGain();
    fb.gain.value = 0.32;
    var wet = ctx.createGain();
    wet.gain.value = 0.35;
    music.connect(master);
    music.connect(delay);
    delay.connect(fb);
    fb.connect(delay);
    delay.connect(wet);
    wet.connect(master);
    var len = Math.floor(ctx.sampleRate * 0.25);
    noise = ctx.createBuffer(1, len, ctx.sampleRate);
    var data = noise.getChannelData(0);
    var r = new root.QPP.Rng('margin-line-noise');
    for (var i = 0; i < len; i++) data[i] = r.next() * 2 - 1;
    nextNote = ctx.currentTime + 0.8;
    musicTimer = root.setInterval(scheduleMusic, 250);
    apply();
  }

  function env(g, t, peak, attack, decay) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
  }

  function scratch(soft) {
    if (!ctx || ctx.state !== 'running') return;
    var t = ctx.currentTime;
    var src = ctx.createBufferSource();
    src.buffer = noise;
    src.playbackRate.value = 0.85 + rand() * 0.35;
    var f = ctx.createBiquadFilter();
    f.type = soft ? 'lowpass' : 'bandpass';
    f.frequency.value = soft ? 900 : 2600 + rand() * 1400;
    f.Q.value = 0.9;
    var g = ctx.createGain();
    env(g, t, soft ? 0.12 : 0.22, 0.006, soft ? 0.12 : 0.09);
    src.connect(f);
    f.connect(g);
    g.connect(sfx);
    src.start(t, rand() * 0.1, 0.16);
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

  function click() {
    if (!ctx || ctx.state !== 'running') return;
    var t = ctx.currentTime;
    var o = tone(700, t, 0.07, 0.004, 0.05, 'sine');
    o.frequency.exponentialRampToValueAtTime(480, t + 0.05);
  }

  function chime() {
    if (!ctx || ctx.state !== 'running') return;
    var t = ctx.currentTime + 0.02;
    [659.25, 783.99, 1046.5].forEach(function (f, i) {
      tone(f, t + i * 0.13, 0.09, 0.01, 1.3, 'sine');
      tone(f * 2, t + i * 0.13, 0.015, 0.01, 0.6, 'sine');
    });
  }

  function scheduleMusic() {
    if (!ctx || ctx.state !== 'running') return;
    var now = ctx.currentTime;
    if (nextNote < now) nextNote = now + 0.1;
    while (nextNote < now + 1.0) {
      var f = SCALE[Math.floor(rand() * SCALE.length)] / 2;
      tone(f, nextNote, 0.05, 0.6, 3.2, 'sine', music);
      tone(f * 2, nextNote, 0.012, 0.8, 2.4, 'triangle', music);
      if (rand() < 0.3) tone(SCALE[Math.floor(rand() * SCALE.length)], nextNote + 0.9, 0.02, 0.5, 2.2, 'sine', music);
      nextNote += 1.8 + rand() * 1.8;
    }
  }

  root.QAudio = {
    unlock: unlock,
    scratch: function () { scratch(false); },
    erase: function () { scratch(true); },
    click: click,
    chime: chime,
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
        adMute: adMute
      };
    }
  };
})(typeof self !== 'undefined' ? self : this);
