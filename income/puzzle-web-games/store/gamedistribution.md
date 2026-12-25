# GameDistribution submission: Margin Line

Values for the GameDistribution developer dashboard. Build the zip with the Game ID first, with the same
brand and first daily day as the itch and CrazyGames zips (this build's values are filled in):
python3 tools/build.py --out OUT --brand "{{BRAND}}" --daily-start {{DAILY_START}} --gd-game-id <ID from the dashboard>

## Settings

- File: margin-line-gd.zip
- Title: Margin Line
- Genres: Puzzle (and Casual if offered)
- Language: English
- Rewarded ads: tick the rewarded-ads flag (the game offers an optional ad for a hint)
- Thumbnails: media/gamedistribution/thumb-512x512.png, thumb-512x384.png, thumb-200x120.png

## Tags

logic, numbers, brain, puzzle, minimalist

## Description

Margin Line is a calm pencil-and-paper logic puzzle. Draw one line between the two doors in the frame. The numbers in the margins say how many squares of each row and column the line passes through. A dot means the line turns in that square; a ring means it goes straight through. {{LEVELS}} levels in {{CHAPTER_WORD}} chapters, from {{MIN_SIZE}}x{{MIN_SIZE}} to {{MAX_SIZE}}x{{MAX_SIZE}}, and a new daily puzzle. Every puzzle has exactly one solution.

## Instructions

Drag from square to square to draw the line; drag over a piece again to erase it. Tap a square to mark it empty. Connect the two doors with one line that never visits a square twice, and match every margin number. Hint fixes one piece: it removes a wrong piece or draws a correct one. Undo steps back, Restart clears the board. Keyboard: arrow keys move, Space draws, X marks empty, Z undoes, H gives a hint.

## Version

{{VERSION}}
