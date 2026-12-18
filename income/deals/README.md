# deals

A Hebrew AliExpress deals channel (Telegram) and a static deals page, fed read-only by the shop
bot's weekly pool file. Each post is marked as an advertisement on its first line and shows only
what the pool row shows: price, shipping, an estimated total of the two in shekels, the "sold"
count and the rating, with the week they were read. The product is named by a short Hebrew name;
the seller's own listing title is never published.

Python 3.10+ standard library only. No pip package, no font, no image, no script on the page.

## What it never does

- **It never posts a product of the shop bot's experiment.** Every product id in
  `shop-bot/state/picks.jsonl` is excluded: either arm (pick or control), any week, counted or
  not. The journal is read again at `plan`, at `send` and at `page`, so a product recorded after
  the plan was made is dropped before it goes out. A week whose picks and controls are not both
  recorded yet is refused. A torn journal line stops the tool (exit 3). Tests:
  `tests/test_experiment.py`.
- **It never reads AliExpress.** The only input about a product is the pool file. A product
  address is text that is written down, never opened. The only network code is
  `deals/telegram.py`, and it talks to `api.telegram.org` only. Tests: `tests/test_safety.py`.
- **It writes nothing under `shop-bot/` or anywhere in the repository.** `--out` is refused when it
  resolves inside either.
- **It prints no secret.** The bot token and the tracking id are read from the environment and
  never written to a file, to the screen or into an error text. The tracking id leaves only inside
  the affiliate links that are published.
- **It never publishes the seller's listing title.** That title is unchecked sales text
  ("durable", "universal", "compatible with ...", brand names). It is kept in `posts.json` as
  `listing_title` for the person who writes the Hebrew name, and it reaches no post, no preview
  file, no dry run and no page. Tests: `tests/test_text.py`.
- **It never takes a plain product address for an affiliate link.** See `links` below.

## Commands

Run from this folder. `<out>` is a folder outside the repository. `<week>` is the pool week (its
Sunday); the default is the newest pool file. The shop bot's files are found relative to the
repository (`shop-bot/state/pool`, `shop-bot/state/picks.jsonl`); `--pool-dir` and `--picks`
override them.

```
python3 -m deals plan  --out <out> --date YYYY-MM-DD [--week <week>] [--titles he.json] [--count N]
python3 -m deals links --out <out> --file links.csv [--date YYYY-MM-DD]
python3 -m deals send  --out <out> --date YYYY-MM-DD [--dry-run] [--no-preview]
python3 -m deals page  --out <out> [--days N] [--preview]
python3 -m deals overlap --out <out>
```

Exit 0: done. Exit 2: refused, nothing written (the Hebrew line on stderr says why). Exit 3: data
unreadable or Telegram failed, nothing more written.

### plan

Chooses the day's posts (config `posts_per_day`, 5) from the week's pool and writes
`<out>/<date>/posts.json`, `posts.txt` (the posts as they would be sent) and `links-needed.txt`
(the plain product addresses, for making affiliate links).

A row may be posted when it is outside the experiment, has a rating of at least `min_rating`, a
"sold" floor of at least `min_sold_floor` and a price of at least `min_price_usd` (3.00 dollars),
its listing title holds no word of `listing_banned_words`, it was not posted or planned for
another day, and the pool is at most `max_pool_age_days` old on that day. The price floor leaves
out the search page's cents-level prices: such a price is likely to carry terms (a bundle, a first
order) that a reader does not get at checkout. The pool cannot tell.

`listing_banned_words` names product kinds the channel never posts: step-count fakers (pedometer,
step counter, wiggler, shaker), fakes and replicas, spy gear and hidden cameras, trackers for
people, weapons and knives, vapes and e-cigarettes, adult, medical, supplements and pills. Each
is matched on whole words of the seller's listing title, case ignored; a space or a hyphen inside
an entry matches any run of spaces and hyphens ("step counter" finds "Step-Counter"). Whole words:
"pill" stops "Pill Box" and not "Pillow". The real case that led to it: "Phone Swing Shaker
Pedometer Step Counter Mobile Wiggler", a phone shaker that fakes a step count.

Order: with `prefer_shown_shipping` (true), the rows whose shipping the search card showed come
first, because their total is a reading and not our guess; then rating, then "sold", then a list
price before a sale price; equal rows in an order fixed by the day. The price itself is not a key.
At most `max_per_query_per_day` (2) per search query on a day and `max_per_query_per_week` (4) in
any seven days, counted over the planned days less than seven days before or after the day. A day
with nothing left is refused (exit 2). The same input gives the same files, byte for byte.
Planning a day again rewrites it and keeps the links and Hebrew names already given; a day whose
posts went out is closed.

`--titles` is a JSON object from product id to a short Hebrew name, written and checked by a
person from the `listing_title` field of `posts.json`. A name is refused when it holds a word that
claims quality, durability, fit or a brand (config `name_banned_words`): nobody checked those.
Without a name the Hebrew line is the product type of the search query (config `query_he`), and
`plan` prints how many posts carry only that. The usual order of work: `plan`, write the names,
`plan` again with `--titles`.

