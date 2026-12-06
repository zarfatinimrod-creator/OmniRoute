# Apify Actors for KDP publishers

Two pay-per-event Actors for the Apify Store, written in Python on the official Apify SDK. Both reuse
the KDP and puzzle code of `income/puzzle-books`; nothing is copied by hand.

| Folder | Apify name | What it does |
|---|---|---|
| `kdp-cover-template/` | `kdp-cover-template-spine-calculator` | Exact KDP cover size, spine width, print cost and royalty per book, with a PDF and PNG template of guides. |
| `puzzle-book-interior/` | `puzzle-book-interior-generator` | A whole print-ready puzzle book interior (sudoku, word search, nonograms, answer key) as one PDF, plus its cover template. |

Each Actor's own `README.md` is its Store page.

## Layout

```
common/            code both Actors share: cover template drawing (cover.py), KDP trim table
                   (kdp_rules.py), and a fake Actor for the tests (fake_actor.py)
tools/vendor.py    copies what an Actor needs into its src/ before a build (see below)
tools/make_samples.py   runs both Actors on sample inputs into a folder outside the repository
tools/make_logo.py      draws the two 512 x 512 Store logos in code
tools/bench_sudoku.py   measures sudoku generation per level (sets the attempt limits)
tools/sample_data.py    the sample word lists and nonogram pictures, written here
<actor>/.actor/    actor.json, input_schema.json, dataset_schema.json, output_schema.json
<actor>/src/       __main__.py, main.py (thin SDK wrapper), core.py (no SDK, no network)
tests/             unittest only
```

`core.py` never imports `apify` or a network library. `main.py` receives an Actor-like object
(`get_input`, `push_data`, `set_value`, `charge`, `set_status_message`, `log`), so the tests drive it
with `common/fake_actor.py`.

## Test

```
cd income/apify-actors
python3 -m unittest discover -s tests
```

The tests need no Apify account, no `apify` package and no network: every test runs with internet
sockets blocked. They need `reportlab` and `pillow` (the versions in `requirements.txt`).

## Run one Actor locally without the SDK

```
cd income/apify-actors/kdp-cover-template      # or puzzle-book-interior
python3 -m src --input input.json --out OUTDIR
```

`OUTDIR` gets the files, the dataset rows and `OUTPUT`, as the Actor would store them. Use a folder
outside the repository.

## Samples and logos

```
python3 tools/make_samples.py --out OUTDIR      # or set APIFY_SAMPLES_OUT
python3 tools/make_logo.py --out OUTDIR
```

Both refuse a folder inside the repository. Page previews need `pdftoppm` (poppler-utils); it is used
by `make_samples.py` only and never shipped.

## Build and deploy

The Actors import `puzzlebooks` and `common`, and need the fonts. Before every build, copy them into
each Actor's `src/`:

```
python3 tools/vendor.py                      # into both Actors here (ignored by git)
python3 tools/vendor.py --dest-root DIR      # or a complete deployable copy in DIR
```

`vendor.py` follows the imports, copies only the modules each Actor uses, the word-search blocklist,
`common/`, and the Liberation fonts with their OFL licence text, and writes `src/VENDORED.json` with
the sha256 of every file. `tests/test_vendor.py` fails if a vendored copy no longer matches its
source. It also lists, in `VENDORED.json` (`uncommittedSources`) and as a warning, every source that
git does not hold as committed.

The one way to put an Actor on Apify: `apify push` from a vendored copy (`vendor.py --dest-root
DIR`, then `cd DIR/<actor>`); keep that copy's `VENDORED.json` as the record of what was deployed.
Do not point the Console's "Git repository" source at this folder: `.gitignore` keeps the vendored
files out of git, so such a build succeeds and every run then fails with `ModuleNotFoundError`.
Deploy only when `vendor.py` prints no warning (every imported source is committed). The Apify CLI
needs a token. The owner saves it himself through the secure credential form for host
`api.apify.com`; it is never typed in a chat or written in a file.

To try the charging with the real SDK before a deploy, install `requirements.txt` into a throwaway
virtual environment, put the input at `STORAGE/key_value_stores/default/INPUT.json`, and run
`python3 -m src` inside the vendored copy with these variables:

```
ACTOR_TEST_PAY_PER_EVENT=true
CRAWLEE_STORAGE_DIR=STORAGE
ACTOR_MAX_TOTAL_CHARGE_USD=0.10
APIFY_ACTOR_PRICING_INFO='{"pricingModel": "PAY_PER_EVENT", "apifyMarginPercentage": 0.2,
  "createdAt": "2026-12-06T00:00:00Z", "startedAt": "2026-12-06T00:00:00Z",
  "pricingPerEvent": {"actorChargeEvents": {
    "puzzle": {"eventTitle": "Puzzle", "eventDescription": "", "eventPriceUsd": 0.01},
    "expert-sudoku": {"eventTitle": "Expert sudoku", "eventDescription": "", "eventPriceUsd": 0.06},
    "apify-default-dataset-item": {"eventTitle": "deleted", "eventDescription": "", "eventPriceUsd": 0}}}}'
APIFY_CHARGED_ACTOR_EVENT_COUNTS='{"puzzle": 0, "expert-sudoku": 0}'
```

The charges land in `STORAGE/datasets/charging-log/`. Keep `apify-default-dataset-item` at price 0
in this local test: SDK 4.3.0 records that synthetic event on every write to the default dataset and,
when it runs locally, prices an event it does not know at $1, which would use up the maximum charge at
once. On Apify a deleted event costs nothing. `APIFY_CHARGED_ACTOR_EVENT_COUNTS` must not be `{}`, or
the SDK ignores the pricing.

Store pricing (pay per event, platform usage not passed on), as in each Actor's README:

| Actor | Event | FREE / BRONZE / SILVER / GOLD |
|---|---|---|
| cover template | `cover-template` (primary) | 0.02 / 0.02 / 0.018 / 0.016 |
| cover template | `print-quote` | 0.002 on every plan |
| puzzle interior | `puzzle` (primary) | 0.01 / 0.01 / 0.009 / 0.008 |
| puzzle interior | `expert-sudoku` | 0.06 / 0.06 / 0.054 / 0.048 |
| both | `apify-actor-start` | 0.00005 (Apify's default) |
| both | `apify-default-dataset-item` | delete this event, or every row is charged twice |

Minimal max cost per run: $0.03 for the cover template, $0.10 for the puzzle interior. For the
puzzle interior also set Settings > default run timeout to 7,200 s: a book of many level 4, 7 or 9
sudoku can run for 30 minutes or more, and a run that times out saves nothing. Its memory is at least
4,096 MB (`actor.json`), so every run has one full core.

## Packages and licences

| Item | Version | Licence | Used for |
|---|---|---|---|
| apify (Python SDK) | 4.3.0 | Apache-2.0 | Actor runtime (input, storage, charging) |
| reportlab | 5.0.1 | BSD | PDF files |
| Pillow | 12.3.0 | MIT-CMU | PNG templates, logos, sample previews |
| Liberation Serif, Sans and Mono fonts (Debian fonts-liberation2) | 2.1 | SIL OFL 1.1 | vendored into `src/fonts/` with `OFL.txt` |
| apify/actor-python:3.13 | base image | Apify's public image | Docker base |
| poppler-utils (`pdftoppm`) | system | GPL | local previews only, not shipped |

The puzzle code, the sample word lists and pictures, and the logos are made in this repository. No
stock images, scraped images or text from other sellers.
