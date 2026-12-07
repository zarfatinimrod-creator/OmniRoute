/* Bargeway sounds, made in code (shared/js/audio.js plays them): a water lap on every slide with a
   soft wood knock where the boat stops, a creak when the lock gate swings, a horn-like chime when
   the gold barge sails out, and gentle accordion-like music. No audio files. */
(function (root) {
  'use strict';
  root.GAME_RNG = root.BW.Rng;
  // G major, a slow waltz.
  var CHORDS = [[196.0, 246.94, 293.66], [130.81, 164.81, 196.0], [146.83, 185.0, 220.0], [196.0, 246.94, 293.66]];
  var TUNE = [392.0, 440.0, 493.88, 587.33, 523.25, 493.88, 440.0, 392.0, 369.99, 440.0];
  var bar = 0;
  function reed(A, f, t, peak, dur) {
    // two slightly detuned reeds through a soft low-pass, like a small accordion
    var g = A.ctx.createGain();
    var lp = A.ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 1400;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + 0.08);
    g.gain.setValueAtTime(peak, t + dur * 0.7);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    [0, 3].forEach(function (cents) {
      var o = A.ctx.createOscillator();
      o.type = 'sawtooth';
      o.frequency.value = f * Math.pow(2, cents / 1200);
      o.connect(lp);
      o.start(t);
      o.stop(t + dur + 0.05);
    });
    lp.connect(g);
    g.connect(A.music);
  }
  root.QAudio.define({
    seed: 'bargeway',
    musicLevel: 0.45,
    sfx: {
      click: function (A) {
        var t = A.ctx.currentTime;
        var o = A.tone(680, t, 0.06, 0.004, 0.05, 'sine');
        o.frequency.exponentialRampToValueAtTime(460, t + 0.05);
      },
      pick: function (A) {
        var t = A.ctx.currentTime;
        A.tone(520, t, 0.05, 0.003, 0.08, 'triangle');
      },
      slide: function (A) {
        var t = A.ctx.currentTime;
        var f = A.burst(t, 0.16, 0.03, 0.22, 'bandpass', 500, 1.2, 0.7);
        f.frequency.setValueAtTime(380, t);
        f.frequency.exponentialRampToValueAtTime(900, t + 0.2);
        // the knock where it stops
        var o = A.tone(170 + A.rand() * 20, t + 0.17, 0.13, 0.002, 0.09, 'triangle');
        o.frequency.exponentialRampToValueAtTime(110, t + 0.26);
        A.burst(t + 0.17, 0.06, 0.002, 0.04, 'bandpass', 1200, 2, 1);
      },
      blocked: function (A) {
        var t = A.ctx.currentTime;
        A.tone(120, t, 0.1, 0.004, 0.1, 'sine');
      },
      undo: function (A) {
        var t = A.ctx.currentTime;
        A.burst(t, 0.1, 0.02, 0.16, 'bandpass', 700, 1.2, 0.8);
      },
      gate: function (A) {
        var t = A.ctx.currentTime;
        var o = A.tone(95, t, 0.05, 0.05, 0.5, 'sawtooth');
        o.frequency.linearRampToValueAtTime(140, t + 0.5);
        A.burst(t, 0.05, 0.05, 0.45, 'bandpass', 1800, 6, 0.5);
      },
      solve: function (A) {
        var t = A.ctx.currentTime + 0.05;
        [[293.66, 0], [392.0, 0.28]].forEach(function (n) {
          A.tone(n[0], t + n[1], 0.09, 0.06, 1.3, 'triangle');
          A.tone(n[0] * 1.5, t + n[1], 0.03, 0.06, 1.0, 'sine');
          A.tone(n[0] * 2, t + n[1], 0.02, 0.06, 0.8, 'sine');
        });
      }
    },
    music: function (A, when) {
      bar++;
      var beat = 0.62;
      var ch = CHORDS[bar % CHORDS.length];
      reed(A, ch[0] / 2, when, 0.03, beat * 0.9);
      reed(A, ch[1], when + beat, 0.016, beat * 0.6);
      reed(A, ch[2], when + beat, 0.014, beat * 0.6);
      reed(A, ch[1], when + 2 * beat, 0.016, beat * 0.6);
      reed(A, ch[2], when + 2 * beat, 0.014, beat * 0.6);
      if (A.rand() < 0.55) reed(A, TUNE[Math.floor(A.rand() * TUNE.length)], when, 0.018, beat * 2.6);
      return beat * 3 + (bar % 4 === 0 ? beat * 3 : 0);
    }
  });
})(typeof self !== 'undefined' ? self : this);
