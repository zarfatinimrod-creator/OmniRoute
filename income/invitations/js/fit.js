/* Fit checker: runs inside the invitation page (no network, no dependencies).
 * 1. waits for every declared font to load (fails if one does not),
 * 2. shrinks [data-fit] lines (names, big titles) until they fit their width and line budget,
 * 3. lowers the global type scale --k until the column fits the safe area,
 * 4. checks every text box: no overflow, no clipping, every line inside the safe area,
 *    no two text boxes overlapping, nothing inside a keep-out ornament, nothing too small to read.
 * window.invFit() resolves to a report object.
 */
(function () {
  "use strict";
  const TOL = 1.0;

  function rectsOf(el) {
    const r = document.createRange();
    r.selectNodeContents(el);
    return Array.from(r.getClientRects()).filter((q) => q.width > 0.5 && q.height > 0.5);
  }

  const _ctx = document.createElement("canvas").getContext("2d");

  // Ink boxes: the range rects give each line's content area (font ascent to descent); the canvas
  // gives how far the actual glyphs (with niqqud) reach above and below the baseline.
  function inkRects(el) {
    const cs = getComputedStyle(el);
    _ctx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
    const m = _ctx.measureText((el.textContent || "").trim() || "x");
    const fa = m.fontBoundingBoxAscent;
    const ia = m.actualBoundingBoxAscent;
    const id = m.actualBoundingBoxDescent;
    const out = [];
    const r = document.createRange();
    for (const node of textNodes(el)) {
      r.selectNodeContents(node);
      for (const q of r.getClientRects()) {
        if (q.width < 0.5) continue;
        const top = q.top + fa - ia;
        const bottom = q.top + fa + id;
        out.push({ left: q.left, right: q.right, top: top, bottom: bottom, width: q.width, height: bottom - top });
      }
    }
    return out;
  }

  function textNodes(el) {
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const out = [];
    let n;
    while ((n = w.nextNode())) if (n.nodeValue.trim()) out.push(n);
    return out;
  }

  function lineCount(el) {
    const tops = [];
    const lh = parseFloat(getComputedStyle(el).fontSize) * 0.5;
    for (const q of rectsOf(el)) {
      if (!tops.some((t) => Math.abs(t - q.top) < lh)) tops.push(q.top);
    }
    return tops.length;
  }

  function inside(q, box, tol) {
    return (
      q.left >= box.left - tol &&
      q.right <= box.right + tol &&
      q.top >= box.top - tol &&
      q.bottom <= box.bottom + tol
    );
  }

  function overlapArea(a, b) {
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return w > 0 && h > 0 ? w * h : 0;
  }

  function label(el) {
    const cls = Array.from(el.classList).filter((c) => c !== "t" && !c.startsWith("r-"));
    return (cls[0] || el.tagName.toLowerCase()) + ' "' + (el.textContent || "").trim().slice(0, 40) + '"';
  }

  function fitBoxes(fails, record) {
    for (const el of document.querySelectorAll("[data-fit]")) {
      el.style.fontSize = "";
      const base = parseFloat(getComputedStyle(el).fontSize);
      const maxLines = parseInt(el.dataset.lines || "1", 10);
      const minRatio = parseFloat(el.dataset.min || "0.55");
      let s = base;
      let guard = 0;
      while (
        (el.scrollWidth > el.clientWidth + 0.5 || lineCount(el) > maxLines) &&
        s > base * minRatio &&
        guard++ < 60
      ) {
        s *= 0.97;
        el.style.fontSize = s.toFixed(2) + "px";
      }
      const ok = !(el.scrollWidth > el.clientWidth + 0.5 || lineCount(el) > maxLines);
      if (record) {
        record.push({ box: label(el), base: +base.toFixed(1), size: +s.toFixed(1), lines: lineCount(el) });
        if (!ok) fails.push("cannot-fit: " + label(el) + " even at " + Math.round((100 * s) / base) + "%");
      }
    }
  }

  function setK(k) {
    document.documentElement.style.setProperty("--k", k.toFixed(3));
  }

  // The column overflows when its first or last block spills past the safe box (the flex column is
  // centred, so overflow shows at both ends); spacers between blocks only absorb free space.
  function columnOverflow(col) {
    const kids = Array.from(col.children).filter((c) => !c.classList.contains("sp"));
    if (!kids.length) return false;
    const box = col.getBoundingClientRect();
    const top = kids[0].getBoundingClientRect().top;
    const bottom = kids[kids.length - 1].getBoundingClientRect().bottom;
    return top < box.top - 0.5 || bottom > box.bottom + 0.5;
  }

  function spacerShare(col) {
    let sp = 0;
    for (const c of col.children) if (c.classList.contains("sp")) sp += c.getBoundingClientRect().height;
    return sp / col.getBoundingClientRect().height;
  }

  async function invFit() {
    const cfg = window.__INV || {};
    const fails = [];
    const faces = Array.from(document.fonts);
    await Promise.all(faces.map((f) => f.load().catch(() => null)));
    await document.fonts.ready;
    for (const f of faces) {
      if (f.status !== "loaded") fails.push("font-not-loaded: " + f.family + " " + f.weight);
    }

    const col = document.querySelector(".col");
    const safe = document.querySelector(".safe");
    let k = cfg.k || 1;
    const kMin = cfg.kMin || 0.66;
    setK(k);
    fitBoxes(fails, null);
    let guard = 0;
    while (columnOverflow(col) && k > kMin && guard++ < 80) {
      k -= 0.01;
      setK(k);
      fitBoxes(fails, null);
    }
    // Room to spare: grow the type (up to kMax) while the spacers keep at least minSpace of the height.
    const kMax = cfg.kMax || k;
    const minSpace = cfg.minSpace || 0.2;
    if (guard === 0) {
      while (k + 0.02 <= kMax + 1e-9) {
        setK(k + 0.02);
        fitBoxes(fails, null);
        if (columnOverflow(col) || spacerShare(col) < minSpace) {
          setK(k);
          fitBoxes(fails, null);
          break;
        }
        k += 0.02;
      }
    }
    const fitted = [];
    fitBoxes(fails, fitted);
    if (columnOverflow(col)) {
      fails.push("column-overflow: content taller than the safe area even at k=" + k.toFixed(2));
    }

    const safeBox = safe.getBoundingClientRect();
    const fs = cfg.formatSafe; // hard limit of the format (UI overlays, trim + margin)
    const fmtBox = fs ? { left: fs.left, top: fs.top, right: fs.right, bottom: fs.bottom } : safeBox;
    const minPx = cfg.minPx || 0;
    const all = [];
    const texts = Array.from(document.querySelectorAll(".t")).filter((el) => (el.textContent || "").trim());
    for (const el of texts) {
      const name = label(el);
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden") {
        fails.push("hidden-text: " + name);
        continue;
      }
      if (el.scrollWidth > el.clientWidth + TOL && cs.display !== "inline") fails.push("overflow-x: " + name);
      if (minPx && parseFloat(cs.fontSize) < minPx - 0.01) {
        fails.push("too-small: " + name + " " + parseFloat(cs.fontSize).toFixed(1) + "px < " + minPx + "px");
      }
      const rs = inkRects(el);
      if (!rs.length) fails.push("no-layout: " + name);
      for (const q of rs) {
        if (!inside(q, safeBox, TOL)) {
          fails.push("outside-safe: " + name);
          break;
        }
        if (!inside(q, fmtBox, TOL)) {
          fails.push("outside-format-safe: " + name);
          break;
        }
      }
      for (const q of rs) all.push({ el, q, name });
    }
    for (let i = 0; i < all.length; i++) {
      for (let j = i + 1; j < all.length; j++) {
        const a = all[i];
        const b = all[j];
        if (a.el === b.el) {
          // two lines of one box: the lower line's marks must not run into the upper line
          const sameLine = Math.abs(a.q.top - b.q.top) < 1;
          if (!sameLine && overlapArea(a.q, b.q) > 4) fails.push("line-collision: " + a.name);
          continue;
        }
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
        if (overlapArea(a.q, b.q) > 4) fails.push("overlap: " + a.name + " x " + b.name);
      }
    }
    for (const ko of document.querySelectorAll("[data-keepout]")) {
      const kb = ko.getBoundingClientRect();
      for (const it of all) {
        if (overlapArea(kb, it.q) > 4) {
          fails.push("keepout: " + it.name + " hits ornament " + (ko.dataset.keepout || ""));
          break;
        }
      }
    }
    return {
      ok: fails.length === 0,
      k: +k.toFixed(3),
      fails: Array.from(new Set(fails)),
      fitted: fitted,
      textBoxes: texts.length,
      watermark: !!document.querySelector(".wm .wm-main"),
      sampleBadge: !!document.querySelector(".sample-badge"),
      safe: { left: safeBox.left, top: safeBox.top, right: safeBox.right, bottom: safeBox.bottom },
      hero: heroBox(),
    };
  }

  // The names (or the big title) block, so a caller can check that it shows in a video's first frame.
  function heroBox() {
    const el = document.querySelector(".b-names");
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
  }

  window.invFit = invFit;
})();
