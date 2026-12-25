"""Checks a Fiverr gig text against the limits in Fiverr's help center.

Sources (help.fiverr.com, read 2026-12-06):
  "Creating a Gig" (article 360010451397, edited 2026-08-02): title starts "I will",
      avoid & / " +; up to 5 tags; up to 3 packages, each with delivery days, at least
      1 revision and a USD price of at least $5; description up to 1,200 characters;
      up to 10 FAQs; up to 3 images.
  "Creating a Fiverr Pro Gig" (29454478348433, edited 2026-06-10): title "up to 80
      characters", keep it under 50 so it is not cut off. Used for regular gigs too.
  "Requirements and guidelines for your Gig" (360011421218, edited 2026-08-30): no
      contact details; the description must be in English.
  "Creating Gig images" (15863342952977, edited 2026-10-11): 1280x769 px recommended,
      at most 10 words of text on an image.
  "Managing Gig extras" (360014487758, edited 2026-07-06): extras need at least one active
      gig, and are added on the Pricing tab when editing a gig.
Limits not stated on those pages (tag length, package and extra name and description length)
use cautious values and are marked ASSUMED.
"""

from __future__ import annotations

import re

TITLE_PREFIX = "I will"
TITLE_MAX = 80
TITLE_CARD = 50
TITLE_AVOID = '&/"+'
DESCRIPTION_MAX = 1200
TAGS_MAX = 5
TAG_MAX_CHARS = 20          # ASSUMED
FAQ_MAX = 10
PACKAGES = 3
PACKAGE_NAME_MAX = 35       # ASSUMED
PACKAGE_DESC_MAX = 100      # ASSUMED
EXTRA_NAME_MAX = 35         # ASSUMED, same as a package name
EXTRA_DESC_MAX = 100        # ASSUMED
MIN_PRICE = 5
IMAGE_SIZE = (1280, 769)
IMAGE_WORDS_MAX = 10
AI_LINE = "AI-assisted, every line checked by a native Hebrew speaker"

_CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|https?://|www\.|\+?\d[\d\s-]{7,}\d|whats ?app|telegram", re.I)
# Words that would claim a track record the seller does not have yet.
_CLAIMS = re.compile(r"\b(years? of experience|experienced|expert|clients? (love|trust)|reviews?|"
                     r"satisfied|guarantee[ds]?|best|#1|top[- ]rated|professional translator|certified translator)\b", re.I)


def check_gig(g: dict, price_ranges=None) -> list[str]:
    """Return a list of problems (empty when the gig text is within every limit)."""
    out = []
    t = g.get("title", "")
    if not t.startswith(TITLE_PREFIX + " "):
        out.append(f"title must start with '{TITLE_PREFIX} '")
    if len(t) > TITLE_MAX:
        out.append(f"title is {len(t)} characters (max {TITLE_MAX})")
    elif len(t) > TITLE_CARD:
        out.append(f"title is {len(t)} characters; the card cuts it after {TITLE_CARD}")
    bad = [c for c in TITLE_AVOID if c in t]
    if bad:
        out.append(f"title has characters Fiverr asks to avoid: {''.join(bad)}")
    d = g.get("description", "")
    if len(d) > DESCRIPTION_MAX:
        out.append(f"description is {len(d)} characters (max {DESCRIPTION_MAX})")
    if AI_LINE not in d:
        out.append("description lacks the AI line")
    tags = g.get("tags", [])
    if len(tags) != TAGS_MAX:
        out.append(f"{len(tags)} tags (use all {TAGS_MAX})")
    for tag in tags:
        if len(tag) > TAG_MAX_CHARS:
            out.append(f"tag '{tag}' is longer than {TAG_MAX_CHARS} characters")
    faq = g.get("faq", [])
    if not 1 <= len(faq) <= FAQ_MAX:
        out.append(f"{len(faq)} FAQs (1 to {FAQ_MAX})")
    pk = g.get("packages", [])
    if len(pk) != PACKAGES:
        out.append(f"{len(pk)} packages (expected {PACKAGES})")
    for i, p in enumerate(pk):
        name = p.get("name", "")
        if len(name) > PACKAGE_NAME_MAX:
            out.append(f"package {i + 1} name longer than {PACKAGE_NAME_MAX}")
        if len(p.get("description", "")) > PACKAGE_DESC_MAX:
            out.append(f"package {i + 1} description longer than {PACKAGE_DESC_MAX}")
        if p.get("price", 0) < MIN_PRICE:
            out.append(f"package {i + 1} price below ${MIN_PRICE}")
        if p.get("revisions", 0) < 1:
            out.append(f"package {i + 1} needs at least 1 revision")
        if p.get("days", 0) < 1:
            out.append(f"package {i + 1} needs delivery days")
        if price_ranges:
            lo, hi = price_ranges[i]
            if not lo <= p.get("price", 0) <= hi:
                out.append(f"package {i + 1} price ${p.get('price')} outside ${lo}-{hi}")
    for e in g.get("extras", []):
        if len(e.get("name", "")) > EXTRA_NAME_MAX:
            out.append(f"extra name '{e.get('name')}' longer than {EXTRA_NAME_MAX}")
        if not e.get("description") or len(e["description"]) > EXTRA_DESC_MAX:
            out.append(f"extra '{e.get('name')}' needs a description of 1 to {EXTRA_DESC_MAX} characters")
    if [p.get("price", 0) for p in pk] != sorted(p.get("price", 0) for p in pk):
        out.append("package prices must rise from Basic to Premium")
    texts = [t, d] + tags + [x for q in faq for x in (q.get("q", ""), q.get("a", ""))]
    texts += [x for p in pk + g.get("extras", []) for x in (p.get("name", ""), p.get("description", ""))]
    texts += [r.get("question", "") for r in g.get("requirements", [])]
    for s in texts:
        if _CONTACT.search(s):
            out.append(f"contact detail or link in: {s[:50]}")
        m = _CLAIMS.search(s)
        if m:
            out.append(f"claim word '{m.group(0)}' in: {s[:50]}")
    if not g.get("requirements"):
        out.append("no buyer requirements")
    for img in g.get("images", []):
        n = count_words(img.get("text", ""))
        if n > IMAGE_WORDS_MAX:
            out.append(f"image '{img.get('file')}' has {n} words (max {IMAGE_WORDS_MAX})")
    return out


def count_words(text: str) -> int:
    """Words as a reader counts them: tokens with at least one letter or digit."""
    return sum(1 for tok in text.split() if re.search(r"\w", tok))
