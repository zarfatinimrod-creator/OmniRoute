# Puzzle Shorts

Turns a small puzzle script (JSON) into a finished vertical video for YouTube Shorts, Instagram
Reels and TikTok: 1080x1920, 30 fps, 20-45 s, H.264 + AAC in MP4, with a spoken voice-over,
word-timed captions, a countdown before the reveal, an animated explanation and an end card.

Everything is made by code on this computer. No paid tool, no stock picture, no music track, no
online service at render time.

```
script (JSON) -> check the script -> prove the answer is the only one -> voice (Kokoro, local)
              -> timeline -> sound mix -> frames drawn in headless Chromium -> ffmpeg -> .mp4
```

## What you need

| Tool | Used for | Licence |
|------|----------|---------|
| Python 3.10+ | the pipeline | PSF |
| numpy | audio maths | BSD-3-Clause |
| kokoro-onnx + onnxruntime | runs the voice model | MIT |
| Kokoro-82M model files (`kokoro-v1.0.onnx`, `voices-v1.0.bin`) | the voice | Apache-2.0 |
| espeak-ng (loaded by kokoro-onnx through espeakng-loader) | text to phonemes | GPL-3.0, run as a tool, not shipped; the audio it helps make is not covered by the GPL |
| Node.js + Playwright + its Chromium | draws the frames | MIT / Apache-2.0 / BSD |
| ffmpeg, ffprobe | encoding and checks | LGPL/GPL build, run as a tool |
| Inter font (`Inter-Medium/Bold/ExtraBold/Black.otf`) | all text | SIL Open Font License 1.1 |
| faster-whisper (optional) | `tools/listen_check.py` only | MIT |

`pip install numpy kokoro-onnx` covers the Python side. Nothing here is copied into the
repository: the model files and the font are read from folders you pass on the command line.

**Voice model.** Download the two Kokoro files once from the kokoro-onnx releases page on GitHub
into any folder outside the repository, then pass that folder with `--model-dir` or set
`PUZZLE_SHORTS_MODEL_DIR`. The program never downloads anything by itself.

**Font.** Inter is read from `/usr/share/fonts/opentype/inter` or from `--font-dir`.

## Run it

```bash
cd income/puzzle-shorts

# 1. check every script and the batch rules (renders nothing)
python3 -m puzzle_shorts verify

# 2. render one video, or all of them (end card without books: the set that may be uploaded)
python3 -m puzzle_shorts render --script scripts/001-sequence.json --out <OUT> --model-dir <MODELS>
python3 -m puzzle_shorts render-all --out <OUT> --model-dir <MODELS> --jobs 3

# 3. the same videos with the books end card, kept apart until a book link exists
python3 -m puzzle_shorts render-all --out <OUT>/books --model-dir <MODELS> --end-card books

# 4. look at single frames before a long render
python3 -m puzzle_shorts frames --script scripts/004-logic.json --out <OUT>/frames --at 0,5,12,30 --model-dir <MODELS>

# 5. acceptance checks on the finished folder, and a machine "listen test"
python3 tools/check_output.py --out <OUT> --expect 6 --repo-hygiene
python3 tools/listen_check.py --out <OUT>

# tests (no network, no voice model; about a minute, most of it the browser tests, which are
# skipped without Node/Playwright)
python3 -m unittest discover -s tests
```

`<OUT>` must be a folder outside the repository. Other options: `--channel-name`, `--voice`,
`--speed`, `--work-dir` (voice cache and temporary files; default `<OUT>/.work`), `--config`.

For each script the output folder gets:

| File | What it is |
|------|------------|
| `<id>.mp4` | the video to upload |
| `<id>.txt` | title, description, hashtags, pinned comment, TikTok/Reels caption |
| `<id>.verify.json` | proof record: the answer, the number of solutions (always 1), timings, loudness |
| `<id>_sheet.png` | five frames side by side (0.5 s, question, countdown, reveal, end card) for a quick look |
| `README.txt` | one line that says whether the videos in this folder may be uploaded now |

## Configuration

`config.json`:

- `channel_name`: shown in the header and on the end card. Three original proposals, in order of
  preference: **Puzzle Ledger**, **Chalkline Riddles**, **Nine Second Mind**. A web search on
  2026-12-06 found no channel with any of the three names, but whether a handle is free can only
  be seen inside YouTube while signed in; if the first is taken, change this value and render
  again.
- `end_card`: `no-books` ("More puzzles on the channel"; the default, here and in the code) or
  `books` ("Puzzle books: link on our channel page"). Links in Shorts descriptions and
  comments cannot be clicked, so the books card points to the channel page, where links can be
  clicked. **Use `books` only once the channel page really has a book link**, and render that
  set into its own `books/` folder so it cannot be uploaded by mistake.
- No end card, description or spoken line promises an upload schedule ("every day",
  "tomorrow"): uploads are done by hand, and one missed day would make the promise false. The
  upload-text checker refuses such a line.
- `voice`, `speed`: one Kokoro voice for the whole channel (`af_heart`, slightly slowed).

## Formats

Each format has its own drawn scene and its own verifier (`puzzle_shorts/verify.py`). The build
stops if the stated answer is not the single solution.

