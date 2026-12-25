"""Assemble one self-contained HTML page (one output format) from a view and a template."""

import html
import json
import os
import re

from . import CSS_DIR, fonts, ornaments, templates

MM = 96 / 25.4  # CSS px per millimetre

# Safe insets are measured from the trim edge: WhatsApp draws its own bar over the top and the
# reply box over the bottom of a Status, so text stays clear of those bands.
FORMATS = {
    "status": {"w": 1080, "h": 1920, "bleed": 0, "safe": (250, 96, 270, 96), "k": 1.08, "k_max": 1.3, "min_px": 24},
    "chat": {"w": 1080, "h": 1350, "bleed": 0, "safe": (64, 72, 64, 72), "k": 1.0, "k_max": 1.12, "min_px": 22},
    "print": {
        "w": 127 * MM,
        "h": 177.8 * MM,
        "bleed": 3 * MM,
        "safe": (6 * MM, 6 * MM, 6 * MM, 6 * MM),
        "k": 1.0,
        "k_max": 1.12,
        "min_px": 8.0,  # 6 pt
    },
}
PRINT_PAGE_MM = (127 + 6, 177.8 + 6)  # 5 x 7 inch trim plus 3 mm bleed on every side

WATERMARK_TEXT = "טיוטה לאישור"
SAMPLE_TEXT = "דוגמה"


def geometry(fmt):
    f = FORMATS[fmt]
    tw, th, b = f["w"], f["h"], f["bleed"]
    return {
        "fmt": fmt,
        "tw": tw,
        "th": th,
        "bleed": b,
        "W": tw + 2 * b,
        "H": th + 2 * b,
        "u": tw / 1000.0,
        "safe": f["safe"],
    }


def esc(s):
    return html.escape(s or "", quote=True)


def _num(s):
    """Digits, dots and colons kept left-to-right inside Hebrew text."""
    return f'<bdi dir="ltr">{esc(s)}</bdi>'


def _rich(s):
    """Escape, and isolate runs of digits (times, dates, phone numbers) so they never flip."""
    out = esc(s)
    return re.sub(r"(\d[\d.:/\-–]*\d|\d)", r'<bdi dir="ltr">\1</bdi>', out)


def _t(cls, text, role, extra=""):
    return f'<div class="t r-{role} {cls}"{extra}>{_rich(text)}</div>'


LEAD_IN = {"של", "עם", "את", "בננו", "בתנו", "לכבוד"}


def leads_in(invite):
    """True when the invite line ends mid-sentence and the names complete it ('...יום ההולדת של')."""
    words = re.sub(r"[^\w\s]", "", invite or "").split()  # drops niqqud and punctuation too
    return bool(words) and words[-1] in LEAD_IN


