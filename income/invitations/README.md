# Hebrew digital invitations

This tool renders made-to-order Hebrew (RTL) invitations. One command turns an order JSON into five outputs:

| Output | File | Spec |
| --- | --- | --- |
| WhatsApp Status image | `<prefix>_status_1080x1920.png` | 1080x1920 |
| Chat image | `<prefix>_chat_1080x1350.png` | 1080x1350 |
| Print file | `<prefix>_print_5x7in_bleed3mm.pdf` | 5x7 in trim plus 3 mm bleed (133 x 183.8 mm), TrimBox/BleedBox set, fonts embedded |
| Animated Status video | `<prefix>_video_1080x1920.mp4` | 18 s, H.264, yuv420p, 30 fps, no music unless `--music`. The names show from the first frame |
| Client text | `<prefix>_confirm.txt` | Hebrew. On a proof: spells the names back letter by letter and gives the Gregorian date, the Hebrew date, the times and the place, for approval. On a final: a short note that goes with the files |

The tool has 17 designs covering 11 event types, with at least two designs per event:

- wedding
- engagement
- henna
- bar mitzvah
- bat mitzvah
- brit
- kids birthday
- adult birthday
- sheva brachot
- housewarming
- graduation party

All ornaments are drawn in code (SVG/CSS) and every font is vendored, so rendering needs no network and uses no images or stock assets.

## Requirements

- Python 3.10 or later.
  - Needed: `fontTools` (MIT) and `pypdf` (BSD-3-Clause). Install with `pip install fonttools pypdf`.
  - Needed by `check_templates.py` and `make_kit.py` only: `Pillow` (MIT-CMU), for contact sheets and the catalog.
  - Optional: `pyluach` (MIT). A copy of pyluach 2.3.0 is vendored in `vendor/pyluach/` and is used when the package is not installed.
- Node.js 18 or later with Playwright (Apache-2.0) importable as `require('playwright')`, and its Chromium browser already on the machine. The tool never runs a browser download.
- `ffmpeg` and `ffprobe` (H.264 through libx264), plus `pdftoppm` and `pdffonts` (poppler-utils) for PDF previews and the font report.

## Run

```bash
# one order -> the outputs its package pays for; --proof puts the diagonal "טיוטה לאישור" watermark on every output
#   still -> Status PNG, chat PNG, confirm text;  video -> MP4, confirm text;  both -> all five (adds the print PDF)
python3 render.py --order examples/wedding-long-niqqud.json --out OUT_DIR --proof
python3 render.py --order examples/wedding-long-niqqud.json --out OUT_DIR          # finals, no watermark

# options
#   --template ID        try another design
#   --music FILE         add music the client may use (fades in and out, cut to the video length)
#   --only status,chat   render exactly these outputs, whatever the package
python3 render.py --order order.json --out OUT_DIR --template noir-gold --only status,chat

# filled-in WhatsApp form text -> order.json (prints every guess it made, and anything missing)
python3 intake.py --text form.txt --out order.json
python3 intake.py --form                      # the blank form to send a client

# every design x Status/chat/print through the fit check, with contact sheets
python3 check_templates.py --out CHECK_DIR --sheet

# sales kit: price sheet, form, replies, policy, samples labelled "דוגמה", sample reel, catalog,
# and the owner's guide OUT_DIR/runbook-he.md
python3 make_kit.py --out OUT_DIR

# tests (no network; the five render tests are skipped if node + Playwright or ffmpeg are missing)
python3 -m unittest discover -s tests
```

`render.py` exit codes:

- `0`: every check passed.
- `1`: a check failed. Files are still written, and `report.json` says which check failed.
- `2`: the order is bad or a tool is missing.

Expect one to two minutes per order on a 4-core machine, more when the machine is busy. Almost all of that time is the video, which is made frame by frame (see "How it works").

## Order JSON

```json
{
  "event": "wedding",
  "template": "classic-gold",
  "package": "both",
  "rush": false,
  "names": ["אֲבִיגַיִל־שׁוֹשַׁנָּה", "יְהוֹנָתָן־אַבְרָהָם"],
  "date": "2027-03-16",
  "schedule": [{"time": "19:00", "label": "קבלת פנים"}, {"time": "20:15", "label": "חופה וקידושין"}],
  "venue": "גני הדוגמה",
  "address": "רחוב הדוגמה 1, ראשון לציון",
  "hosts": ["הורי הכלה: ...", "הורי החתן: ..."],
  "client": {"name": "..."}
}
```