### links

Merges affiliate links into the plans. The file has `product_id,url` per line. An address is
accepted when it is https, on `s.click.aliexpress.com` (the host of the affiliate programme's link
tool; `LINK_HOST` in `deals/links.py`), without spaces, at most 300 characters. A product page
(`/item/<id>.html`) is refused on every host (`www`, `he`, `m`, ...), with or without a query: it
credits nobody, and posting it under the "affiliate link" line would make that line untrue. One
bad line refuses the whole file. A link of another kind that an older plan file holds is treated
as no link.

There are two ways to give a post its link:

1. The links file, made by the owner in the affiliate programme's own link tool. This is the
   default and needs no trust in any link format.
2. `DEALS_AE_TRACKING_ID` and `DEALS_AE_LINK_TEMPLATE` in the environment. The template is an
   address with the placeholders `{tracking_id}` and `{url}`, for example
   `https://<host>.aliexpress.com/<path>?<key>={tracking_id}&<target>={url}`, copied by the owner
   from what his affiliate dashboard documents. The tool ships no format of its own: none could be
   read on an official page, and a hand-built link that does not credit anyone would claim what it
   does not do. A template whose result is a product page is refused.

A post with neither is shown in previews with the line "no affiliate id yet" (in Hebrew) and is
never sent and never put on the real page.

### send

Sends the day's posts to the channel through the Bot API `sendMessage`: plain text, one message
at a time, `seconds_between_messages` apart (3), only the first of the day with a notification. On
a rate limit (HTTP 429) it waits once as asked, tries once more, then stops with exit 3. Each sent
post is added to `<out>/posted.jsonl`; a second run sends nothing twice.

Environment: `DEALS_TELEGRAM_BOT_TOKEN` (from BotFather) and `DEALS_TELEGRAM_CHAT` (the channel,
`@name`). The bot must be an admin of the channel with the right to post. **Without both, `send`
is refused (exit 2)**: a scheduled run that lost its environment fails loudly and does not report
success. `--dry-run` prints the posts, opens no connection and needs neither variable. In a dry
run a link built from the tracking id is printed with the id hidden.

Each amount in a post (`8.19$`, `₪27`) stands between two invisible direction marks (U+2066 and
U+2069), the plain-text twin of the page's `<bdi>`, so that a currency sign keeps its side of the
number inside a right-to-left line. Telegram itself was never called from here: before the first
real send, paste one post of a dry run into Telegram's own "Saved Messages" on a phone and read
the price, shipping and total lines there.

### page

Writes `<out>/site/index.html`: the posts sent in the last `page_days` days (14), newest first.
One file, right to left, inline CSS, the reader's own fonts, no request to anywhere; every link is
an affiliate link with `rel="sponsored noopener"`, and the first line of the page says so. Each
card shows the Hebrew name, the price, the shipping, the estimated total of the two in shekels,
the "sold" count and the rating. Upload the `site` folder to any static host (for example a direct
upload to Cloudflare Pages).

`--preview` writes `<out>/preview/index.html` instead: the planned posts, marked as a draft, for
review before anything is sent.

### overlap

Lists, in `<out>/overlap.json`, the products that were posted and that the shop bot's experiment
recorded afterwards, for the reader of the experiment's result. It prints the count only.

## Tests

```
cd income/deals && python3 -m unittest discover -s tests
```

The tests use a fake shop-bot folder in a temporary directory and a fake Bot API. They never touch
the network or the real shop bot.

## Licences

- Code: written here, under the repository's licence. Python standard library only (PSF licence).
- Fonts, images, icons, sounds: none shipped. The page uses the reader's system fonts.
- Product titles, prices, "sold" counts and ratings are facts the shop bot read on AliExpress
  search pages; they are shown with their source and week. No product image is stored or served.

## Known limits

- A search-page price can depend on a deal's terms; the post says the price is as shown and asks
  the reader to check it. The pool has no field that tells such a price apart; the price floor
  (`min_price_usd`, 3.00 dollars) only removes the most likely cases. Just above the floor the
  assumed shipping is larger than the price, so the estimated total is mostly our guess.
- Shipping is shown on few search cards. Where it was not shown, the post says so and gives the
  pool's assumed fee as a rough estimate; the estimated total is then built on that estimate.
  `prefer_shown_shipping` puts the few rows with shown shipping first; it cannot add more.
- `listing_banned_words` catches the words on the list, not every product the channel would not
  want; a new kind needs a new word. It also drops harmless rows that use a listed word ("salt
  shaker", "fake plant", "pill organizer"). The plan does not print what the list dropped.
- The Hebrew names are a person's reading of the listing title. The word list
  (`name_banned_words`) catches known claim words, not every claim; the post says the description
  follows the listing title and that the product was not tested.
- The week limit per query can leave a day with fewer posts than `posts_per_day`, or with none.
- If the affiliate programme's link tool gives links on a host other than `LINK_HOST`, `links`
  refuses them until that host is added in `deals/links.py`, with a test.
- If a run dies between Telegram's answer and the write to `posted.jsonl`, that one post is sent
  again on the next run.
