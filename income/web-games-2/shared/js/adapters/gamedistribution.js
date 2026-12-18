/* Adapted from income/puzzle-web-games/game/js/adapters/gamedistribution.js (2026-12-06).
   GameDistribution SDK adapter. Used only when the portal provides the SDK; without it the
   game runs exactly like the no-SDK build. The game id comes from js/config.js (build time). */
(function (root) {
  'use strict';
  var SDK_URL = 'https://html5.api.gamedistribution.com/main.min.js';
  var cfg = root.GAME_CONFIG || {};
  var ready = false;
  var hooks = null;
  var rewardDone = false;
  var muteFns = [];
  var rewardedLoaded = false;

  var P = {
    name: 'gamedistribution',
    ready: false,
    titleScreen: true,
    afterAdTap: true,
    storage: null,
    saveGate: null,
    defaultHooks: null, // set by the game: {start, end} for ads it did not request
    log: [],
    init: function () {
      return new Promise(function (resolve) {
        if (!cfg.gdGameId) return resolve();
        var settled = false;
        function finish() {
          if (settled) return;
          settled = true;
          resolve();
        }
        root.GD_OPTIONS = {
          gameId: cfg.gdGameId,
          onEvent: function (event) {
            var name = event && event.name;
            P.log.push('event:' + name);
            if (name === 'SDK_READY') {
              ready = true;
              P.ready = true;
              preloadRewarded();
              finish();
            } else if (name === 'SDK_GAME_PAUSE') {
              // Also for an ad the SDK starts on its own: the game's default hooks pause and mute.
              var hp = hooks || P.defaultHooks;
              if (hp) hp.start();
            } else if (name === 'SDK_GAME_START') {
              var hs = hooks || P.defaultHooks;
              if (hs) hs.end();
            } else if (name === 'SDK_REWARDED_WATCH_COMPLETE') {
              rewardDone = true;
            }
          }
        };
        var s = document.createElement('script');
        s.id = 'gamedistribution-jssdk';
        s.src = SDK_URL;
        s.async = true;
        s.onerror = finish;
        document.head.appendChild(s);
        setTimeout(finish, 3000);
      });
    },
    rewardedAvailable: function () { return ready && rewardedLoaded; },
    preroll: function (h, done) { show('interstitial', h, done); },
    midgame: function (h, done) { show('interstitial', h, done); },
    rewarded: function (h, done) { show('rewarded', h, done); },
    progress: function () {},
    loadingStart: function () {},
    loadingStop: function () {},
    gameplayStart: function () {},
    gameplayStop: function () {},
    happytime: function () {},
    onMute: function (fn) { muteFns.push(fn); }
  };

  function sdk() {
    return ready && root.gdsdk && typeof root.gdsdk.showAd === 'function' ? root.gdsdk : null;
  }

  function preloadRewarded() {
    var g = sdk();
    if (!g || typeof g.preloadAd !== 'function') return;
    try {
      Promise.resolve(g.preloadAd('rewarded')).then(
        function () { rewardedLoaded = true; },
        function () { rewardedLoaded = false; }
      );
    } catch (e) {
      rewardedLoaded = false;
    }
  }

  // Must be called from a pointerup / touchend handler (the game does that).
  function show(type, h, done) {
    var g = sdk();
    if (!g) return done(false);
    var ended = false;
    hooks = h;
    rewardDone = false;
    function end(ok) {
      if (ended) return;
      ended = true;
      hooks = null;
      h.end();
      P.log.push(type + (ok ? ':finished' : ':error'));
      if (type === 'rewarded') {
        rewardedLoaded = false;
        preloadRewarded();
      }
      done(ok);
    }
    P.log.push(type + ':request');
    try {
      var p = type === 'rewarded' ? g.showAd('rewarded') : g.showAd();
      Promise.resolve(p).then(
        function () {
          if (type !== 'rewarded' || rewardDone) return end(true);
          // The watch-complete event can arrive just after the promise settles.
          setTimeout(function () { end(rewardDone); }, 600);
        },
        function () { end(false); }
      );
    } catch (e) {
      end(false);
    }
  }

  root.QPP_PORTAL = P;
})(typeof self !== 'undefined' ? self : this);