def build_blocks(view, tpl, sample):
    """List of (block name, html, spacer weight after)."""
    roles = dict(templates.DEFAULT_ROLES, **tpl.get("roles", {}))
    B = []

    def add(name, inner, gap=0):
        B.append((name, f'<div class="blk b-{name}">{inner}</div>', gap))

    if view["bsd"]:
        add("bsd", _t("bsd", view["bsd"], roles["bsd"]), 1)
    if tpl.get("big_number") and view["big_number"] and tpl.get("big_number") == "flow":
        add("age", f'<div class="t r-{roles["age"]} age">{_num(view["big_number"])}</div>', 1)
    head = ""
    if view["opening"]:
        head += _t("opening", view["opening"], roles["opening"])
    if view["invite"]:
        head += _t("invite", view["invite"], roles["invite"])
    # The small title label ('בר מצווה', 'חינה') sits above the wording, so an invite line that ends
    # mid-sentence ('...את טקס החינה של') runs straight into the names with no gap.
    if view["hero"] == "names" and view["title"]:
        add("title", _t("title", view["title"], roles["title"]), 1 if head else 0)
    if head:
        add("head", head, 0 if view["hero"] == "names" and leads_in(view["invite"]) else 1)
    names = view["names"]
    fit_attr = ' data-fit="1" data-lines="%d" data-min="%s"'
    if view["hero"] == "title":
        inner = _t("name hero-title", view["title"], roles["name"], fit_attr % (2, "0.5"))
        cls = "n1 hero-is-title"
    elif len(names) == 2 and view["name_joiner"] == "&":
        amp = tpl.get("amp", "&")
        inner = (
            _t("name name-a", names[0], roles["name"], fit_attr % (2, "0.5"))
            + f'<div class="t r-{roles["amp"]} amp">{esc(amp)}</div>'
            + _t("name name-b", names[1], roles["name"], fit_attr % (2, "0.5"))
        )
        cls = "n2"
    elif len(names) == 2:
        inner = _t("name", f"{names[0]} ו{names[1]}", roles["name"], fit_attr % (2, "0.5"))
        cls = "n1 joined"
    else:
        inner = _t("name", names[0], roles["name"], fit_attr % (2, "0.5"))
        cls = "n1"
    B.append(("names", f'<div class="blk b-names {cls}">{inner}</div>', 0))
    if view["subtitle"]:
        add("subtitle", _t("subtitle", view["subtitle"], roles["subtitle"]), 0)
    B[-1] = (B[-1][0], B[-1][1], 2)

    orn = ornaments.divider(tpl["id"])
    if orn:
        add("div", orn, 2)

    when = ""
    if view["date_intro"]:
        when += _t("intro", view["date_intro"], roles["intro"])
    layout = tpl.get("date_layout", "row")
    if layout == "big":
        when += (
            '<div class="when-big">'
            f'<div class="t r-{roles["weekday"]} weekday">{esc(view["weekday"])}</div>'
            f'<div class="t r-{roles["daynum"]} daynum">{_num(view["day_num"])}</div>'
            f'<div class="t r-{roles["month"]} month">{esc(view["month_name"])} {_num(view["year"])}</div>'
            "</div>"
        )
    elif layout == "stack":
        when += _t("weekday", view["weekday"], roles["weekday"])
        when += f'<div class="t r-{roles["date"]} date">{_num(view["date_num"])}</div>'
    else:
        when += (
            '<div class="when-row">'
            f'<span class="t r-{roles["weekday"]} weekday">{esc(view["weekday"])}</span>'
            '<span class="sep" aria-hidden="true"></span>'
            f'<span class="t r-{roles["date"]} date">{_num(view["date_num"])}</span>'
            "</div>"
        )
    if view["hebrew_date"]:
        when += _t("heb", view["hebrew_date"], roles["heb"])
    add("when", when, 1)

    if view["schedule"]:
        items = ""
        for it in view["schedule"]:
            place = _t("place", it["place"], roles["place"]) if it["place"] else ""
            if it["time"] and it["label"]:
                items += (
                    '<div class="item">'
                    f'<span class="t r-{roles["time"]} time">{_num(it["time"])}</span>'
                    '<span class="dot" aria-hidden="true"></span>'
                    f'<span class="t r-{roles["label"]} label">{_rich(it["label"])}</span>'
                    f"{place}</div>"
                )
            elif it["time"]:
                items += (
                    '<div class="item solo">'
                    f'<span class="t r-{roles["label"]} label">בשעה {_num(it["time"])}</span>'
                    f"{place}</div>"
                )
            else:
                items += f'<div class="item solo">{_t("label", it["label"], roles["label"])}{place}</div>'
        add("schedule", items, 1)

    where = ""
    if view["venue"]:
        where += _t("venue", view["venue"], roles["venue"])
    if view["address"]:
        where += _t("address", view["address"], roles["address"])
    if where:
        add("where", where, 1)

    if view["hosts"]:
        hs = ""
        for h in view["hosts"]:
            if ":" in h:
                k, v = h.split(":", 1)
                hs += (
                    f'<div class="t r-{roles["host"]} host"><span class="hk">{_rich(k.strip())}</span>'
                    f'<span class="hc">:</span> <span class="hv">{_rich(v.strip())}</span></div>'
                )
            else:
                hs += _t("host", h, roles["host"])
        add("hosts", hs, 1)

    tail = ""
    if view["closing"]:
        tail += _t("closing", view["closing"], roles["closing"])
    if view["note"]:
        tail += _t("note", view["note"], roles["note"])
    if tail:
        add("tail", tail, 0)
    if sample:
        add("sample", f'<div class="t r-label sample-badge">{SAMPLE_TEXT}</div>', 0)
    return B


