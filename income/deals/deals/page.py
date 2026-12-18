"""The deals page: one right-to-left Hebrew HTML file that asks the network for nothing.

No script, no image, no web font, no stylesheet file: inline CSS and the reader's own fonts.
The only addresses in it are the affiliate links, each marked rel="sponsored"."""
from html import escape

from deals import text

BANNER = "פרסומת. כל הקישורים בעמוד הם קישורי שותפים של AliExpress: קנייה דרכם מזכה אותנו בעמלה."
TAG = "פרסומת · AliExpress"
BUTTON = "לעמוד המוצר ב-AliExpress"
NO_LINK = "אין עדיין מזהה שותפים"
DRAFT = "טיוטה לבדיקה. לא לפרסום."
EMPTY = "עדיין לא פורסמו מוצרים."
NOT_TESTED = "המוצרים נבחרים לפי נתוני עמוד החיפוש (מחיר, נמכרו, דירוג); לא בדקנו אותם פיזית."
NAMES = "שם כל מוצר נכתב לפי כותרת המוצר באתר AliExpress."

# Colour tokens per theme. PAIRS lists every (text, background) pair the page uses; a test
# checks each for a contrast of at least 4.5:1.
THEMES = {
    "light": {"bg": "#f4f1ea", "card": "#ffffff", "ink": "#1c1f23", "muted": "#555c66", "line": "#d6d0c2",
              "strip": "#1c1f23", "strip-ink": "#f4f1ea", "go": "#0f5e59", "go-ink": "#ffffff",
              "draft": "#8a1c1c", "draft-ink": "#ffffff"},
    "dark": {"bg": "#121416", "card": "#1b1f23", "ink": "#e8e6e1", "muted": "#a9b0b8", "line": "#343b42",
             "strip": "#e8e6e1", "strip-ink": "#121416", "go": "#8fd6cc", "go-ink": "#0b1f1d",
             "draft": "#f2b8b5", "draft-ink": "#2a0c0b"},
}
PAIRS = (("ink", "bg"), ("ink", "card"), ("muted", "bg"), ("muted", "card"), ("strip-ink", "strip"),
         ("go-ink", "go"), ("draft-ink", "draft"))


def _tokens(theme: str) -> str:
    return "".join(f"--{name}:{value};" for name, value in THEMES[theme].items())


CSS = (
    ":root{" + _tokens("light") + "color-scheme:light dark}"
    "@media (prefers-color-scheme:dark){:root{" + _tokens("dark") + "}}"
    "*{box-sizing:border-box}"
    "html{-webkit-text-size-adjust:100%}"
    "body{margin:0;background:var(--bg);color:var(--ink);"
    'font-family:system-ui,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.5}'
    # The two top bars span the window; their text lines up with the 1040px column below.
    ".strip,.draft{margin:0;padding:10px max(16px,calc(50% - 504px))}"
    ".strip{background:var(--strip);color:var(--strip-ink);font-size:14px}"
    ".draft{background:var(--draft);color:var(--draft-ink);font-weight:700}"
    ".wrap{max-width:1040px;margin:0 auto;padding:0 16px 32px}"
    "h1{margin:24px 0 4px;font-size:26px;line-height:1.25}"
    ".sub{margin:0 0 8px;color:var(--muted)}"
    "h2{margin:28px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line);font-size:15px;"
    "font-weight:600;color:var(--muted)}"
    ".grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}"
    ".card{display:flex;flex-direction:column;min-width:0;padding:16px;background:var(--card);"
    "border:1px solid var(--line);border-radius:10px}"
    ".tag{margin:0 0 8px;font-size:13px;color:var(--muted)}"
    "h3{margin:0 0 12px;font-size:18px;line-height:1.35;overflow-wrap:anywhere}"
    ".price{margin:0;font-size:28px;font-weight:700;line-height:1.2}"
    ".ils{margin:0;color:var(--muted);font-size:14px}"
    ".kind{margin:0 0 12px;color:var(--muted);font-size:14px}"
    "dl{margin:0 0 12px;padding:10px 0 0;border-top:1px solid var(--line);font-size:15px}"
    "dl div{display:flex;gap:8px;padding:2px 0}"
    "dt{flex:0 0 4.2em;color:var(--muted)}"
    "dd{margin:0;min-width:0;overflow-wrap:anywhere}"
    ".sum{font-weight:700}"
    ".seen{margin:0 0 14px;font-size:13px;color:var(--muted)}"
    ".vat{margin:0 0 14px;font-size:14px}"
    ".go{display:flex;align-items:center;justify-content:center;min-height:48px;margin:auto 0 0;"
    "padding:10px 14px;border-radius:8px;background:var(--go);color:var(--go-ink);font-weight:700;"
    "text-align:center;text-decoration:none}"
    ".go:focus-visible{outline:3px solid var(--ink);outline-offset:2px}"
    ".off{background:transparent;color:var(--muted);border:1px dashed var(--muted);font-weight:400}"
    ".info{margin-top:32px;padding:16px;border:1px solid var(--line);border-radius:10px}"
    ".info h2{margin:0 0 8px;padding:0;border:0;font-size:16px;color:var(--ink)}"
    ".info ul{margin:0;padding:0 20px 0 0}"
    ".info li{margin:6px 0}"
    ".empty{margin:32px 0;color:var(--muted)}"
    "footer{margin-top:24px;font-size:13px;color:var(--muted)}"
)


