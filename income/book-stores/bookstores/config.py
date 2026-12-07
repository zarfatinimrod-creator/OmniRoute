"""What is built, for which store, at what price, with which words.

Values come from the spec of this stream (read 2026-12-06). No pen name, seed,
account or path is kept here: those arrive on the command line.
"""

AI_TAIL = "The puzzles and drawings were made by ordinary program code."
# Since the v2 paperbacks (2026-12-06) KDP's image answer is Yes for every book: the ladder
# and swallow cover designs were laid out by an AI assistant as drawing code, and Garden's
# pictures were designed as pixel grids by one. Each line below says the same.
COVERS_TAIL = "The puzzles and the drawings inside were made by ordinary program code."
AI_LINES = {
    "sudoku": "The lessons and instructions were drafted with an AI assistant and edited. The "
              "cover's ladder design was laid out by an AI assistant as drawing code. " + COVERS_TAIL,
    "birds": "The habitat grouping and instructions were drafted with an AI assistant and edited. "
             "The cover's swallow design was laid out by an AI assistant as drawing code. "
             + COVERS_TAIL,
    "both": "The lessons, habitat grouping and instructions were drafted with an AI assistant and "
            "edited. The ladder and swallow cover designs were laid out by an AI assistant as "
            "drawing code. " + COVERS_TAIL,
    "garden": "The lessons and instructions were drafted with an AI assistant and edited. " + AI_TAIL
              + " The pictures were designed as pixel grids by an AI assistant, then checked and edited.",
    # the four-book bundle holds all four covers and Garden Nonograms' pictures
    "library": "The lessons, habitat grouping and instructions were drafted with an AI assistant "
               "and edited. The ladder and swallow cover designs were laid out by an AI assistant "
               "as drawing code, and the pictures of Garden Nonograms were designed as pixel grids "
               "by an AI assistant, then checked and edited. The puzzles and the other drawings "
               "were made by ordinary program code.",
}
# AI lines that disclose AI-made pictures: on itch.io these products declare text and images.
# A book whose paperback answers Yes to KDP's image question may only be sold with one of
# these lines (texts.ai_images_unsaid; the build stops otherwise).
AI_IMAGES = {"sudoku", "birds", "both", "garden", "library"}

LICENCE_LINE = ("Personal licence: print any page as often as you like for your own household. "
                "Please do not share or resell this file.")
BUNDLE_LICENCE = "Each PDF carries its personal licence on page 2."
SAMPLER_LICENCE = ("This sampler is free. You may print it and pass the whole file on, unchanged, "
                   "to anyone; please do not sell it.")

REFUND_POLICY = "Not what you expected? Write within 14 days of purchase and get a full refund."

BANNED = ["best", "ultimate", "amazing", "bestseller", "perfect gift", "brain health", "memory",
          "dementia", "alzheimer", "iq", "stress relief", "guaranteed"]
STORE_WORDS = {"itch": ["itch.io", "itch"], "gumroad": ["gumroad"], "payhip": ["payhip"],
               "lulu": ["lulu"], "kdp": ["amazon", "kdp"]}

# ------------------------------------------------------------------ the books

BOOKS = {
    "sudoku-ladder": {
        "wave": 1, "input": "pb", "ai": "sudoku",
        # Lulu recommends a 1 in inside margin at 151-400 pages; 0.75 in is the KDP file
        "lulu_gutters": [1.0, 0.75],
        "lulu_list_usd": "14.99",
        "lulu_category": "Games & Activities / Sudoku",
        "printable": "copy",   # the generator's own printable edition, byte for byte
        "printable_dir": "sudoku-ladder-printable",
        "printable_files": {"letter": "sudoku-ladder-letter.pdf", "a4": "sudoku-ladder-a4.pdf"},
    },
    "birdwatcher": {
        "wave": 1, "input": "pb", "ai": "birds",
        # 0.75 in shrinks some name lists to 14 pt; 0.70 in (Lulu's 0.5 in safety + 0.2 in
        # gutter, above its 0.625 in recommendation for 61-150 pages) keeps every text at 16 pt
        "lulu_gutters": [0.75, 0.70],
        "lulu_list_usd": "10.99",
        "lulu_category": "Games & Activities / Word & Word Search",
        "printable": "impose",
        # true of the 6 x 9 paperback only: cut from the subtitle on the printable cover
        "printable_subtitle_cut": ", in a Travel-Friendly Size",
        # the book's own title page (page 3 of the home-print file) still names that size
        "printable_title_page_names_size": True,
    },
    "sudoku-ladder-2": {
        "wave": 2, "input": "pb2", "ai": "sudoku",
        "lulu_gutters": [0.75, 0.70],
        "lulu_list_usd": "13.99",
        "lulu_category": "Games & Activities / Sudoku",
        "printable": "impose",
    },
    "garden-nonograms": {
        "wave": 2, "input": "pb2", "ai": "garden", "needs_naming_check": True,
        "lulu_gutters": [0.75, 0.70],
        "lulu_list_usd": "13.99",
        "lulu_category": "Games & Activities / Puzzles",
        "printable": "impose",
    },
}

