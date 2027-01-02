/* Rootlace sounds, made in code (shared/js/audio.js plays them): a soft wooden click per turn, a
   rustle when a bud blooms, a two-note chime on a solved garden, and slow pentatonic music with a
   warm pad. No audio files. */
(function (root) {
  'use strict';
  root.GAME_RNG = root.RL.Rng;
  // D major pentatonic, around D4.
  var SCALE = [293.66, 329.63, 369.99, 440.0, 493.88, 587.33, 659.25, 739.99];
  var bar = 0;
  root.QAudio.define({
    seed: 'rootlace',
    musicLevel: 0.55,
    sfx: {
      click: function (A) {
        var t = A.ctx.currentTime;
        var o = A.tone(620, t, 0.06, 0.004, 0.05, 'sine');
        o.frequency.exponentialRampToValueAtTime(420, t + 0.05);
      },
      turn: function (A) {
        var t = A.ctx.currentTime;
        A.burst(t, 0.2, 0.002, 0.05, 'bandpass', 1500 + A.rand() * 500, 2.5, 1);
        var o = A.tone(230 + A.rand() * 30, t, 0.12, 0.002, 0.07, 'triangle');
        o.frequency.exponentialRampToValueAtTime(150, t + 0.07);
      },
      blocked: function (A) {
        var t = A.ctx.currentTime;
        A.tone(110, t, 0.12, 0.004, 0.12, 'sine');
        A.burst(t, 0.06, 0.004, 0.08, 'lowpass', 500, 0.7, 0.6);
      },
      pin: function (A) {
        var t = A.ctx.currentTime;
        A.tone(880, t, 0.05, 0.002, 0.08, 'triangle');
        A.tone(1320, t + 0.03, 0.03, 0.002, 0.06, 'sine');
      },
      undo: function (A) {
        var t = A.ctx.currentTime;
        var o = A.tone(300, t, 0.08, 0.004, 0.08, 'triangle');
        o.frequency.exponentialRampToValueAtTime(420, t + 0.08);
      },
      bloom: function (A) {
        var t = A.ctx.currentTime;
        for (var i = 0; i < 4; i++) A.burst(t + i * 0.035, 0.07, 0.01, 0.12, 'highpass', 2600 + A.rand() * 2400, 0.6, 1.2);
        A.tone(SCALE[5 + Math.floor(A.rand() * 3)], t + 0.05, 0.04, 0.02, 0.6, 'sine');
      },
      solve: function (A) {
        var t = A.ctx.currentTime + 0.03;
        [587.33, 880.0].forEach(function (f, i) {
          A.tone(f, t + i * 0.22, 0.1, 0.01, 1.6, 'sine');
          A.tone(f * 2, t + i * 0.22, 0.018, 0.01, 0.7, 'sine');
        });
      }
    },
    music: function (A, when) {
      // A warm pad chord every bar, with an occasional plucked note on top.
      bar++;
      var rootNote = SCALE[[0, 3, 1, 4][bar % 4]] / 2;
      [1, 1.5, 2].forEach(function (m, i) {
        A.tone(rootNote * m, when, 0.035 - i * 0.008, 1.2, 4.2, i ? 'triangle' : 'sine', A.music);
      });
      if (A.rand() < 0.6) A.tone(SCALE[Math.floor(A.rand() * SCALE.length)], when + 1.1 + A.rand() * 1.2, 0.03, 0.02, 1.8, 'sine', A.music);
      return 3.6;
    }
  });
})(typeof self !== 'undefined' ? self : this);
