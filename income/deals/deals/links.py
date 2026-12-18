"""Affiliate links. This module opens nothing: it checks and fills in text.

The tool ships no AliExpress link format of its own: none could be read on an official page, and
a hand-built link that does not credit the owner would claim what it does not do. A link comes
from the owner's links file (made in the affiliate programme's own link tool), or from a link
template and a tracking id that the owner sets in the environment."""
import csv
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

from deals.errors import Refused

SITE = "https://www.aliexpress.com"
LINK_HOST = "s.click.aliexpress.com"  # where the affiliate programme's link tool puts its links
TRACKING_ENV = "DEALS_AE_TRACKING_ID"
TEMPLATE_ENV = "DEALS_AE_LINK_TEMPLATE"
_UNSAFE = re.compile(r"[\s\"'<>\\\x00-\x1f\x7f]")
_TRACKING = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_PRODUCT_PAGE = re.compile(r"^/(item|i)/")  # a product page on any of the shop's hosts


def product_url(url_path: str) -> str:
    """The plain product address, written for the owner; the tool never opens it."""
    return SITE + url_path


def accepted(url) -> bool:
    """True for an https address on aliexpress.com that is not a product page: no spaces, no
    login part, no port, at most 300 characters. A product page (`/item/<id>.html`, on any of
    the shop's hosts, with or without a query) is the plain address: it credits nobody, so it is
    never taken for an affiliate link."""
    if not isinstance(url, str) or len(url) > 300 or _UNSAFE.search(url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    return (parts.scheme == "https" and parts.netloc.lower() == host and host.endswith(".aliexpress.com")
            and not _PRODUCT_PAGE.match(parts.path))


def affiliate(url) -> bool:
    """True for an accepted address on the link tool's own host: the only kind of link the
    owner's links file may hold. Anything else posted under the "affiliate link" line could earn
    nothing and make that line untrue."""
    return accepted(url) and urlsplit(url).hostname.lower() == LINK_HOST


class Builder:
    """Fills the owner's link template with his tracking id and a product address."""

    def __init__(self, tracking_id: str, template: str):
        if not _TRACKING.match(tracking_id):
            raise Refused(f"{TRACKING_ENV} אינו מזהה תקין")
        if "{tracking_id}" not in template or "{url}" not in template:
            raise Refused(f"{TEMPLATE_ENV} חייב לכלול {{tracking_id}} ו-{{url}}")
        self._tracking_id, self._template = tracking_id, template
        if not accepted(self.link(SITE + "/item/1.html")):
            raise Refused(f"{TEMPLATE_ENV} אינו נותן כתובת https של aliexpress.com שאינה עמוד מוצר")

    def _fill(self, tracking_id: str, url: str) -> str:
        return self._template.replace("{tracking_id}", tracking_id).replace("{url}", quote(url, safe=""))

    def link(self, url: str) -> str:
        return self._fill(quote(self._tracking_id, safe=""), url)

    def masked(self, url: str) -> str:
        """The link with the tracking id hidden, for a dry run: the id is not printed."""
        return self._fill("***", url)


def builder_from_env(environ) -> Builder | None:
    """The link builder when the environment has both the tracking id and the template."""
    tracking_id = environ.get(TRACKING_ENV, "").strip()
    template = environ.get(TEMPLATE_ENV, "").strip()
    return Builder(tracking_id, template) if tracking_id and template else None


def link_for(post: dict, builder: Builder | None) -> str | None:
    """The post's affiliate link: the owner's own link first, then the template; None without."""
    if affiliate(post.get("link")):
        return post["link"]
    return builder.link(post["url"]) if builder else None


def read_links_file(path: Path) -> dict[str, str]:
    """The owner's links file, `product_id,url` per line (a header line is allowed). Every
    address must be an affiliate link; one that is not refuses the whole file."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = [row for row in csv.reader(f) if any(cell.strip() for cell in row)]
    except (OSError, UnicodeDecodeError, csv.Error):
        raise Refused("קובץ הקישורים לא נקרא") from None
    links = {}
    for number, row in enumerate(rows, 1):
        cells = [cell.strip() for cell in row]
        if number == 1 and cells[0].lower() == "product_id":
            continue
        if len(cells) != 2 or not cells[0].isdigit():
            raise Refused(f"שורה {number} בקובץ הקישורים אינה מזהה מוצר וכתובת")
        if not affiliate(cells[1]):
            raise Refused(f"שורה {number} בקובץ הקישורים אינה קישור שותפים: נדרשת כתובת https באתר {LINK_HOST} "
                          "מכלי הקישורים של תוכנית השותפים. כתובת מוצר רגילה אינה מזכה בעמלה")
        if links.get(cells[0], cells[1]) != cells[1]:
            raise Refused(f"שורה {number} בקובץ הקישורים: למוצר כבר יש קישור אחר")
        links[cells[0]] = cells[1]
    return links