**Required fields:**

- `event`: one of `invite/events.py: EVENTS`.
- `date`: in `YYYY-MM-DD` form.
- `venue` or `address`.
- `names`: required except for `brit`, `housewarming` and `graduation`, which use the title as the hero line.

**Optional fields:**

- `gender` (`m`/`f`) and `age`.
- `name_joiner`: `"&"` (the default, shown as two lines) or `"ו"` (one line).
- The wording fields `bsd`, `opening`, `invite`, `title`, `subtitle`, `date_intro`, `closing` and `note`.
- `hebrew_date_style`: `"day"` (the default) or `"evening"`. Evening gives "אור ליום רביעי, ח׳ באדר ב׳ ...", for events after sunset.
- `weekday` and `hebrew_date`, to override the computed values. A Saturday event reads "מוצאי שבת" only when it starts after Shabbat ends (sunset in central Israel + 40 minutes, with Israeli summer time).
- `package` (`still` 59, `video` 99, `both` 119), `rush` (+20) and `client.name`.

A missing optional key gets the event's natural Israeli wording (`invite/events.py`). An explicit `""` hides that line.

Text clean-up:

- ASCII `"` and `'` after Hebrew letters become ״ and ׳.
- Niqqud is kept.
- If a design font cannot draw a mark, that role falls back to Frank Ruhl Libre, then to Noto Serif Hebrew.

## How it works

- **`invite/order.py`** validates the order and builds the view: defaults, dates, the Hebrew date (pyluach) and the price.
- **`invite/hebdate.py`** also checks the date against the Jewish calendar and returns warnings (they print as `warning:` in `render.py` and as `check:` in `intake.py`). It warns when the event:
  - is on Shabbat or Yom Tov before it ends, or on Yom Kippur or Tisha B'Av;
  - starts in the last 3 hours before sunset on the day before Shabbat, Yom Tov or Tisha B'Av;
  - is on a minor fast day before the fast ends;
  - is on Yom HaShoah or Yom HaZikaron before nightfall, or starts in the last 3 hours before sunset on the eve. pyluach does not know these days, so `hebdate.py` holds the rules: Yom HaShoah is 27 Nisan (26 on a Friday, 28 on a Sunday); Independence Day is 5 Iyar (Thursday 4 Iyar on a Friday, Thursday 3 Iyar on Shabbat, Tuesday 6 Iyar on a Monday), and Yom HaZikaron is the day before it. The code comment says which rules were read on a Knesset page and which are unverified;
  - is a wedding, henna or engagement party in the Omer (except Lag BaOmer) or in the Three Weeks, or a wedding on Chol HaMoed.

  Sunset comes from the NOAA solar equations for Tel Aviv with Israeli summer time. Shabbat end is sunset + 40 minutes and candle lighting sunset - 20 minutes. These times are approximate and customs differ, so each warning is a check for a person, not a refusal.
- **`invite/page.py`** writes one self-contained HTML page per format:
  - inline CSS from `css/base.css` plus `css/<design>.css`;
  - ornaments from `invite/ornaments.py`;
  - `@font-face` rules pointing at static instances of the vendored fonts. Static instances are cut with fontTools and cached in `~/.cache/invitation-fonts`, or in `INV_FONT_CACHE` if that is set. Variable fonts would otherwise end up as Type 3 in the PDF.
- **`js/driver.cjs`** (Playwright) loads each page, injects `js/fit.js`, writes the PNG, PDF and MP4, and reports back. Video frames are made by pausing every CSS animation and stepping it to an exact time, then piping JPEG frames into ffmpeg (libx264, crf 18).
- **The video timeline** (`css/base.css`): the names are on screen from the first frame, because WhatsApp builds a video's preview from its start. The other lines rise in over the first 7 s. From 4 s ambient loops run: the names breathe slightly, stars twinkle, balloons sway, confetti drifts, mandalas turn and the gold shine repeats. The last 2 s hold. `invite/media.py: capture_times` captures the first 8 s at 30 fps, 8-16 s at 15 fps (each capture written twice) and one frame for the hold: 361 screenshots instead of 540.
- **`js/fit.js`** is the fit check, and it fails the render on any problem. It runs these steps:
  1. Wait for every font, and fail if one does not load.
  2. Shrink long names and titles within their line budget.
  3. Scale the type down until the column fits the safe area, or up while there is spare room.
  4. Check every text box for:
     - overflow;
     - clipping;
     - ink outside the design's safe box or the format's hard safe area (the Status UI bands top and bottom, the print trim plus 6 mm);
     - overlapping boxes;
     - colliding lines;
     - text over a keep-out ornament;
     - text under the minimum size (24 px Status, 22 px chat, 6 pt print).

  It also reports whether the watermark is present, and `render.py` fails a proof without one, or a final with one. That rule covers the PDF text layer too.
