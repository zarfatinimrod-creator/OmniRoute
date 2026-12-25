"""Choose the 72 designs: draw each slot, recolour it into its pack palette and keep it only when
its mask hash is at least design-catalog's near-duplicate distance (216 of 1024 bits) from
every file in the reference manifests and from every design already kept.

Rendering is batched: one round draws one candidate for every open slot, renders them all, then
checks them in a fixed order (pack, then slot), so a build with the same seed keeps the same
designs."""

import json
import os

import numpy as np
from PIL import Image

from . import art, colour

TRIES_MAIN = 4  # attempts with the slot's own generator before the pack's fallbacks
TRIES_FALLBACK = 2
MAX_ATTEMPTS = TRIES_MAIN + 3 * TRIES_FALLBACK + 4


def hashes_in(obj, prefix, out, key=None):
    """Every mask hash in a manifest: {label: hex}. A hash sits in any dict under the key
    mask_hash (or art_region_hash: the art area of a poster); the label is the dict's id, or
    the key it is stored under."""
    if isinstance(obj, dict):
        label = obj.get("id") or obj.get("slug") or key or obj.get("file") or "item"
        for k in ("mask_hash", "art_region_hash"):
            v = obj.get(k)
            if isinstance(v, str) and len(v) == 256:
                out["%s/%s%s" % (prefix, label, "" if k == "mask_hash" else "#art")] = v
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                hashes_in(v, prefix, out, str(k))
    elif isinstance(obj, list):
        for n, v in enumerate(obj):
            hashes_in(v, prefix, out, "%s[%d]" % (key or "item", n))
    return out


def find_manifests(out_root, skip=()):
    """manifest*.json files under out_root (other build outputs), leaving out folders in skip."""
    found = []
    skip = [os.path.realpath(s) for s in skip]
    for dirpath, dirnames, filenames in os.walk(out_root):
        real = os.path.realpath(dirpath)
        if any(real == s or real.startswith(s + os.sep) for s in skip):
            dirnames[:] = []
            continue
        dirnames[:] = sorted(d for d in dirnames if d not in ("node_modules", ".git"))
        for f in sorted(filenames):
            if f.startswith("manifest") and f.endswith(".json"):
                found.append(os.path.join(dirpath, f))
    return found


