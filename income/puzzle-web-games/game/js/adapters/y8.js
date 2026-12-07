/* Y8 SDK adapter. Used only when Y8 serves the SDK; if the script is missing, blocked or slow
   (3 s), the game runs exactly like the no-SDK build. The App ID and Game ID come from
   js/config.js (build time). Ads: showAd type 'next' after "Next level" (pointerup only) and
   type 'reward' from the hint panel; never 'start', 'pause', 'browse' or a preroll. Following
   the Y8 docs, the game pauses and mutes in beforeAd and resumes after the break, so a break that
   shows no ad never pauses it. Losing focus (blur) mutes the sound until the player is back. */
(function (root) {
  'use strict';
  var SDK_URL = 'https://cdn.y8.com/minimal-sdk/2-0/y8.min.js';
  var LOAD_MS = 3000; // longest wait for the SDK before the game starts without it
  var ANSWER_MS = 5000; // a break that neither starts an ad nor ends by then is given up
  var cfg = root.QPP_CONFIG || {};
  var sdk = null;
  var adsReady = false;
  var busy = false;
  var noRewardUntil = 0;
  var away = false;
  var muteFns = [];
  var lateAd = false;

  var P = {
    name: 'y8',
    ready: false,
    titleScreen: false,
    afterAdTap: false,
    storage: null,
    defaultHooks: null, // set by the game: {start, end}, used for an ad that starts after its break was given up
    log: [],
    init: function () {
      return new Promise(function (resolve) {
        if (!cfg.y8AppId || !cfg.y8GameId) return resolve();
        var settled = false;
        var timer = setTimeout(finish, LOAD_MS);
        function finish() {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          resolve();
        }
        // The SDK fires y8sdk.ready when it has loaded; emitReadyEvent() repeats it in case the
        // event came first. start() runs once. An SDK that arrives after the 3 s wait still starts
        // (it counts the play and serves later ads); the game is already running by then.
        function start() {
          if (sdk) return finish();
          var y = root.y8;
          if (!y || typeof y.sdk !== 'function') return;
          try {
            var s = y.sdk();
            P.log.push('init');
            s.init({ appId: cfg.y8AppId, autoLogin: false }, {
              gameId: cfg.y8GameId,
              onReady: function () { adsReady = true; P.log.push('adsReady'); }
            });
            sdk = s;
            P.ready = true;
          } catch (e) {
            sdk = null;
            P.ready = false;
          }
          finish();
        }
        root.addEventListener('y8sdk.ready', start);
        var el = document.createElement('script');
        el.src = SDK_URL;
        el.async = true;
        el.onload = function () {
          try { if (root.y8 && typeof root.y8.emitReadyEvent === 'function') root.y8.emitReadyEvent(); } catch (e) { /* ignore */ }
        };
        el.onerror = finish;
        document.head.appendChild(el);
      });
    },
    rewardedAvailable: function () { return !!sdk && adsReady && !busy && Date.now() >= noRewardUntil; },
    preroll: function (h, done) { done(false); },
    midgame: function (h, done) { request('next', h, done); },
    rewarded: function (h, done) { request('reward', h, done); },
    loadingStart: function () {},
    loadingStop: function () {},
    gameplayStart: function () {},
    gameplayStop: function () {},
    happytime: function () {},
    onMute: function (fn) { muteFns.push(fn); if (away) fn(true); }
  };

  // Focus: Y8 asks games to mute when the player clicks outside the game or leaves it.
  // (Switching tabs is already handled by the game through visibilitychange.)
  function setAway(on) {
    if (away === on) return;
    away = on;
    P.log.push(on ? 'blur' : 'focus');
    muteFns.forEach(function (fn) { fn(on); });
  }
  root.addEventListener('blur', function () { setAway(true); });
  root.addEventListener('focus', function () { setAway(false); });
  document.addEventListener('pointerdown', function () { setAway(false); }, true);
  document.addEventListener('keydown', function () { setAway(false); }, true);

  // Must be called from a pointerup handler (the game does that).
  function request(type, h, done) {
    if (!sdk || !adsReady || busy) return done(false);
    busy = true;
    var ended = false, started = false, watched = false, after = 0;
    var timer = setTimeout(function () { if (!started) end(false, 'no answer'); }, ANSWER_MS);
    function end(ok, why) {
      if (ended) return;
      ended = true;
      busy = false;
      clearTimeout(timer);
      clearTimeout(after);
      h.end();
      if (type === 'reward' && !started && why !== 'dismissed') noRewardUntil = Date.now() + 60000;
      P.log.push(type + ':' + (ok ? 'finished' : 'none') + (why ? ':' + why : ''));
      done(ok);
    }
    P.log.push(type + ':request');
    try {
      Promise.resolve(sdk.showAd({
        type: type,
        name: type === 'reward' ? 'hint' : 'level-complete',
        beforeAd: function () {
          if (ended) {
            // The break was given up, then an ad started after all: pause and mute for it.
            lateAd = true;
            if (P.defaultHooks) P.defaultHooks.start();
            return;
          }
          started = true;
          P.log.push(type + ':started');
          h.start();
        },
        afterAd: function () {
          if (lateAd) {
            lateAd = false;
            if (P.defaultHooks) P.defaultHooks.end();
            return;
          }
          // adBreakDone normally follows at once; do not wait for it for long.
          after = setTimeout(function () { end(type === 'reward' ? watched : true, 'after'); }, 600);
        },
        beforeReward: function (showAdFn) {
          // The player already chose "Watch a short ad" in the hint panel.
          try { showAdFn(); } catch (e) { end(false, 'error'); }
        },
        adViewed: function () { if (!ended) watched = true; },
        adDismissed: function () { if (!ended) watched = false; },
        adBreakDone: function (info) {
          var status = info && typeof info.breakStatus === 'string' ? info.breakStatus : 'other';
          if (type === 'reward') end(watched, watched ? 'viewed' : status);
          else end(status === 'viewed' || status === 'dismissed', status);
        }
      })).catch(function () { end(false, 'error'); });
    } catch (e) {
      end(false, 'error');
    }
  }

  root.QPP_PORTAL = P;
})(typeof self !== 'undefined' ? self : this);
