# hebrew-services

A small toolbelt for three kinds of Hebrew work, plus the scripts that build a portfolio and
two Fiverr gig pages from it:

- **Subtitles (SRT):** parse, validate, renumber, shift, cut, regroup caption fragments into
  readable cues, export a two-column translation sheet, merge the translation back with every
  timecode kept, wrap to at most 42 characters and 2 lines, flag fast reading speed (17 chars/s),
  and add RLM marks so Hebrew punctuation stays at the end of the line.
- **Word and PowerPoint right-to-left repair:** paragraph direction, alignment (including
  alignment inherited from styles, layouts and masters), run direction, complex-script bold,
  italic and size, Hebrew language tags, table column order, section direction. Text is never
  changed; every repair returns a report and checks the text before and after.
- **App strings:** JSON (i18next / ARB style), Android `strings.xml` (strings, plurals, arrays)
  and iOS `.strings` (UTF-8 or UTF-16): extract to a sheet, re-insert, and compare placeholders
  (`{name}`, `{{count}}`, `%s`, `%1$d`, `%@`, `${x}`, ICU heads, HTML tags, `\n`) between source
  and translation.
- **Optional transcription:** Hebrew speech to SRT with faster-whisper and the
  `ivrit-ai/whisper-large-v3-turbo-ct2` model on CPU (the model is downloaded by
  faster-whisper on first use).

There is no machine translator here. A person writes or checks every target line.

## Requirements

- Python 3.10+ with `python-docx`, `python-pptx`, `lxml` and `Pillow`
  (`pip install python-docx python-pptx lxml Pillow`).
- Optional: `faster-whisper` and `numpy` for transcription.
- For the build scripts only: FFmpeg (with libass), LibreOffice (`soffice`) and `pdftoppm`
  (poppler-utils) on PATH, and Node.js with the `playwright` package and a Chromium build it
  can launch.
- Fonts for the build scripts: a folder with `Heebo-400.ttf`, `Heebo-500.ttf`, `Heebo-700.ttf`
  and `Heebo-800.ttf` (Google Fonts, SIL Open Font License 1.1).

## Tests

```
cd income/hebrew-services && python3 -m unittest discover -s tests
```

The tests need no network. The transcription test uses a fake model and a tone made with FFmpeg;
the gallery-video test encodes a 4-second slideshow with FFmpeg and checks it is H.264 High,
yuv420p and free of edge bars (both are skipped when FFmpeg is missing).

## Command line

```
python3 -m hebsvc srt check FILE.srt                      # exit 1 on errors
python3 -m hebsvc srt sheet FILE.srt SHEET.csv             # English cues to a sheet
python3 -m hebsvc srt merge FILE.srt SHEET.csv OUT.srt     # timecodes kept, wrapped, RLM added
python3 -m hebsvc srt regroup | renumber | rtl-fix | shift | cut ...
python3 -m hebsvc office fix IN.docx OUT.docx --report REPORT.json
python3 -m hebsvc strings extract en.json SHEET.csv
python3 -m hebsvc strings check SHEET.csv
python3 -m hebsvc strings insert en.json SHEET.csv he.json  # refuses on placeholder problems
python3 -m hebsvc transcribe AUDIO_OR_VIDEO OUT.srt
```

Run any command with `-h` for its options.

## Build the portfolio and the gig pages

Output folders always come from the command line and must be outside this repository.

```
python3 build/make_portfolio.py --out OUT --work WORK --fonts FONTS
python3 build/make_gigs.py      --out OUT --work WORK --fonts FONTS
```

- `make_portfolio.py` writes `OUT/portfolio/`: an English to Hebrew SRT for an excerpt of a
  NASA video (downloaded once into WORK) with burned-in preview frames, the fictional
  "Little Habits" app strings before and after with a placeholder report, and a broken-RTL
  `.docx` and `.pptx` made in code, repaired, with LibreOffice before/after renders.
- `make_gigs.py` checks both gig texts in `samples/gigs/` against Fiverr's published limits
  (`hebsvc/fiverr.py`: among them a title of at most 50 characters so the card shows all of it,
  and extras with a name of at most 35 characters and a description), renders 3 gallery images per gig at exactly 1280x769 with headless
  Chromium, fails on clipped text or more than 10 visible words, strips PNG metadata, and
  makes a silent 25-second gallery video per gig (H.264 High, yuv420p, AAC 128 kbps, constant
  30 fps, fast start, 16:9 with no bars: the stills are cropped, not padded).

## Licences

- This code: written for this project.
- python-docx: MIT. python-pptx: MIT. lxml: BSD-3-Clause. Pillow: MIT-CMU (HPND).
- faster-whisper: MIT. CTranslate2: MIT. The `ivrit-ai/whisper-large-v3-turbo-ct2` model:
  Apache-2.0 (per its model card).
- Playwright: Apache-2.0. Chromium: BSD-3-Clause and others.
- FFmpeg (LGPL/GPL), LibreOffice (MPL-2.0) and poppler (GPL) are used as separate programs,
  not linked or shipped.
- Heebo and Frank Ruhl Libre fonts: SIL Open Font License 1.1 (not stored here; the build copies
  the licence texts into its output).
- The NASA video and English captions used by `make_portfolio.py`: works of the US government,
  "generally not subject to copyright in the United States" (NASA media guidelines); NASA
  logos are excluded from that and no NASA endorsement is implied. They are downloaded at build
  time, not stored here, and used only for a work sample, not for gig images or ads.
- `samples/artemis1_he.csv` (the Hebrew translation) and `samples/little-habits/` (a fictional
  app): written for this project.
- Drawings in the gig images: made in code (HTML, CSS and SVG).
