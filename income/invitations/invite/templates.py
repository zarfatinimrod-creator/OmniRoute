"""Template registry: 17 designs, each with its fonts, the events it suits and its layout options.

Every template has a CSS file css/<id>.css and ornaments drawn in code (invite/ornaments.py).
"""

DEFAULT_ROLES = {
    "bsd": "label",
    "opening": "text",
    "invite": "text",
    "title": "label",
    "name": "display",
    "amp": "display",
    "subtitle": "text",
    "intro": "text",
    "weekday": "label",
    "date": "label",
    "heb": "label",
    "daynum": "display",
    "month": "label",
    "time": "label",
    "label": "text",
    "place": "text",
    "venue": "text",
    "address": "text",
    "host": "text",
    "closing": "text",
    "note": "label",
    "age": "display",
}

T = {}


def _add(tid, name, style, events, fonts, **kw):
    T[tid] = dict(id=tid, name=name, style=style, events=events, fonts=fonts, **kw)


# --- classic / elegant ----------------------------------------------------------------------
_add(
    "classic-gold",
    "זהב קלאסי",
    "classic",
    ["wedding", "engagement", "sheva_brachot"],
    {"display": "frankruhllibre", "text": "frankruhllibre", "label": "heebo"},
    pad=(175, 125, 175),
)
_add(
    "midnight-botanical",
    "בוטני לילי",
    "classic",
    ["wedding", "engagement", "sheva_brachot"],
    {"display": "bellefair", "text": "davidlibre", "label": "assistant"},
    pad=(230, 120, 230),
    amp="&",
)
_add(
    "blush-arch",
    "קשת ורודה",
    "classic",
    ["engagement", "bat_mitzvah", "wedding"],
    {"display": "davidlibre", "text": "assistant", "label": "assistant"},
    pad=(250, 150, 140),
)
_add(
    "henna-royal",
    "חינה מלכותית",
    "classic",
    ["henna"],
    {"display": "suezone", "text": "assistant", "label": "assistant"},
    pad=(250, 125, 200),
    # chat is 1350 high: the bottom medallions sit in the corners, so the centred column may run lower
    pad_fmt={"chat": (250, 125, 120)},
)
_add(
    "tallit",
    "טלית",
    "classic",
    ["bar_mitzvah", "brit"],
    {"display": "frankruhllibre", "text": "frankruhllibre", "label": "heebo"},
    pad=(250, 115, 250),
)
_add(
    "pressed-flowers",
    "פרחים מיובשים",
    "classic",
    ["bat_mitzvah", "engagement"],
    {"display": "bellefair", "text": "assistant", "label": "assistant"},
    pad=(200, 120, 200),
)
_add(
    "sky-olive",
    "תכלת וזית",
    "classic",
    ["brit", "sheva_brachot"],
    {"display": "notoserifhebrew", "text": "notoserifhebrew", "label": "assistant"},
    pad=(150, 120, 150),
)
_add(
    "noir-gold",
    "שחור וזהב",
    "classic",
    ["adult_birthday", "bar_mitzvah"],
    {"display": "bellefair", "text": "heebo", "label": "heebo"},
    pad=(150, 140, 150),
    big_number="flow",
)

# --- modern / minimal -----------------------------------------------------------------------
_add(
    "minimal-ink",
    "דיו מינימלי",
    "modern",
    ["wedding", "engagement", "adult_birthday", "graduation"],
    {"display": "heebo", "text": "heebo", "label": "heebo"},
    pad=(110, 110, 110),
    date_layout="big",
)
_add(
    "henna-sand",
    "חינה בגווני חול",
    "modern",
    ["henna", "engagement"],
    {"display": "secularone", "text": "assistant", "label": "assistant"},
    pad=(470, 120, 120),
    pad_fmt={"chat": (370, 120, 100)},
)
_add(
    "navy-thirteen",
    "כחול עמוק",
    "modern",
    ["bar_mitzvah", "bat_mitzvah"],
    {"display": "heebo", "text": "heebo", "label": "heebo"},
    pad=(130, 120, 130),
    big_number="deco",
)
_add(
    "sage-minimal",
    "מרווה",
    "modern",
    ["brit", "housewarming", "bat_mitzvah", "graduation"],
    {"display": "rubik", "text": "rubik", "label": "rubik"},
    pad=(150, 140, 150),
)
_add(
    "retro-poster",
    "פוסטר",
    "modern",
    ["adult_birthday", "graduation", "kids_birthday"],
    {"display": "secularone", "text": "rubik", "label": "rubik"},
    pad=(120, 110, 120),
)
_add(
    "home-line",
    "קו הבית",
    "modern",
    ["housewarming"],
    {"display": "rubik", "text": "assistant", "label": "assistant"},
    pad=(380, 120, 130),
)
_add(
    "grad-night",
    "לילה של סיום",
    "modern",
    ["graduation"],
    {"display": "rubik", "text": "rubik", "label": "rubik"},
    pad=(330, 120, 140),
)

# --- playful (kids) -------------------------------------------------------------------------
_add(
    "confetti",
    "קונפטי",
    "playful",
    ["kids_birthday"],
    {"display": "fredoka", "text": "varelaround", "label": "varelaround"},
    pad=(150, 130, 150),
    big_number="flow",
)
_add(
    "balloons",
    "בלונים",
    "playful",
    ["kids_birthday"],
    {"display": "secularone", "text": "varelaround", "label": "varelaround"},
    pad=(400, 120, 140),
    pad_fmt={"chat": (300, 120, 110), "print": (430, 120, 140)},
    big_number="flow",
)

DEFAULTS = {
    "wedding": "classic-gold",
    "engagement": "blush-arch",
    "henna": "henna-royal",
    "bar_mitzvah": "tallit",
    "bat_mitzvah": "pressed-flowers",
    "brit": "sky-olive",
    "kids_birthday": "confetti",
    "adult_birthday": "noir-gold",
    "sheva_brachot": "midnight-botanical",
    "housewarming": "home-line",
    "graduation": "grad-night",
}


def get(tid):
    if tid not in T:
        raise ValueError(f"unknown template {tid!r}; use one of: {', '.join(sorted(T))}")
    return T[tid]


def default_for(event):
    return DEFAULTS[event]


def for_event(event):
    return [t for t in T.values() if event in t["events"]]