# corrections to the KDP description in the Lulu listing: (old, new, why)
LULU_DESCRIPTION_CHANGES = [
    ("Large print throughout:", "Large-print puzzles:",
     "the solution pages and grid labels are smaller than 16 pt"),
    ("The names follow the current American Ornithological Society checklist, so the book uses "
     "today's names,",
     "The names follow the American Ornithological Society checklist as it stood in December "
     "2026, so the book uses its names,",
     "a listing stays up for years; the book itself dates the checklist"),
]

LULU_PRINT = {
    "Interior color": "Standard Black & White",
    "Paper type": "60# White",
    "Binding": "Paperback (perfect bound)",
    "Cover finish": "Matte",
    "Language": "English",
    "Visibility": "Public",
    "Distribution": "Lulu Bookstore only (no retail distribution, no ISBN, no proof copy)",
}

# ------------------------------------------------------------------ digital products

PRODUCTS = {
    "sudoku-ladder-printable": {
        "wave": 1, "book": "sudoku-ladder", "price_usd": "4.99", "ai": "sudoku",
        "name": "The Sudoku Ladder, Printable Edition (US Letter and A4)",
        "tagline": "{puzzles} large-print sudoku in five levels, with a lesson before each level. "
                   "US Letter and A4 PDFs.",
        "description": (
            "{puzzles} sudoku that climb in five levels, graded by the hardest solving technique "
            "each one needs. Every level opens with a lesson that shows the next technique on a "
            "real puzzle: single candidates, hidden singles, pointing and claiming, pairs, triples, "
            "X-wings and Y-wings. One puzzle per page in large print, an optional hint on each, and "
            "full solutions at the back. The download holds two PDFs, US Letter and A4, {pages} "
            "pages each. Every puzzle has exactly one solution, checked by computer, and none needs "
            "guessing. Personal licence: print the pages as often as you like for your own use at "
            "home or in your own classroom. Please do not share the file. These are the same "
            "puzzles as the paperback The Sudoku Ladder."),
        "tags": ["sudoku", "printable", "puzzle book", "large print", "logic puzzle",
                 "learn sudoku", "pdf", "a4", "us letter"],
    },
    "birdwatcher-printable": {
        "wave": 1, "book": "birdwatcher", "price_usd": "3.99", "ai": "birds",
        "name": "Birdwatcher's Word Search, Printable Edition (US Letter and A4)",
        "tagline": "{puzzles} large-print word searches of North American birds, grouped by "
                   "habitat. US Letter and A4 PDFs.",
        "description": (
            "{puzzles} large-print word searches of North American birds, grouped by habitat: "
            "backyards and feeders, woods and forests, marshes, lakes and rivers, shores and open "
            "sea, prairies and farms, mountains and the far north, deserts and borderlands, and "
            "raptors and night birds. {names} hidden names from {birds} different birds of the "
            "United States and Canada, under their American Ornithological Society names (checklist "
            "of December 2026). "
            "The first {band} puzzles run across and down, the next {band} add diagonals, the last "
            "{band} add backwards words. Full solutions with every name outlined. The download "
            "holds two PDFs, US Letter and A4, {pages} pages each. Personal licence: print any page "
            "as often as you like for your own household. These are the same puzzles as the "
            "paperback Birdwatcher's Word Search."),
        "tags": ["word search", "birds", "birdwatching", "printable", "large print", "puzzle book",
                 "pdf", "a4", "us letter"],
    },
    "sampler": {
        "wave": 1, "book": None, "price_usd": "0", "ai": "both",
        "name": "{author} Sampler: Free Printable Puzzles (US Letter and A4)",
        "tagline": "Free: sudoku lessons and bird word searches to print, with solutions.",
        "description": (
            "A free {pages}-page taste of two puzzle books: how to play sudoku, the first lesson "
            "of The Sudoku Ladder with three of its puzzles, and three bird word searches from "
            "Birdwatcher's Word Search, all with solutions. Large-print puzzles, US Letter and A4."),
        "tags": ["free", "printable", "sudoku", "word search", "large print", "puzzle sampler"],
    },
    "sudoku-ladder-2-printable": {
        "wave": 2, "book": "sudoku-ladder-2", "price_usd": "4.99", "ai": "sudoku",
        "name": "The Sudoku Ladder, Book 2, Printable Edition (US Letter and A4)",
        "tagline": "{puzzles} large-print hard sudoku, rungs 6 to 10, two lesson pages before each "
                   "rung. US Letter and A4 PDFs.",
        "description": (
            "{puzzles} hard sudoku that climb rungs 6 to 10, graded by the hardest solving "
            "technique each one needs. Every rung opens with two lesson pages that show its "
            "techniques on a real puzzle: skyscrapers and two-string kites, swordfish, XYZ-wings "
            "and W-wings, simple coloring, and XY-chains. One puzzle per page in large print, an "
            "optional hint on each, and full solutions at the back. The download holds two PDFs, "
            "US Letter and A4, {pages} pages each. Every puzzle has exactly one solution, checked "
            "by computer, and none needs guessing. Personal licence: print any page as often as "
            "you like for your own household. These are the same puzzles as the paperback The "
            "Sudoku Ladder, Book 2."),
        "tags": ["sudoku", "hard sudoku", "printable", "puzzle book", "large print",
                 "logic puzzle", "pdf", "a4", "us letter"],
    },
    "garden-nonograms-printable": {
        "wave": 2, "book": "garden-nonograms", "price_usd": "4.99", "ai": "garden",
        "name": "Garden Nonograms, Printable Edition (US Letter and A4)",
        "tagline": "{puzzles} large-print picture logic puzzles of the garden, 10 x 10 to 20 x 20. "
                   "US Letter and A4 PDFs.",
        "description": (
            "{puzzles} large-print picture logic puzzles (nonograms) of garden subjects in five "
            "levels, from 10 x 10 to 20 x 20. The numbers beside each row and above each column "
            "give the runs of shaded squares; shade them and a picture appears. Every puzzle can "
            "be solved one line at a time, without guessing, and has exactly one solution, checked "
            "by computer. A how-to page with a worked example, a lesson before each level, and full "
            "solutions at the back. The download holds two PDFs, US Letter and A4, {pages} pages "
            "each. Personal licence: print any page as often as you like for your own household. "
            "These are the same puzzles as the paperback Garden Nonograms."),
        "tags": ["nonogram", "picture logic", "griddler", "printable", "large print",
                 "puzzle book", "pdf", "a4", "us letter"],
    },
    "library-bundle": {
        "wave": 2, "book": None, "price_usd": "12.99", "ai": "library",
        "name": "{author} Printable Puzzle Library (4 books, US Letter and A4)",
        "tagline": "Four printable puzzle books in one download, {puzzles} puzzles.",
        "description": (
            "All four printable editions in one download: The Sudoku Ladder, The Sudoku Ladder, "
            "Book 2, Birdwatcher's Word Search and Garden Nonograms, {puzzles} puzzles in all, "
            "each book as a US Letter and an A4 PDF, with full solutions. " + BUNDLE_LICENCE),
        "tags": ["printable", "puzzle book", "sudoku", "word search", "nonogram", "large print",
                 "pdf", "bundle"],
    },
}

# ------------------------------------------------------------------ stores

STORES = {
    "itch": {
        "label": "itch.io",
        "images": {"cover-630x500.png": (630, 500)},
        "shots": 4, "shot_width": 1200,
        "cover_max_bytes": 3 * 1024 * 1024,
    },
    "gumroad": {
        "label": "Gumroad",
        "images": {"cover-1280x720.png": (1280, 720), "thumb-600x600.png": (600, 600)},
    },
    "payhip": {
        "label": "Payhip",
        "images": {"image-1200x1200.png": (1200, 1200)},
    },
}
STORE_ORDER = ["itch", "gumroad", "payhip"]
