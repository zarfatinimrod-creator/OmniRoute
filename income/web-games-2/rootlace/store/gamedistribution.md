# GameDistribution submission: Rootlace

Values for the GameDistribution developer dashboard. Build the zip with the Game ID first, with the same
brand, version and first daily day as the other zips (this build's values are filled in):
python3 tools/build.py --game rootlace --out OUT --brand "{{BRAND}}" --version {{VERSION}} --daily-start {{DAILY_START}} --gd-game-id <ID from the dashboard>

## Settings

- File: rootlace-gamedistribution.zip
- Title: Rootlace
- Register as a private person; create the game; the Game ID is not a secret
- Genres: Puzzle (and Casual if offered)
- Age group: all ages
- Language: English
- Rewarded ads: tick the rewarded-ads flag (the game offers an optional ad for a hint)
- Thumbnails: media/gamedistribution/thumb-512x512.png, thumb-512x384.png, thumb-200x120.png
- After upload: watch one full preroll in the preview, then Request Activation
- Upload GamePix first or on the same day (GameDistribution passes games on to other sites)
- Payment settings: PayPal (50 EUR threshold) or bank transfer (100 EUR)

## Tags

logic, puzzle, rotate, connect, relaxing

## Description

Rootlace is a calm garden logic puzzle. Every square of soil holds a piece of root. Tap a square to turn it, and join every bud to the seed so the garden becomes one root system, with no loose ends and no loops. Later gardens have two seeds, gold and violet, whose roots must never meet, plus stone bridges and pebbles. {{LEVELS}} levels in {{CHAPTER_WORD}} chapters and a new daily puzzle. Every puzzle has exactly one solution.

## Instructions

Tap or click a square to turn its root clockwise; right-click turns it back. Long-press, or press P, to pin a square you are sure of. Join every bud to the seed of its colour, leave no root ending in open soil or at the edge, and make no loops. Hint turns one square into place, Undo steps back, Restart resets. Keyboard: arrow keys move, Space turns, Shift+Space turns back, P pins, Z undoes, H gives a hint.

## Version

{{VERSION}}
