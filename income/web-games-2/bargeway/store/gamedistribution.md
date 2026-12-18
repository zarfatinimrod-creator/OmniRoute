# GameDistribution submission: Bargeway

Values for the GameDistribution developer dashboard. Build the zip with the Game ID first, with the same
brand, version and first daily day as the other zips (this build's values are filled in):
python3 tools/build.py --game bargeway --out OUT --brand "{{BRAND}}" --version {{VERSION}} --daily-start {{DAILY_START}} --gd-game-id <ID from the dashboard>

## Settings

- File: bargeway-gamedistribution.zip
- Title: Bargeway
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

logic, puzzle, sliding, block, boat

## Description

Bargeway is a sliding-block puzzle set in a busy canal basin. Slide the barges along their length to clear a path, then sail the gold barge out through the lock gate. Small ferries move in any direction, and in later basins a barred gate opens only while a boat stands on the winch. {{LEVELS}} levels in {{CHAPTER_WORD}} chapters and a new daily puzzle. Each level shows the fewest moves it can be solved in.

## Instructions

Drag a barge along its length to slide it; it stops at the first thing in its way. Ferries slide up, down, left or right. Clear a path and slide the gold barge out through the open gate. A barred gate opens only while a boat stands on the winch square. Hint makes the next move of a shortest solution, Undo steps back. Keyboard: arrow keys move the cursor, Space picks up or puts down a boat, arrow keys slide it, Z undoes, H gives a hint, R restarts.

## Version

{{VERSION}}