def watermark_html():
    rows = []
    for r in range(9):
        cells = "".join(f"<span>{WATERMARK_TEXT}</span>" for _ in range(4))
        rows.append(f'<div class="wm-row" style="--r:{r}">{cells}</div>')
    return (
        '<div class="wm" aria-hidden="true"><div class="wm-grid">'
        + "".join(rows)
        + f'</div><div class="wm-main">{WATERMARK_TEXT}</div></div>'
    )


def css_text(tpl_id):
    with open(os.path.join(CSS_DIR, "base.css"), encoding="utf-8") as fh:
        base = fh.read()
    with open(os.path.join(CSS_DIR, f"{tpl_id}.css"), encoding="utf-8") as fh:
        own = fh.read()
    return base + "\n" + own


def font_plan(view, tpl):
    """Pick the font key for every role; switch a role whose text the font cannot draw."""
    plan = dict(tpl["fonts"])
    changes = []
    roles = dict(templates.DEFAULT_ROLES, **tpl.get("roles", {}))
    by_role = {}
    for field, role in roles.items():
        by_role.setdefault(role, []).extend(_texts_for(view, field))
    ascii_fix = {}
    for role, texts in by_role.items():
        key = plan[role]
        missing = set()
        for t in texts:
            missing |= set(fonts.missing_chars(key, t))
        if not missing:
            continue
        if missing <= set(fonts.GERSH_ASCII):
            ascii_fix[role] = sorted(missing)
            changes.append(f"{role}: {fonts.FONTS[key][2]} lacks {''.join(sorted(missing))}; using ASCII marks")
            continue
        fb, still = None, set()
        for cand in fonts.NIQQUD_FALLBACKS:
            still = set()
            for t in texts:
                still |= set(fonts.missing_chars(cand, t))
            if not still:
                fb = cand
                break
        if fb is None:
            raise ValueError(
                f"no vendored font can draw {''.join(sorted(still))!r} for role {role}; remove those characters"
            )
        plan[role] = fb
        changes.append(f"{role}: {fonts.FONTS[key][2]} lacks {''.join(sorted(missing))!r}; using {fonts.FONTS[fb][2]}")
    return plan, changes, ascii_fix


def _texts_for(view, field):
    if field in ("name",):
        return list(view["names"]) or [view["title"]]
    if field == "title":
        return [view["title"]]
    if field == "amp":
        return ["&"]
    if field in ("time", "date", "daynum", "age"):
        return [view["date_num"], view["big_number"], "0123456789:."]
    if field == "label":
        return [i["label"] for i in view["schedule"]] + ["בשעה"]
    if field == "place":
        return [i["place"] for i in view["schedule"]]
    if field == "host":
        return view["hosts"]
    if field == "intro":
        return [view["date_intro"]]
    if field == "heb":
        return [view["hebrew_date"]]
    if field == "month":
        return [view["month_name"], view["year"]]
    if field == "weekday":
        return [view["weekday"]]
    return [view.get(field, "")]


