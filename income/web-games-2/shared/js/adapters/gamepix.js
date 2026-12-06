/* GamePix SDK v3 adapter (new for web-games-2, same interface as the other adapters in this folder).
   Manual lifecycle: loading(pct) while the game starts, loaded() before the first save write (the
   SDK drops localStorage writes made before it has loaded), gameStart() when the first puzzle
   opens. Pause/resume events pause and mute the game. Interstitials only between levels, from the
   Next level button; rewarded only from the hint panel, and the hint is given only on a success
   result. Missing, blocked or slow SDK (3 s): the game runs exactly like the no-SDK build. */
(function (root) {
  'use strict';
  var SDK_URL = 'https://integration.gamepix.com/sdk/v3/gamepix.sdk.js';
  var sdk = null;
  var started = false;
  var busy = false;
  var noRewardUntil = 0;

  function loadScript(url, ms) {
    return new Promise(function (resolve) {
      if (root.GamePix) return resolve(true);
      var done = false;
      var s = document.createElement('script');
      var timer = setTimeout(function () { finish(false); }, ms);
      function finish(ok) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        resolve(ok && !!root.GamePix);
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
      new Promise(function (resolve) { setTimeout(resolve, ms); })
    ]);
  }
  function call(fn) {
    try { return fn(); } catch (e) { return null; /* the game never depends on the SDK */ }
  }

  var P = {
    name: 'gamepix',
    ready: false,
    titleScreen: true,
    afterAdTap: false,
    storage: null,
    saveGate: null, // promise: save writes wait for it (set by loadingStop)
    defaultHooks: null, // set by the game: {start, end} for pauses it did not request
    log: [],
    init: function () {
      root.GamePixConfig = { lifecycle: 'manual' };
      return loadScript(SDK_URL, 3000).then(function (ok) {
        if (!ok || !root.GamePix || !root.GamePix.lifecycle || !root.GamePix.ads) return;
        sdk = root.GamePix;
        P.ready = true;
        call(function () {
          sdk.events.on('pause', function () {
            P.log.push('event:pause');
            if (P.defaultHooks) P.defaultHooks.start();
          });
          sdk.events.on('resume', function () {
            P.log.push('event:resume');
            if (P.defaultHooks && !busy) P.defaultHooks.end();
          });
        });
      }).catch(function () { sdk = null; P.ready = false; });
    },
    rewardedAvailable: function () { return !!sdk && Date.now() >= noRewardUntil; },
    midgame: function (hooks, done) { request('interstitial', hooks, done); },
    rewarded: function (hooks, done) { request('reward', hooks, done); },
    preroll: function (hooks, done) { done(false); },
    progress: function (pct) {
      if (!sdk) return;
      P.log.push('loading:' + Math.round(pct));
      call(function () { sdk.lifecycle.loading(Math.max(0, Math.min(100, Math.round(pct)))); });
    },
    loadingStart: function () { P.progress(10); },
    loadingStop: function () {
      if (!sdk) return null;
      P.progress(100);
      P.log.push('loaded:request');
      var pr = call(function () { return sdk.lifecycle.loaded(); });
      P.saveGate = timeout(Promise.resolve(pr).then(function () { P.log.push('loaded:done'); }, function () {}), 3000);
      return P.saveGate;
    },
    gameplayStart: function () {
      if (!sdk || started) return;
      started = true;
      P.log.push('gameStart');
      call(function () { sdk.lifecycle.gameStart(); });
    },
    gameplayStop: function () {},
    happytime: function () {},
    onMute: function () {}
  };

  function request(type, hooks, done) {
    if (!sdk || busy) return done(false);
    busy = true;
    P.log.push(type + ':request');
    hooks.start();
    var finish = function (ok) {
      busy = false;
      P.log.push(type + (ok ? ':success' : ':none'));
      if (!ok && type === 'reward') noRewardUntil = Date.now() + 60000;
      hooks.end();
      done(ok);
    };
    var pr = call(function () { return sdk.ads[type](); });
    Promise.resolve(pr).then(function (r) {
      // reward(): {success: true} only when the ad was watched to the end.
      finish(type === 'reward' ? !!(r && r.success === true) : true);
    }, function () { finish(false); });
  }

  root.QPP_PORTAL = P;
})(typeof self !== 'undefined' ? self : this);