- **`invite/media.py`** sets the PDF TrimBox and BleedBox with pypdf, checks the page size and that every font is embedded (no Type 3), and checks the video with ffprobe.

## For a Claude session: turning a forwarded order into finals

The owner forwards the client's filled-in form text from his phone. Follow these steps:

1. **Save and parse.** Save the text to a file in a scratch folder outside this repository and run `python3 intake.py --text FILE --out ORDER.json`.
   - Read every `check:` line. Lines about a name split, an inferred year, a defaulted package, a design not suited to the event, or a date that clashes with Shabbat, a holiday, a fast, a memorial day, the Omer or the Three Weeks need the client's answer, or a clear default.
   - On `missing:`, stop. Draft a short Hebrew question for the owner to send, listing only what is missing.
2. **Fix by hand.** Correct ORDER.json where the parser guessed wrong. Keep the client's spelling and niqqud exactly. Never "correct" a name.
3. **Render the proof.** Run `python3 render.py --order ORDER.json --out ORDER_DIR --proof`. It must end with `ALL CHECKS PASSED`.
   - If the fit check fails, shorten the wording (never the names), choose a different design with `--template`, or set `name_joiner` to `"ו"`. Then render again.
4. **Look at it.** Open the files the package made: `proof_status_1080x1920.png` and `proof_chat_1080x1350.png`, and `_check/proof_print_preview.png` for `both`.
   - Check that names are spelled exactly as in the form, the niqqud is correct, and the text reads right to left. Check the weekday, the Gregorian date and the Hebrew date (compare with `report.json`), the times and the place.
   - For a video (packages `video` and `both`), extract two or three frames (for example `ffmpeg -ss 10 -i proof_video_1080x1920.mp4 -frames:v 1 f.png`) and check them the same way.
5. **Send back to the owner:**
   - the proof files `render.py` wrote (the package decides which: see the table in step 7), plus the PDF preview PNG when the package is `both`;
   - the text of `proof_confirm.txt`, which he forwards to the client with the images.

   The client must answer with a written "מאושר".
6. **Revise if asked.** On a revision request, edit ORDER.json and render the proof again. One round is included. A mistake of ours is always fixed free.
7. **Finals.** After "מאושר" and payment, render without `--proof` and check again that `ALL CHECKS PASSED` appears and that the watermark is gone. Send the owner the text of `final_confirm.txt` (a short note for the client) and the files. `render.py` makes only the files the package covers:

   | Package | Files to send |
   | --- | --- |
   | `still` | Status PNG and chat PNG |
   | `video` | MP4 |
   | `both` | Both PNGs, the MP4 and the PDF |

8. **Keep it private.** Order files hold clients' names and dates. Keep them out of this repository.

## Licences

| Item | Licence | Where |
| --- | --- | --- |
| Assistant, Bellefair, David Libre, Frank Ruhl Libre, Fredoka, Heebo, Noto Serif Hebrew, Rubik, Secular One, Suez One, Varela Round | SIL Open Font License 1.1 (each folder has its `OFL.txt`) | `fonts/<family>/`, taken from the google/fonts repository (`ofl/<family>`) |
| pyluach 2.3.0 (Hebrew calendar) | MIT, (c) 2014 Meir S. List | `vendor/pyluach/` (`license.txt`); installed copy preferred |
| Playwright (browser automation, Node) | Apache-2.0 | not vendored |
| fontTools | MIT | not vendored |
| pypdf | BSD-3-Clause | not vendored |
| Pillow | MIT-CMU (HPND) | not vendored |
| ffmpeg with libx264 | GPL (libx264), LGPL/GPL (ffmpeg) | system tool, only run, not distributed |

The OFL allows commercial use. Fonts may be bundled and embedded in output files, but may not be sold on their own.

Everything else in this folder was written for this project: code, CSS, SVG ornaments and the grain texture generated in code. The tool uses no stock images, scraped images, or sounds. Music is only added when the operator passes a file the client may use.
