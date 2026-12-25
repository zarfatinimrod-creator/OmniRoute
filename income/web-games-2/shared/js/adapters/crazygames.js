/* Adapted from income/puzzle-web-games/game/js/adapters/crazygames.js (2026-12-06).
   CrazyGames SDK v3 adapter. Used only when the portal provides the SDK; if the script is
   missing, blocked or slow (3 s), the game runs exactly like the no-SDK build. */
(function (root) {
  'use strict';
  var SDK_URL = 'https://sdk.crazygames.com/crazygames-sdk-v3.js';
  var sdk = null;
  var muted = false;
  var muteFns = [];
  var playing = false;
  var adblock = false;
  var noRewardUntil = 0;

  function loadScript(url, ms) {
    return new Promise(function (resolve) {
      if (root.CrazyGames && root.CrazyGames.SDK) return resolve(true);
      var done = false;
      var s = document.createElement('script');
      var timer = setTimeout(function () { finish(false); }, ms);
      function finish(ok) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        resolve(ok && !!(root.CrazyGames && root.CrazyGames.SDK));
      }
      s.src = url;
      s.async = true;
      s.onload = function () { finish(true); };
      s.onerror = function () { finish(false); };
      document.head.appendChild(s);
    });
  }

  function timeout(promise, ms) {
    return Promise.race([
      promise,
      new Promise(function (resolve, reject) { setTimeout(function () { reject(new Error('timeout')); }, ms); })
    ]);
  }

  function call(fn) {
    try { fn(); } catch (e) { /* the game never depends on the SDK */ }
  }

  var P = {
    name: 'crazygames',
    ready: false,
    titleScreen: false,
    afterAdTap: false,
    storage: null,
    saveGate: null,
    log: [],
    init: function () {
      return loadScript(SDK_URL, 3000).then(function (ok) {
        if (!ok) return;
        return timeout(Promise.resolve(root.CrazyGames.SDK.init()), 3000).then(function () {
          var s = root.CrazyGames.SDK;
          if (s.environment !== 'crazygames' && s.environment !== 'local') return;
          sdk = s;
          P.ready = true;
          if (s.environment === 'crazygames' && s.data) {
            P.storage = {
              getItem: function (k) { return s.data.getItem(k); },
              setItem: function (k, v) { s.data.setItem(k, v); }
            };
          }
          call(function () {
            muted = !!(s.game.settings && s.game.settings.muteAudio);
            s.game.addSettingsChangeListener(function (settings) {
              muted = !!(settings && settings.muteAudio);
              muteFns.forEach(function (fn) { fn(muted); });
            });
          });
          muteFns.forEach(function (fn) { fn(muted); });
          call(function () {
            Promise.resolve(s.ad.hasAdblock()).then(function (v) { adblock = !!v; }, function () {});
          });
        });
      }).catch(function () { sdk = null; P.ready = false; });
    },
    rewardedAvailable: function () {
      return !!sdk && !adblock && Date.now() >= noRewardUntil;
    },
    midgame: function (hooks, done) { request('midgame', hooks, done); },
    rewarded: function (hooks, done) { request('rewarded', hooks, done); },
    preroll: function (hooks, done) { done(false); },
    progress: function () {},
    loadingStart: function () { if (sdk) { P.log.push('loadingStart'); call(function () { sdk.game.loadingStart(); }); } },
    loadingStop: function () { if (sdk) { P.log.push('loadingStop'); call(function () { sdk.game.loadingStop(); }); } },
    gameplayStart: function () {
      if (!sdk || playing) return;
      playing = true;
      P.log.push('gameplayStart');
      call(function () { sdk.game.gameplayStart(); });
    },
    gameplayStop: function () {
      if (!sdk || !playing) return;
      playing = false;
      P.log.push('gameplayStop');
      call(function () { sdk.game.gameplayStop(); });
    },
    happytime: function () { if (sdk) { P.log.push('happytime'); call(function () { sdk.game.happytime(); }); } },
    onMute: function (fn) { muteFns.push(fn); if (sdk) fn(muted); }
  };

  function request(type, hooks, done) {
    if (!sdk) return done(false);
    var ended = false;
    function end(ok, code) {
      if (ended) return;
      ended = true;
      P.log.push(type + (ok ? ':finished' : ':error:' + (code || '')));
      if (!ok && type === 'rewarded' && code !== 'adCooldown') noRewardUntil = Date.now() + 60000;
      if (code === 'adblock') adblock = true;
      hooks.end();
      done(ok);
    }
    P.log.push(type + ':request');
    try {
      sdk.ad.requestAd(type, {
        adStarted: function () { P.log.push(type + ':started'); hooks.start(); },
        adFinished: function () { end(true); },
        adError: function (err) { end(false, err && err.code); }
      });
    } catch (e) {
      end(false, 'other');
    }
  }

  root.QPP_PORTAL = P;
})(typeof self !== 'undefined' ? self : this);