def _card(post: dict, link: str | None, cfg: dict) -> str:
    e = escape
    parts = [
        '<article class="card">',
        f'<p class="tag">{e(TAG)}</p>',
        f"<h3>{e(post['title_he'])}</h3>",
        f'<p class="price"><bdi>{e(text.money(post["price_usd"]))}$</bdi></p>',
        f'<p class="ils">בערך {e(text.ils(text.shekels(post)))}, לפי שער {e(text.rate(post))}</p>',
        f'<p class="kind">{e(text.price_kind(post))}</p>',
        "<dl>",
        f"<div><dt>משלוח</dt><dd>{e(text.ship_line(post).split(': ', 1)[1])}</dd></div>",
        f'<div class="sum"><dt>סה&quot;כ</dt><dd>כ-{e(text.ils(text.total_shekels(post)))} משוער, עם משלוח</dd></div>',
        f"<div><dt>נמכרו</dt><dd>{post['sold_floor']:,} ומעלה</dd></div>",
        f"<div><dt>דירוג</dt><dd>{post['rating']:.1f}</dd></div>",
        "</dl>",
        f'<p class="seen">נמכרו ודירוג כפי שהוצגו בעמוד החיפוש בשבוע של {e(text.he_date(post["week"]))}.</p>',
    ]
    if text.over_vat_ceiling(post, cfg):
        parts.append(f'<p class="vat">{e(text.vat_line(cfg))}</p>')
    if link:
        parts.append(f'<a class="go" href="{e(link, quote=True)}" rel="sponsored noopener">{e(BUTTON)}</a>')
    else:
        parts.append(f'<p class="go off">{e(NO_LINK)}</p>')
    parts.append("</article>")
    return "".join(parts)


def info_lines(cfg: dict) -> list[str]:
    """The fixed box of what a buyer should know, the same on every build."""
    return [
        f"הזמנה של {text.usd(cfg['vat_ceiling_usd'])} ומעלה חייבת במע\"מ {round(cfg['vat_rate'] * 100)}% בייבוא "
        f"(נכון ל-{text.he_date(cfg['vat_as_of'])}).",
        "המחירים משתנים ולפעמים מותנים בתנאי מבצע. בדקו את המחיר והמשלוח בעמוד המוצר לפני הקנייה.",
        "\"סה\"כ משוער\" הוא המחיר עם המשלוח בשקלים; כשהמשלוח לא הוצג בעמוד החיפוש, הוא הערכה גסה שלנו.",
        NOT_TESTED,
        NAMES,
        "המחיר בשקלים הוא הערכה לפי שער הדולר של אותו שבוע, בלי עמלות המרה.",
        "\"נמכרו\" הוא מספר מעוגל שהאתר מציג לכל העולם, לא רק לישראל.",
    ]


def render(cards: list[tuple[dict, str | None]], cfg: dict, draft: bool = False) -> str:
    """The whole page. `cards` are (post, link) newest first; a card without a link is drawn
    with a plain note in place of the button (drafts only: the real page gets linked cards)."""
    e = escape
    out = [
        '<!doctype html>\n<html lang="he" dir="rtl">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">\n"
        f"<title>{e(cfg['site_title'])}</title>\n<style>{CSS}</style>\n</head>\n<body>\n",
        f'<p class="strip">{e(BANNER)}</p>\n',
    ]
    if draft:
        out.append(f'<p class="draft">{e(DRAFT)}</p>\n')
    out.append(f'<div class="wrap">\n<header><h1>{e(cfg["site_title"])}</h1>'
               '<p class="sub">מוצרים מ-AliExpress לפי הנתונים שהוצגו בעמוד החיפוש: מחיר, משלוח, נמכרו ודירוג.</p>'
               "</header>\n<main>\n")
    if not cards:
        out.append(f'<p class="empty">{e(EMPTY)}</p>\n')
    day = None
    for post, link in cards:
        if post["date"] != day:
            if day is not None:
                out.append("</div>\n")
            day = post["date"]
            out.append(f'<h2>{e(text.he_date(day))}</h2>\n<div class="grid">\n')
        out.append(_card(post, link, cfg) + "\n")
    if day is not None:
        out.append("</div>\n")
    out.append('</main>\n<section class="info"><h2>כדאי לדעת</h2><ul>'
               + "".join(f"<li>{e(line)}</li>" for line in info_lines(cfg)) + "</ul></section>\n")
    if cards:
        out.append(f"<footer>עדכון אחרון: {e(text.he_date(cards[0][0]['date']))}</footer>\n")
    out.append("</div>\n</body>\n</html>\n")
    return "".join(out)
