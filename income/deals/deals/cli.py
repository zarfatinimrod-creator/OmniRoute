"""The commands: plan, links, send, page, overlap.

Exit 0: done. Exit 2: refused, nothing written (the Hebrew line on stderr says why). Exit 3:
data unreadable or Telegram failed, nothing more written. No command prints a product id of the
shop bot's experiment, the bot token or the tracking id."""
import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

from deals import page, telegram, text
from deals.choose import choose, eligible
from deals.errors import Refused, Unreadable
from deals.experiment import excluded_ids, read_journal, week_recorded
from deals.links import affiliate, builder_from_env, link_for, product_url, read_links_file
from deals.pool import newest_week, parse_day, read_pool
from deals.store import (PROJECT, SHOP_STATE, append_posted, atomic_write, guard_out, planned_dates,
                         read_posted, read_posts, write_posts)

TOKEN_ENV = "DEALS_TELEGRAM_BOT_TOKEN"
CHAT_ENV = "DEALS_TELEGRAM_CHAT"
_TOKEN = re.compile(r"^\d{5,}:[A-Za-z0-9_-]{30,}$")
_CHAT = re.compile(r"^(@[A-Za-z][A-Za-z0-9_]{4,31}|-100\d{5,})$")


def _say(line: str) -> None:
    print(line, file=sys.stderr)


def _config() -> dict:
    return json.loads((PROJECT / "config.json").read_text(encoding="utf-8"))


def _day(value: str, what: str) -> str:
    try:
        return parse_day(value).isoformat()
    except ValueError:
        raise Refused(f"{what} חייב להיות תאריך בצורה YYYY-MM-DD") from None


def _titles(path: str, cfg: dict) -> dict[str, str]:
    """The Hebrew names written for products, product id to one short line."""
    try:
        titles = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("קובץ השמות בעברית לא נקרא") from None
    if not isinstance(titles, dict):
        raise Refused("קובץ השמות בעברית חייב להיות מיפוי ממזהה מוצר לשם")
    for name in titles.values():
        if not isinstance(name, str) or not name.strip() or "\n" in name or len(name) > 80:
            raise Refused("שם בעברית חייב להיות שורה אחת של עד 80 תווים")
        why = text.name_problem(name, cfg)
        if why:
            raise Refused(f"שם בעברית נפסל: {why}")
    return {str(pid): name.strip() for pid, name in titles.items()}


def _preview(posts: list[dict], cfg: dict) -> str:
    """posts.txt: the day's posts as they would be sent, for a person to read."""
    blocks = [f"--- {n}/{len(posts)} ---\n{text.post_text(post, cfg, link_for(post, None))}"
              for n, post in enumerate(posts, 1)]
    return "\n\n".join(blocks) + "\n"


def _write_day(out: Path, day: str, posts: list[dict], cfg: dict) -> None:
    write_posts(out, day, posts)
    atomic_write(out / day / "posts.txt", _preview(posts, cfg))
    atomic_write(out / day / "links-needed.txt", "".join(post["url"] + "\n" for post in posts))


