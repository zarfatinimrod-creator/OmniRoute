/* Adapted from income/puzzle-web-games/game/js/storage.js (2026-12-06).
   One save key per game (window.GAME_SAVE_KEY). Order: portal storage (when the portal adapter offers
   one), else localStorage, else memory. Holds only puzzle progress and settings: no names, ids,
   cookies or network. hold(promise): writes stay in memory until the promise settles (one portal
   loses anything written to localStorage before its SDK has loaded). */
(function (root) {
  'use strict';
  var KEY = root.GAME_SAVE_KEY || 'w2.game.v1';
  var memory = {};
  var backend = null;
  var held = false, pending = false;

  // Read-only probe: a test write would break the hold() rule (no write before the portal SDK has
  // loaded). A store that reads but refuses writes is caught in write(), and the memory copy stays.
  function local() {
    try {
      var ls = root.localStorage;
      ls.getItem(KEY);
      return ls;
    } catch (e) {
      return null;
    }
  }
  function get(store, key) {
    try { return store.getItem(key); } catch (e) { return null; }
  }
  function write() {
    if (!backend || memory[KEY] === undefined) return;
    try { backend.setItem(KEY, memory[KEY]); } catch (e) { /* storage full or blocked: memory copy stays */ }
  }

  var QStore = {
    kind: 'memory',
    writes: 0,
    // portalStore: object with getItem/setItem, or null.
    init: function (portalStore) {
      var ls = local();
      if (portalStore) {
        backend = portalStore;
        QStore.kind = 'portal';
        // First run on the portal: copy an existing local save if the portal one is empty.
        if (!get(portalStore, KEY) && ls && get(ls, KEY)) {
          try { portalStore.setItem(KEY, get(ls, KEY)); } catch (e) { /* keep going */ }
        }
      } else if (ls) {
        backend = ls;
        QStore.kind = 'local';
      } else {
        backend = null;
        QStore.kind = 'memory';
      }
    },
    hold: function (promise) {
      held = true;
      Promise.resolve(promise).then(release, release);
      function release() {
        held = false;
        if (pending) { pending = false; QStore.writes++; write(); }
      }
    },
    load: function () {
      var raw = backend ? get(backend, KEY) : memory[KEY];
      if (!raw) return null;
      try {
        var data = JSON.parse(raw);
        return data && data.v === 1 ? data : null;
      } catch (e) {
        return null;
      }
    },
    save: function (data) {
      memory[KEY] = JSON.stringify(data);
      if (held) { pending = true; return; }
      QStore.writes++;
      write();
    },
    KEY: KEY
  };
  root.QStore = QStore;
})(typeof self !== 'undefined' ? self : this);
