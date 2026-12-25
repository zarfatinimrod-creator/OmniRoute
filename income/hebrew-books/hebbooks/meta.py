"""metadata.md for each book: the values the owner pastes into KDP, with every number
taken from the built book (pages, puzzles, words, letters) and the costs from the
puzzle-books KDP module. verify.py checks the same file (acceptance check 6)."""
import re

from .pb import kdp

BANNED_WORDS = ("best", "free", "new", "fluent", "master", "guaranteed")
WITHHOLDING = 0.10

BOOK1 = {
    "keywords": ["old testament vocabulary practice", "seminary hebrew student gift",
                 "niqqud reading practice", "bible study activity book for adults",
                 "hebrew alphabet reading practice", "tanakh hebrew words",
                 "hebrew language learning puzzles"],
    "categories": ["Foreign Language Study & Reference > Hebrew",
                   "Religion > Biblical Studies (or Bible Study & Reference)",
                   "Puzzles & Games > Word Search"],
    "ai": ["Texts: Yes, \"Some sections, with minimal or no editing\" (introduction, "
           "instructions, theme names and this description were written by Claude).",
           "Images: No (cover and grids are drawn by program code from the puzzle data).",
           "Translations: Yes, \"Some sections\" (the short English meanings were chosen by "
           "Claude, using only words from each entry of Strong's public-domain dictionary; "
           "transliteration is rule-based code; the owner checks 40 of them on the owner sheet)."],
    "low_content": "No", "large_print": "Yes", "adult": "No",
    "week": "the week from Sunday 27 December 2026",
}
BOOK2 = {
    "keywords": ["hebrew alphabet for kids", "aleph bet handwriting practice",
                 "jewish preschool activity book", "hebrew school workbook kindergarten",
                 "learn to write hebrew", "hebrew writing practice book",
                 "first hebrew words with pictures"],
    "categories": ["Children's Books > Education & Reference > Foreign Language",
                   "Children's Books > Religions > Judaism",
                   "Children's Books > Activities, Crafts & Games > Activity Books"],
    "ai": ["Texts: Yes, \"Some sections, with minimal or no editing\".",
           "Images: Yes, \"Some sections\" (picture-word drawings, dot pictures and cover "
           "pictures were designed by Claude and drawn by code).",
           "Translations: Yes, \"Some sections\" (the English meanings of the 27 picture words "
           "were written by Claude; the owner checks them on the contact sheet)."],
    "low_content": "No", "large_print": "No", "adult": "No",
    "week": "the week from Sunday 3 January 2027",
    "reading_age": "4-7",
}


def description1(n_puzzles, n_core, n_themed, short_pages):
    short = "a page" if short_pages == 1 else "two pages"
    return (
        "Practice reading Biblical Hebrew one word at a time. This large print book hides the "
        "most frequent words of the Hebrew Bible in letter grids the way the text writes them: "
        "consonants without vowel points, final letter forms kept, read from right to left. "
        "Beside each grid, every word is printed with its vowel points, a simple "
        "transliteration and a short English meaning taken from Strong's public-domain Hebrew "
        "dictionary.\n\n"
        "Inside: %d puzzles of the %d most frequent Hebrew words of three letters or more (the "
        "names of God left out), in frequency order; %d themed puzzles (people, places, "
        "numbers, the body, animals, time, worship and more); grids that start with words "
        "running right to left and downward, then add every direction; %s of the most "
        "frequent short words; a list of the %d core words with how many times each occurs, "
        "counted from the Open Scriptures Hebrew Bible data; keys to the letters, final forms "
        "and transliteration; solutions to every puzzle.\n\n"
        "6 x 9 inches, black and white. The names of God are not printed in this book. Word "
        "data: Open Scriptures Hebrew Bible Project, CC BY 4.0."
        % (n_puzzles - n_themed, n_core, n_themed, short, n_core))


def description2(pages):
    return (
        "A workbook for children starting to write the Hebrew print letters, with instructions "
        "in English for the grown-up beside them. Each of the 22 letters gets three pages and "
        "each of the 5 final letters gets two: a big letter with numbered arrows that show "
        "where each stroke starts and which way it goes; the letter's name, its sound and a "
        "picture word to color (bayit, house; dag, fish; shemesh, sun); rows of outlined "
        "letters to trace, then empty rows to write alone; a find-the-letter game that puts "
        "the letter beside the letters it is easy to mix up.\n\n"
        "Letters with two sounds are taught as pairs: bet and vet, kaf and khaf, pe and fe, "
        "shin and sin. Each final letter stands next to the letter it belongs to. Review pages "
        "come after every few letters: match the letter to the picture and find the letter. "
        "Connect the dots in Alef-Bet order and small word searches that read from right to "
        "left come near the end, with a certificate and the answers.\n\n"
        "8.5 x 11 inches, %d black-and-white pages. Print letters only; script letters are "
        "not included." % pages)