def cmd_plan(args, environ) -> int:
    cfg = _config()
    out = guard_out(args.out, args.pool_dir, args.picks)
    week = args.week or newest_week(Path(args.pool_dir))
    if week is None:
        raise Unreadable("אין קובץ מאגר בתיקיית המאגר")
    week, day = _day(week, "השבוע"), _day(args.date, "התאריך")
    if parse_day(week).weekday() != 6:
        raise Refused("שבוע מזוהה בתאריך יום ראשון שלו")
    age = (parse_day(day) - parse_day(week)).days
    if not 0 <= age <= cfg["max_pool_age_days"]:
        raise Refused(f"המאגר של שבוע {week} אינו מתאים לתאריך {day}: מותר עד {cfg['max_pool_age_days']} ימים")
    count = cfg["posts_per_day"] if args.count is None else args.count
    if not 1 <= count <= 20:
        raise Refused("מספר הפוסטים ליום הוא בין 1 ל-20")
    journal = read_journal(Path(args.picks))
    if not week_recorded(journal, week):
        raise Refused(f"השבוע עוד לא נרשם: ביומן של בוט החנות אין עדיין בחירות וביקורות לשבוע {week}")
    rows = read_pool(Path(args.pool_dir), week)
    posted = read_posted(out)
    if any(row["date"] == day for row in posted):
        raise Refused(f"פוסטים של {day} כבר נשלחו; התכנון של היום הזה סגור")
    titles = _titles(args.titles, cfg) if args.titles else {}
    taken = {row["product_id"] for row in posted}
    nearby = Counter()  # per search query, the posts of the other days less than a week away
    for other in planned_dates(out):
        if other != day:
            others = read_posts(out, other)
            taken |= {post["product_id"] for post in others}
            if abs((parse_day(other) - parse_day(day)).days) < 7:
                nearby.update(post.get("query") for post in others)
    # Planning a day again keeps what a person already gave its products: links and Hebrew names.
    before = {post["product_id"]: post for post in read_posts(out, day) or []}
    kept_links = {pid: post["link"] for pid, post in before.items() if affiliate(post.get("link"))}
    posts = []
    for row in choose(eligible(rows, excluded_ids(journal), taken, cfg), day, count, cfg, nearby):
        title_he = (titles.get(row["product_id"]) or before.get(row["product_id"], {}).get("title_he")
                    or cfg["query_he"].get(row["query"]))
        if not title_he:
            raise Refused(f"אין שם בעברית לסוג המוצר: {row['query']}")
        # `listing_title` is the seller's own title, kept for the person who writes the Hebrew
        # name. It is unchecked sales text and is never part of a post or of the page.
        post = {
            "product_id": row["product_id"], "date": day, "week": week, "query": row["query"],
            "title_he": title_he, "listing_title": row["title"],
            "price_usd": row["price_usd"], "price_kind": row["price_kind"], "ship_usd": row["ship_usd"],
            "ship_assumed": row["ship_assumed"], "sold_floor": row["sold_floor"], "rating": row["rating"],
            "usd_ils": row["usd_ils"], "url": product_url(row["url_path"]),
        }
        if row["product_id"] in kept_links:
            post["link"] = kept_links[row["product_id"]]
        why = text.name_problem(title_he, cfg) or text.problem(text.post_text(post, cfg, post.get("link")), cfg)
        if why:
            raise Refused(f"פוסט נפסל: {why}")
        posts.append(post)
    if not posts:
        raise Refused(f"אין מוצרים מתאימים לתאריך {day} במאגר של שבוע {week}")
    _write_day(out, day, posts, cfg)
    missing = sum(1 for post in posts if not link_for(post, None))
    unnamed = sum(1 for post in posts if post["title_he"] == cfg["query_he"].get(post["query"]))
    print(f"תוכננו {len(posts)} פוסטים לתאריך {day} מהמאגר של שבוע {week}. בלי קישור שותפים: {missing}. "
          f"עם שם סוג המוצר בלבד, בלי שם שאדם כתב: {unnamed}.")
    return 0


def cmd_links(args, environ) -> int:
    cfg = _config()
    out = guard_out(args.out)
    links = read_links_file(Path(args.file))
    days = [_day(args.date, "התאריך")] if args.date else planned_dates(out)
    changed, matched = {}, set()
    for day in days:
        posts = read_posts(out, day)
        if posts is None:
            raise Refused(f"אין תכנון לתאריך {day}")
        for post in posts:
            link = links.get(post["product_id"])
            if link is None:
                continue
            matched.add(post["product_id"])
            if post.get("link") != link:
                post["link"] = link
                changed[day] = posts
    if not matched:
        raise Refused("אף קישור בקובץ אינו שייך לפוסט מתוכנן")
    for day, posts in changed.items():
        _write_day(out, day, posts, cfg)
    print(f"שויכו {len(matched)} קישורים לפוסטים. שורות בלי פוסט מתאים: {len(links) - len(matched)}.")
    return 0