def build(view, fmt, proof=False, sample=False):
    """Return (html text, fit config) for one format."""
    tpl = templates.get(view["template"])
    g = geometry(fmt)
    f = FORMATS[fmt]
    plan, font_changes, ascii_fix = font_plan(view, tpl)
    v = dict(view)
    if ascii_fix:  # replace marks the chosen font lacks (for example Bellefair has no ״)
        v = _ascii_marks(v, tpl, ascii_fix)
    blocks = build_blocks(v, tpl, sample)
    parts = []
    for i, (name, blk, gap) in enumerate(blocks):
        parts.append(blk.replace('class="blk', f'style="--i:{i}" class="blk', 1))
        if gap and i < len(blocks) - 1:
            parts.append(f'<i class="sp" style="--g:{gap}"></i>')
    orn = ornaments.layers(tpl["id"], g, v)
    st, ss, sb, sl = f["safe"]
    pad = tpl.get("pad_fmt", {}).get(fmt, tpl.get("pad", (110, 110, 110)))
    vars_css = (
        f":root{{--W:{g['W']:.3f}px;--H:{g['H']:.3f}px;--bleed:{g['bleed']:.3f}px;"
        f"--tw:{g['tw']:.3f}px;--th:{g['th']:.3f}px;--u:{g['u']:.5f}px;--k:{f['k']};"
        f"--fsT:{st:.3f}px;--fsS:{ss:.3f}px;--fsB:{sb:.3f}px;"
        f"--pT:{pad[0]};--pS:{pad[1]};--pB:{pad[2]};"
        + "".join(f"--f-{role}:'{fonts.css_family(key)}';" for role, key in plan.items())
        + "}"
    )
    page_rule = ""
    if fmt == "print":
        page_rule = "@page{size:%.1fmm %.1fmm;margin:0}" % PRINT_PAGE_MM
    body_cls = f"fmt-{fmt} tpl-{tpl['id']} ev-{view['event']} hero-{view['hero']}"
    if proof:
        body_cls += " proof"
    if sample:
        body_cls += " sample"
    if view.get("has_niqqud"):
        body_cls += " has-niqqud"
    b = g["bleed"]
    fit_cfg = {
        "k": f["k"],
        "kMax": tpl.get("k_max", {}).get(fmt, f["k_max"]),
        "minSpace": 0.18,
        "kMin": 0.62,
        "minPx": f["min_px"],
        "formatSafe": {
            "left": b + sl,
            "top": b + st,
            "right": b + g["tw"] - ss,
            "bottom": b + g["th"] - sb,
        },
        "fontChanges": font_changes,
    }
    doc = (
        '<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8">'
        f"<title>{esc(view['event_label'])}</title>"
        f"<style>{fonts.font_face_css(list(plan.values()) + (['heebo'] if proof else []))}</style>"
        f"<style>{page_rule}{vars_css}\n{css_text(tpl['id'])}</style></head>"
        f'<body class="{body_cls}"><div class="page"><div class="trim">'
        f'<div class="bg" aria-hidden="true">{orn["bg"]}</div>'
        f'<div class="deco" aria-hidden="true">{orn["deco"]}</div>'
        f'<main class="safe"><div class="col">{"".join(parts)}</div></main>'
        f'<div class="over" aria-hidden="true">{orn.get("over", "")}</div>'
        "</div>"
        + (watermark_html() if proof else "")
        + "</div>"
        f"<script>window.__INV={json.dumps(fit_cfg, ensure_ascii=False)};</script>"
        "</body></html>"
    )
    return doc, fit_cfg


def _ascii_marks(view, tpl, ascii_fix):
    roles = dict(templates.DEFAULT_ROLES, **tpl.get("roles", {}))
    fields = {f for f, r in roles.items() if r in ascii_fix}
    v = dict(view)

    def fix(s):
        for k, a in fonts.GERSH_ASCII.items():
            s = s.replace(k, a)
        return s

    simple = {"bsd", "opening", "invite", "title", "subtitle", "venue", "address", "closing", "note", "weekday"}
    for fld in fields & simple:
        v[fld] = fix(v[fld])
    if "intro" in fields:
        v["date_intro"] = fix(v["date_intro"])
    if "heb" in fields:
        v["hebrew_date"] = fix(v["hebrew_date"])
    if "name" in fields:
        v["names"] = [fix(n) for n in v["names"]]
        v["title"] = fix(v["title"])
    if "host" in fields:
        v["hosts"] = [fix(h) for h in v["hosts"]]
    if "label" in fields or "place" in fields:
        v["schedule"] = [dict(i, label=fix(i["label"]), place=fix(i["place"])) for i in v["schedule"]]
    return v
