/* Adapted from income/puzzle-web-games/game/js/adapters/none.js (2026-12-06).
   No portal: no SDK, no ads, no network. The game is fully playable. */
(function (root) {
  'use strict';
  root.QPP_PORTAL = {
    name: 'none',
    ready: false,
    titleScreen: false,
    afterAdTap: false,
    storage: null,
    saveGate: null,
    log: [],
    init: function () { return Promise.resolve(); },
    rewardedAvailable: function () { return false; },
    midgame: function (hooks, done) { done(false); },
    rewarded: function (hooks, done) { done(false); },
    preroll: function (hooks, done) { done(false); },
    progress: function () {},
    loadingStart: function () {},
    loadingStop: function () {},
    gameplayStart: function () {},
    gameplayStop: function () {},
    happytime: function () {},
    onMute: function () {}
  };
})(typeof self !== 'undefined' ? self : this);