def _allowed(posts: list[dict], picks: str, what: str) -> list[dict]:
    """The posts whose product is still outside the shop bot's experiment, re-read now: a
    later week may have recorded a product since the plan was made."""
    excluded = excluded_ids(read_journal(Path(picks)))
    kept = [post for post in posts if post["product_id"] not in excluded]
    if len(kept) < len(posts):
        _say(f"{len(posts) - len(kept)} {what}: המוצר נרשם בינתיים בניסוי של בוט החנות")
    return kept


def _deliver(token: str, chat: str, body: str, silent: bool, preview: bool, cfg: dict) -> int:
    """Sends one message; on a rate limit waits once as asked and tries once more, never a loop."""
    try:
        return telegram.send_message(token, chat, body, silent, preview)
    except telegram.RateLimited as limit:
        if limit.retry_after > cfg["retry_after_max_seconds"]:
            raise Unreadable(f"{limit}; עוצרים") from None
        time.sleep(max(limit.retry_after, cfg["seconds_between_messages"]))
        try:
            return telegram.send_message(token, chat, body, silent, preview)
        except telegram.TelegramError as error:
            raise Unreadable(f"ניסיון שני נכשל ({error}); עוצרים") from None
    except telegram.TelegramError as error:
        raise Unreadable(str(error)) from None


def cmd_send(args, environ) -> int:
    cfg = _config()
    out = guard_out(args.out, args.picks)
    day = _day(args.date, "התאריך")
    posts = read_posts(out, day)
    if posts is None:
        raise Refused(f"אין תכנון לתאריך {day}")
    posts = _allowed(posts, args.picks, "פוסטים הוסרו")
    posted = read_posted(out)
    done = {row["product_id"] for row in posted}
    todo = [post for post in posts if post["product_id"] not in done]
    builder = builder_from_env(environ)
    token, chat = environ.get(TOKEN_ENV, "").strip(), environ.get(CHAT_ENV, "").strip()
    if args.dry_run:
        unlinked = sum(1 for post in todo if not link_for(post, builder))
        print(f"ריצה יבשה: דבר לא נשלח. {len(todo)} פוסטים לתאריך {day}; "
              f"{unlinked} מהם בלי קישור שותפים ולא יישלחו עד שיהיה.")
        for n, post in enumerate(todo, 1):
            # A link built from the tracking id is shown with the id hidden.
            link = post.get("link") if link_for(post, None) else (builder.masked(post["url"]) if builder else None)
            print(f"\n--- {n}/{len(todo)} ---\n{text.post_text(post, cfg, link)}")
        return 0
    # A run that was meant to post and cannot is a failure, not a quiet dry run: a scheduled run
    # that lost its environment must not report success.
    if not (token and chat):
        raise Refused(f"אין {TOKEN_ENV} או {CHAT_ENV} בסביבה; דבר לא נשלח. לתצוגה בלי שליחה: --dry-run")
    if not _TOKEN.match(token) or not _CHAT.match(chat):
        raise Refused(f"{TOKEN_ENV} או {CHAT_ENV} אינם בצורה הנכונה")
    ready = [(post, link_for(post, builder)) for post in todo]
    ready = [(post, link) for post, link in ready if link]
    if len(ready) < len(todo):
        _say(f"{len(todo) - len(ready)} פוסטים בלי קישור שותפים לא נשלחים")
    if todo and not ready:
        raise Refused("אין קישור שותפים לאף פוסט; דבר לא נשלח")
    first_of_day = not any(row["date"] == day for row in posted)
    for n, (post, link) in enumerate(ready):
        if n:
            time.sleep(cfg["seconds_between_messages"])
        body = text.post_text(post, cfg, link)
        silent = not (first_of_day and n == 0)
        message_id = _deliver(token, chat, body, silent, not args.no_preview, cfg)
        append_posted(out, {"date": day, "week": post["week"], "product_id": post["product_id"],
                            "message_id": message_id})
    print(f"נשלחו {len(ready)} פוסטים לתאריך {day}. כבר נשלחו קודם: {len(posts) - len(todo)}.")
    return 0


