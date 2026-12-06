# Provenance of the stroke data

## Letters (`strokes.json`)

The centre lines of the 27 Hebrew letters were drawn on a blank 1000-unit grid from written
construction rules, without opening any font file; the per-letter log is below. No outline
point, skeleton, advance width, kerning value or table of any other font is used. Advance
widths come from the stroke bounding boxes plus fixed side bearings.

How it was done (2026-12-06):

- The rules and every coordinate are code: `tracingfont/construct.py`. Each letter is a few
  straight segments and circular or elliptic arcs, with numbers chosen on the grid (letter
  top 545, lamed mast 710, descenders -160, round corners of radius 90 or 150). The log
  table below is generated from the notes in that file, so the two cannot drift apart
  (`python3 -m tracingfont.construct --write`; a test checks they match).
- Legibility was checked only on renders of these strokes themselves (line previews, then
  the dotted fonts built from them).
- Not opened during the authoring: any `.ttf`, `.otf` or `.woff` file; any render of an OFL
  Hebrew font; the stroke table of the sister workbook project in this repository; the
  workbook builder's scratch scripts, their outputs and images; the workbook PDFs and pages
  that show letters.
- Disclosure: the author was not a fresh session. Before drawing, it had read the spec and
  the first build report for this font, which describe the old workbook strokes in words
  (stroke order per letter) and quote three of their polylines and one corner point, to
  show where they came from. The stroke order in words is kept here as the default teaching
  rule (it is a convention, not font data). No quoted coordinate was used: the letters here
  sit on a different grid layout (for example, final mem is the box x 40..420, y 0..545 with
  sharp corners; shin has three upright prongs on a round base).
- The old table stays where it is, for the workbook only. It is not used by this font.

<!-- construct.py log: begin -->

| Letter | Name | Strokes | Construction |
|---|---|---|---|
| א | alef | 3 | Diagonal from the top left (40,545) to the bottom right (400,0). Upper right arm from (400,545) straight to the diagonal at 40% of its length; lower left leg from the diagonal at 55% straight to (40,0). Arm and leg are parallel. |
| ב | bet | 3 | Box 40..380 wide with square corners; the base runs on past the right side to x=460 (the heel that tells bet from kaf). |
| ג | gimel | 2 | Head (100,545)->(190,545), stem down to (190,0); the foot leaves the stem at y=200 and runs straight to (40,0). |
| ד | dalet | 2 | Top bar from x=470 to x=30; the right side stands at x=370, so the bar ends in an ear 100 units past it (dalet versus resh). |
| ה | he | 3 | Top bar x=40..420, right side at x=420 to the baseline, square corner; the left leg at x=60 starts at y=360, leaving a gap under the bar. |
| ו | vav | 1 | Head (40,545)->(130,545), then the stem straight down to the baseline. |
| ז | zayin | 2 | Top bar x=30..225; the stem drops from its middle (125) to the baseline. |
| ח | het | 3 | Top bar x=40..420 with both sides full height, square corners, no gap. |
| ט | tet | 3 | U-shaped body: left side at x=40 and right side at x=440, round bottom corners of radius 150. The right side stops at y=455 and turns over a half circle (centre (340,455), radius 100) into the inner curl, which ends at (240,340). |
| י | yod | 1 | Head (40,545)->(130,545), then a short stem down to y=320 (hangs from the top). |
| ך | final kaf | 2 | Top bar from x=30, round top-right corner of radius 90, right side at x=410 down to the descender y=-160. |
| כ | kaf | 2 | Top bar from x=40, round corners of radius 90 at the top right and bottom right, right side at x=440, base back to x=30 (no heel). |
| ל | lamed | 3 | Mast at x=50 from the ascender y=710 down to y=500; bar at y=500 to x=380; the body is a quarter ellipse (centre (140,500), radii 240 and 500) from (380,500) down to (140,0). |
| ם | final mem | 3 | Closed square box x=40..420, y=0..545, sharp corners. |
| מ | mem | 2 | Left leg from (40,545) to (70,0). From the same top-left point the top runs right, round corners of radius 90, right side at x=440, base back to x=200, leaving a 130-unit opening at the bottom left (mem versus final mem). |
| ן | final nun | 1 | Head (40,545)->(130,545), stem straight down to the descender y=-160. |
| נ | nun | 1 | Head (110,545)->(200,545), stem down to the baseline, base back to x=40. |
| ס | samekh | 3 | Flat top x=50..350, round top-right corner of radius 80, sides at x=50 and x=430, and a round bottom of two quarter circles of radius 190 meeting at (240,0). The top-left corner is sharp. |
| ע | ayin | 2 | Right arm from (430,545) slanting to (250,0), turning on a radius 160 into a short base tail to (30,0); the left arm runs from (60,545) to the right arm at y=260. |
| ף | final pe | 3 | Top from x=70 with the pe hook (down to y=330, radius 60, to (180,330)); round top-right corner of radius 90; right side at x=410 down to y=-160. |
| פ | pe | 3 | Like kaf (top from x=80, round corners of radius 90, right side x=440, base to x=30) with an inner hook: from the top-left end (80,545) down to y=330, turning on a radius 60 into the counter to (190,330). |
| ץ | final tsadi | 2 | Stem from (60,545) slanting to (230,300), turning on a radius 80 straight down to the descender y=-160; the right arm runs from (430,545) to the stem at 88% of its slant. |
| צ | tsadi | 2 | Main stroke from (60,545) slanting to the bottom right (400,0), turning on a radius 50 into the base back to (40,0); the right arm runs from (430,545) to the main stroke at 45% of its slant. |
| ק | qof | 3 | Like resh (top from x=40, round top-right corner of radius 80, right side at x=440 to the baseline) plus a left leg at x=70 from y=360 down to y=-160. |
| ר | resh | 2 | Top bar from x=40, round top-right corner of radius 90, right side at x=420 down to the baseline; no ear. |
| ש | shin | 3 | Three prongs on one round base: right arm at x=450 and left arm at x=50, each turning on a radius 150 into the base, meeting at (250,0); the middle arm drops from (250,545) to the same point. |
| ת | tav | 3 | Top bar x=50..440, right side at x=440, square corner; the left leg is set in at x=130 and ends in a foot to (40,0) (tav versus het). |

Variants used: q1=split, q2=split, q3=diagonal-first, q4=default, q5=fixed

<!-- construct.py log: end -->

## Digits

Copied from `income/design-catalog/designcat/glyphs.py` `_digits()`, an in-code stroke
alphabet in this repository that uses no font file (SHA-256 of that file when copied,
2026-12-06: `e08c007365f322cf38caf420b6b123a780aa0cf029f154a6547126f4cb187384`). The same
polylines, scaled to height 560, draw the stroke-number labels of the Arrows style. With
`q5=fixed`, 0 and 9 start at the top and run counter-clockwise and 4 is two strokes
(owner to confirm, spec section 7, Q5).

## Punctuation

Maqaf, geresh, gershayim, full stop and comma are the spec's own numbers (section 4.3).