def load_refs(manifests, root):
    """{label: bits} from the manifests, and [(manifest, number of hashes)]."""
    from designcat import maskhash

    refs, counts = {}, []
    for m in manifests:
        try:
            with open(m, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            counts.append((os.path.relpath(m, root), 0))
            continue
        found = hashes_in(data, os.path.relpath(os.path.dirname(m), root), {})
        counts.append((os.path.relpath(m, root), len(found)))
        for k, v in found.items():
            refs[k] = maskhash.from_hex(v)
    return refs, counts


def nearest(bits_list, refs):
    """(distance, label) of the nearest reference to any of bits_list."""
    from designcat import maskhash

    best = (10**9, None)
    for label, r in refs.items():
        for b in bits_list:
            d = maskhash.distance(b, r, shifts=True)
            if d < best[0]:
                best = (d, label)
    return best


def coverage(png_path, colours):
    """{hex: share of pixels} with every pixel given to the nearest of colours."""
    arr = np.asarray(Image.open(png_path).convert("RGB")).reshape(-1, 3).astype(np.int32)
    pal = np.array([colour.rgb(c) for c in colours], dtype=np.int32)
    d = ((arr[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    idx = d.argmin(axis=1)
    counts = np.bincount(idx, minlength=len(colours)).astype(np.float64)
    return {c: counts[i] / len(arr) for i, c in enumerate(colours)}


def gen_for(slot, pack, attempt):
    """The generator for a slot's n-th attempt."""
    if attempt < TRIES_MAIN or not pack.fallbacks:
        return slot.gen
    k = (attempt - TRIES_MAIN) // TRIES_FALLBACK
    if k < len(pack.fallbacks):
        return pack.fallbacks[k]
    return slot.gen


def select(packs, refs, work, seed, log=print):
    """Pick one design per slot. Returns {(pid, slot index): record}."""
    from designcat import maskhash, render

    os.makedirs(work, exist_ok=True)
    need = maskhash.min_bits()
    open_slots = [(p, i) for p in packs for i in range(len(p.slots))]
    attempt = {(p.pid, i): 0 for p, i in open_slots}
    kept = {}
    kept_bits = {}
    rnd = 0
    while open_slots:
        rnd += 1
        cands = []
        for p, i in open_slots:
            key = (p.pid, i)
            a = attempt[key]
            if a >= MAX_ATTEMPTS:
                raise SystemExit("no design passed for %s slot %d after %d attempts" % (p.pid, i + 1, a))
            slot = p.slots[i]
            gen = gen_for(slot, p, a)
            rng = art.stream(seed, p.pid, i, gen, a)
            svg, w, h, notes = art.draw(gen, rng)
            tile, size = art.square_tile(svg, w, h)
            base = os.path.join(work, "%s-%02d-a%d-%s" % (p.pid, i + 1, a, gen))
            with open(base + "-src.svg", "w", encoding="utf-8") as fh:
                fh.write(tile)
            cands.append(dict(pack=p, i=i, gen=gen, attempt=a, svg=svg, w=w, h=h, tile=tile,
                              size=size, notes=notes, base=base))
        render.render([dict(svg=c["base"] + "-src.svg", out=c["base"] + "-src.png", width=256,
                            height=256, background="#ffffff") for c in cands], workers=4)
        jobs = []
        for c in cands:
            p = c["pack"]
            src_cols = colour.colours_in(c["tile"])
            cov = coverage(c["base"] + "-src.png", src_cols)
            mapping = colour.assign(cov, p.palette, p.slots[c["i"]].ground)
            c["mapping"] = mapping
            c["coverage"] = cov
            c["final"] = colour.recolour(c["tile"], mapping)
            with open(c["base"] + ".svg", "w", encoding="utf-8") as fh:
                fh.write(c["final"])
            jobs.append(dict(svg=c["base"] + ".svg", out=c["base"] + "-h.png", width=256,
                             height=256, stretch=True, background="#ffffff"))
            if c["w"] != c["h"]:
                with open(c["base"] + "-single.svg", "w", encoding="utf-8") as fh:
                    fh.write(colour.recolour(c["svg"], mapping))
                jobs.append(dict(svg=c["base"] + "-single.svg", out=c["base"] + "-hs.png",
                                 width=256, height=256, stretch=True, background="#ffffff"))
        render.render(jobs, workers=4)
        still = []
        for c in cands:
            p, i = c["pack"], c["i"]
            key = (p.pid, i)
            bits = [maskhash.mask_bits(np.asarray(Image.open(c["base"] + "-h.png").convert("RGB")))]
            if c["w"] != c["h"]:
                bits.append(maskhash.mask_bits(np.asarray(Image.open(c["base"] + "-hs.png").convert("RGB"))))
            ref_d, ref_k = nearest(bits, refs)
            own_d, own_k = nearest(bits, kept_bits)
            ok = ref_d >= need and own_d >= need
            log("round %d %s slot %2d %-12s attempt %d: nearest file %s at %s, nearest pack design %s at %s -> %s"
                % (rnd, p.pid, i + 1, c["gen"], c["attempt"], ref_k, ref_d, own_k,
                   own_d if own_k else "-", "kept" if ok else "drawn again"))
            if not ok:
                attempt[key] += 1
                still.append((p, i))
                continue
            label = "%s-%02d" % (p.pid, i + 1)
            kept_bits[label] = bits[0]
            if len(bits) > 1:
                kept_bits[label + "#single"] = bits[1]
            kept[key] = dict(
                pid=p.pid, index=i + 1, name=p.slots[i].name, gen=c["gen"], attempt=c["attempt"],
                planned_gen=p.slots[i].gen, seed=seed, size=c["size"], svg_text=c["final"],
                mapping=c["mapping"], notes=c["notes"],
                ground=p.slots[i].ground,
                colours=sorted({colour.name_of(p.palette, v) for v in c["mapping"].values()}),
                mask_hash=maskhash.to_hex(bits[0]),
                single_hash=maskhash.to_hex(bits[1]) if len(bits) > 1 else None,
                nearest_file=[ref_k, ref_d],
            )
        open_slots = still
    # the nearest kept design for each, measured once all are known
    for key, rec in kept.items():
        label = "%s-%02d" % (rec["pid"], rec["index"])
        mine = [maskhash.from_hex(rec["mask_hash"])]
        others = {k: v for k, v in kept_bits.items() if k.split("#")[0] != label}
        d, k = nearest(mine, others)
        rec["nearest_pack_design"] = [k, d]
    return kept