def cmd_page(args, environ) -> int:
    cfg = _config()
    out = guard_out(args.out, args.picks)
    days = cfg["page_days"] if args.days is None else args.days
    if days < 1:
        raise Refused("מספר הימים בעמוד הוא 1 לפחות")
    planned = {day: {post["product_id"]: post for post in read_posts(out, day)} for day in planned_dates(out)}
    if args.preview:
        posts = [post for day in sorted(planned, reverse=True) for post in planned[day].values()]
        posts = _allowed(posts, args.picks, "פוסטים לא מוצגים")
        cards = [(post, link_for(post, None)) for post in posts]
        target = out / "preview" / "index.html"
    else:
        builder = builder_from_env(environ)
        sent = sorted(read_posted(out), key=lambda row: row["date"], reverse=True)  # stable: send order kept
        posts = [planned.get(row["date"], {}).get(row["product_id"]) for row in sent]
        posts = _allowed([post for post in posts if post], args.picks, "פוסטים לא מוצגים")
        cards = [(post, link_for(post, builder)) for post in posts]
        unlinked = sum(1 for _, link in cards if not link)
        if unlinked:
            _say(f"{unlinked} פוסטים שנשלחו לא מוצגים: אין להם קישור שותפים בסביבה הזאת")
        cards = [(post, link) for post, link in cards if link]
        target = out / "site" / "index.html"
    if cards:
        newest = parse_day(cards[0][0]["date"])
        cards = [(post, link) for post, link in cards if (newest - parse_day(post["date"])).days < days]
    atomic_write(target, page.render(cards, cfg, draft=args.preview))
    print(f"נכתב {'עמוד טיוטה' if args.preview else 'העמוד'} עם {len(cards)} מוצרים: {target}")
    return 0


def cmd_overlap(args, environ) -> int:
    out = guard_out(args.out, args.picks)
    weeks = {}
    for row in read_journal(Path(args.picks)):
        weeks.setdefault(str(row["product_id"]).strip(), set()).add(str(row.get("week")))
    # A post is sent only while its product is outside the journal, so each of these was
    # recorded by the experiment after it was posted. The ids go to the file, never to the screen.
    found = [
        {"product_id": row["product_id"], "posted": row["date"], "experiment_weeks": sorted(weeks[row["product_id"]])}
        for row in read_posted(out) if row["product_id"] in weeks
    ]
    atomic_write(out / "overlap.json", json.dumps(found, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(f"{len(found)} מוצרים שפורסמו נרשמו אחר כך בניסוי של בוט החנות. הרשימה: {out / 'overlap.json'}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="deals", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, picks=True):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        sub.add_argument("--out", required=True, help="output folder, outside the repository")
        if picks:
            sub.add_argument("--picks", default=str(SHOP_STATE / "picks.jsonl"), help="the shop bot's picks journal")
        return sub

    plan = command("plan", cmd_plan)
    plan.add_argument("--pool-dir", default=str(SHOP_STATE / "pool"), help="the shop bot's pool folder")
    plan.add_argument("--week", help="the pool week (its Sunday, YYYY-MM-DD); default: the newest pool file")
    plan.add_argument("--date", required=True, help="the day the posts are for, YYYY-MM-DD")
    plan.add_argument("--titles", help="JSON file: product id to a short Hebrew name")
    plan.add_argument("--count", type=int, help="posts for the day (default: config posts_per_day)")

    links = command("links", cmd_links, picks=False)
    links.add_argument("--file", required=True, help="CSV of product_id,url from the affiliate link tool")
    links.add_argument("--date", help="one planned day; default: every planned day")

    send = command("send", cmd_send)
    send.add_argument("--date", required=True)
    send.add_argument("--dry-run", action="store_true", help="print the posts, send nothing")
    send.add_argument("--no-preview", action="store_true", help="turn Telegram's link preview off")

    site = command("page", cmd_page)
    site.add_argument("--days", type=int, help="days of posts on the page (default: config page_days)")
    site.add_argument("--preview", action="store_true", help="a draft page of the planned posts, to preview/")

    command("overlap", cmd_overlap)
    return parser


def main(argv=None, environ=None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.run(args, os.environ if environ is None else environ)
    except Refused as error:
        _say(f"סירוב: {error}")
        return 2
    except Unreadable as error:
        _say(f"לא נקרא: {error}")
        return 3