def money(price, pages, trim):
    cost = kdp.printing_cost(pages, trim[0], trim[1])
    roy = kdp.royalty(price, pages, trim[0], trim[1])
    return {"cost": cost, "royalty": roy, "after": round(roy * (1 - WITHHOLDING), 2),
            "spine": kdp.spine_width(pages), "cover": kdp.cover_size(trim[0], trim[1], pages)}


def render(book, values, description, pages, author, extra_lines=()):
    m = money(book.PRICE_USD, pages, book.TRIM)
    trim = "%g x %g in" % book.TRIM
    lines = [
        "# %s: KDP values" % book.TITLE,
        "",
        "Paste these into KDP in %s. Paperback; free KDP ISBN; black ink, white paper; no "
        "bleed; trim %s; upload interior.pdf and cover.pdf from this folder." % (values["week"],
                                                                                 trim),
        "",
        "## Details",
        "- Language: English",
        "- Title: %s" % book.TITLE,
        "- Subtitle: %s" % book.SUBTITLE,
        "- Author: %s" % author,
        "- Edition, series: none",
        "",
        "## Description",
        "",
        description,
        "",
        "## Keywords (7)",
    ] + ["%d. %s" % (i + 1, k) for i, k in enumerate(values["keywords"])] + [
        "",
        "## Categories (closest names in KDP's picker; the exact names were not visible)",
    ] + ["- " + x for x in values["categories"]] + [
        "",
        "## Content questions",
        "- Low-content book: %s" % values["low_content"],
        "- Large print: %s" % values["large_print"],
        "- Adult content: %s" % values["adult"],
    ] + (["- Reading age: %s" % values["reading_age"]] if values.get("reading_age") else []) + [
        "- AI-generated content:",
    ] + ["  - " + a for a in values["ai"]] + [
        "",
        "## Print and price",
        "- Pages: %d" % pages,
        "- Trim: %s" % trim,
        "- Spine: %.4f in; full cover %.4f x %.4f in (with 0.125 in bleed)" % (
            m["spine"], m["cover"][0], m["cover"][1]),
        "- List price: %.2f USD (Amazon.com); other marketplaces: KDP's conversion" %
        book.PRICE_USD,
        "- Expanded Distribution: off",
        "- Printing cost: %.2f USD; royalty per copy: %.2f USD (%.2f USD after the US tax "
        "withholding of one tenth)" % (m["cost"], m["royalty"], m["after"]),
    ] + list(extra_lines) + [""]
    return "\n".join(lines)


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower())


def bigrams(text):
    w = words(text)
    return {" ".join(w[i:i + 2]) for i in range(len(w) - 1)}


def problems(title, subtitle, description, keywords, numbers_ok=None):
    """Acceptance check 6 on the metadata values; numbers_ok(description) checks numbers."""
    faults = []
    if len(title + subtitle) >= 200:
        faults.append("title + subtitle has %d characters" % len(title + subtitle))
    if len(keywords) != 7:
        faults.append("%d keywords" % len(keywords))
    taken = bigrams(title + " " + subtitle)
    for k in keywords:
        if len(k) > 50:
            faults.append("keyword over 50 characters: %s" % k)
        if bigrams(k) & taken:
            faults.append("keyword repeats a title phrase: %s (%s)" % (
                k, ", ".join(sorted(bigrams(k) & taken))))
    if len(description) > 4000:
        faults.append("description has %d characters" % len(description))
    if re.search(r"https?://|www\.|@|\.com\b", description):
        faults.append("description holds a URL or email")
    found = [w for w in BANNED_WORDS if w in words(description)]
    if found:
        faults.append("description uses %s" % ", ".join(found))
    if re.search(r"\b(reviews|reviewers?|stars?|rated)\b|[\"\u201c\u201d]", description):
        faults.append("description holds a review or a quote")
    if numbers_ok:
        faults += numbers_ok(description)
    return faults