| `format` | What is drawn | What the verifier proves |
|----------|---------------|--------------------------|
| `sequence` | number chips climbing like stairs; jumps drawn as arcs | the declared rule reproduces every shown term; no rival rule family (quadratic, `a*x+b` recurrence, sum of the last two) continues the shown terms differently; at least 5 terms |
| `matchstick` | a seven-segment equation made of matches; one match lifts and flies | brute force over every single-match move, including the looser digit shapes people accept and moves to or from the signs; exactly one true equation results |
| `odd_one_out` | five paper tiles | exactly one tile breaks the stated rule, it is not the smallest or largest, and no rule from a library of rivals (parity, primes, squares, cubes, palindromes, other multiples, digit sums, digit patterns, last digit) singles out a different tile |
| `logic` | characters with speech bubbles; stamps LIAR / HONEST | all honest/liar assignments are enumerated; exactly one is consistent |
| `grid` | 3x3 grid of line figures with four options | the rule holds in every complete row and column, row and column agree on the missing tile, no other rule (keep all, keep shared) gives a different tile, exactly one option fits |
| `balance` | three see-saw scales with shapes and weights | exhaustive search of whole weights 1-50 has one solution; every explanation state shown on a scale balances |

## Script reference

```json
{
  "id": "001-sequence",            "number": 1,
  "format": "sequence",            "difficulty": "easy",
  "headline": "WHAT COMES|*NEXT?*",
  "hook": "What number comes next?",
  "question_lines": [{"text": "3, 5, 9, 17, 33.", "cue": "terms"}, "Find the rule."],
  "puzzle": {"shown": [3, 5, 9, 17, 33], "rule": {"type": "affine", "mul": 2, "add": -1}},
  "countdown_s": 6,
  "answer": 65,                    "answer_display": "65",
  "answer_say": "The answer is 65.",
  "explanation_lines": [{"text": "Look at the jumps.", "step": 1}, "..."],
  "seed": 101,
  "title": "What comes after 3, 5, 9, 17, 33?",
  "teaser": "Five numbers, one rule: 3, 5, 9, 17, 33. What comes next?"
}
```

- `headline`: the big on-screen question; `|` breaks the line, `*...*` marks accented words.
- A spoken line is a string or `{"text", "say", "cue", "step"}`. Each line is voiced on its own,
  so its start and end are exact; inside a line each word gets time in proportion to the letters
  of its spoken form ("17" counts as "seventeen"), never under 0.12 s. Digits and the signs
  `+ - = ×` are read out automatically; `say` overrides the spoken text.
- A line must fit one caption: at most 8 words and two lines of 20 characters.
- `step` (1 to 4) starts the next animated explanation step when that line begins. `cue` ties a
  line to a scene action (`terms` and `jumps` in `sequence`, `rows` in `grid`, `say:<n>` and
  `if:<n>` in `logic`).
- `countdown_s`: 5-10. `seed`: fixes every random choice of the drawing.
- The checker refuses percentages, intelligence claims and claims about other viewers ("only 1%
  can solve this") and any URL.
- Batch rules (`verify` and `render-all`): no puzzle twice, never the same format twice in a row.

## How the look is kept consistent

One visual identity, in `puzzle_shorts/web/engine.js`: a dark background with a ledger margin
line, cream "cut paper" cards with hard shadows, Inter Black headlines, mint for answers, coral
for wrong, an amber countdown ring, the same end card.

What changes with the format, so that two videos side by side in a feed do not look like one
template (the `LOOK` table in `engine.js`): the scene itself, the accent colour, the background
colour and its texture (ledger rules, planks, dots, bricks, squared paper, hatching), the colour
of the cards, and where the headline sits (above the stage and left-aligned, or below the stage
and centred). A new format needs a row in `LOOK`; keep neighbours in the upload order different.

Frame 0 is what a feed shows before playback and what can become the thumbnail, so it is a
complete picture: the whole headline, the whole scene and the first caption are drawn at t = 0,
all at full opacity (the first caption's words are not dimmed before they are spoken), and
only small motion follows. The end card names the video's format on its own ("NUMBER
SEQUENCE"). Under the safe area there is a footer band (no text) whose top edge is a progress
rail with a notch where the answer comes.

The page exposes `renderFrame(ms)`, a pure function of time: no clock, no animation callbacks, a
seeded random generator. Rendering a script twice gives identical frames, and because the video
encoder runs on one thread and the voice model is repeatable, an identical file.

Layout rule: all text stays inside a safe area (90 px left and right, 220 px top, 380 px bottom)
so the apps' own buttons never cover it. This is checked, not hoped for: before encoding, the page
is asked for the box of every piece of text on every 15th frame, and the render stops if one
leaves the safe area (4 px slack for the overhang of heavy capitals; the end card is exempt for
the 0.6 s in which it slides in).

## Sound

Voice plus effects synthesized in `puzzle_shorts/sfx.py` (tick, whoosh, chime, pop, low hit).
No music. The mix is brought to about -14 LUFS with a look-ahead limiter, encoded to AAC, measured
again, and corrected if the encoded audio is off target or its true peak is above -1 dBTP.

## Before publishing (owner)

1. Watch each video once on a phone. The code checks the puzzle; a person checks the feel.
2. Upload at most one a day. Paste title and description from `<id>.txt`; post the pinned
   comment after publishing.
3. YouTube "altered or synthetic content": No (drawn pictures, no real person). TikTok: turn the
   AI-generated label on. Instagram: turn the "AI info" label on. Every description already says
   the narration is a synthetic voice.
4. Never publish the `books` end card while the channel page has no book link.

## Honest limits

- Captions are timed by phrase and by letter count, not by listening to the audio. Inside a
  phrase a highlighted word can be up to about 0.2 s early or late.
- The verifiers prove uniqueness against the rule families and readings listed above, not
  against every idea a viewer may have (for example turning `=` into `≠` with a match).
- These videos are a free way to send viewers to the puzzle books. Ad income from Shorts is not
  a realistic goal for a new channel; nothing here promises views or money.
