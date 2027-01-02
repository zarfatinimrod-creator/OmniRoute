/* One save key. Order: portal storage (when the portal adapter offers one), else localStorage, else memory.
   Holds only puzzle progress and settings: no names, ids, cookies or network. */
(function (root) {
  'use strict';
  var KEY = 'qpp.marginline.v1';
  var memory = {};
  var backend = null;

  function local() {
    try {
      var t = '__qpp_test__';
      root.localStorage.setItem(t, '1');
      root.localStorage.removeItem(t);
      return root.localStorage;
    } catch (e) {
      return null;
    }
  }

  function get(store, key) {
    try { return store.getItem(key); } catch (e) { return null; }
  }

  var QStore = {
    kind: 'memory',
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
      var raw = JSON.stringify(data);
      memory[KEY] = raw;
      if (!backend) return;
      try { backend.setItem(KEY, raw); } catch (e) { /* storage full or blocked: memory copy stays */ }
    },
    KEY: KEY
  };
  root.QStore = QStore;
})(typeof self !== 'undefined' ? self : this);
