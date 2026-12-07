"""Book 1 vocabulary: which words, in which puzzle, with which gloss and transliteration.

The rules are code; the human choices are small tables in data/ (theme lists, glosses,
transliteration overrides, print overrides, exclusions), each checked here.
"""
import collections
import csv
import os
import re
import unicodedata

from . import data, hebrew, translit

DATA = os.path.join(data.CODE, "data")
DIVINE_IDS = {3068, 3069, 3050, 410, 433, 430, 136, 7706}
CORE_SIZE = 300
CORE_PUZZLES = 24
THEME_SIZE = 12
MAX_CORE_IN_THEME = 3
SHORT_WORDS = 50
GLOSS_MAX = 24
GLOSS_FILLERS = {"to", "a", "the", "of"}
GLOSS_LABELS = {"(object marker)", "(man)", "(woman)", "(place)", "(people)", "(region)",
                "(river)", "(city)", "(mountain)", "(question)", "(verb)", "(noun)",
                "(see halakh)"}      # H3212: Strong's files forms of halakh such as lekh here

# (key, title, kind, part-of-speech rule). kind "list" reads data/themes.tsv; the others
# are counted from the text. Lists come first, so a counted theme never takes their words.
THEMES = [
    ("numbers", "Numbers", "list", "noun"),
    ("motion", "Verbs of motion", "list", "verb"),
    ("speech", "Verbs of speech, sound and sight", "list", "verb"),
    ("family", "Family and household", "list", "noun"),
    ("body", "The body", "list", "noun"),
    ("animals", "Animals", "list", "noun"),
    ("nature", "Nature", "list", "noun"),
    ("time", "Time", "list", "noun"),
    ("worship", "Worship", "list", "noun"),
    ("war", "War and kingship", "list", "noun"),
    ("food", "Food and farming", "list", "noun"),
    ("describe", "Describing words", "list", "adjective"),
    ("kings", "Kings and prophets", "list", "name"),
    ("genesis-people", "People of Genesis", "people", "name"),
    ("places-1", "Lands and regions", "list", "name"),
    ("places-2", "Cities and towns", "list", "name"),
    ("genesis-1", "Genesis 1", "passage", "any"),
    ("psalms", "Words of the Psalms", "book", "any"),
    ("finals", "Words ending in final letters", "finals", "any"),
    ("next", "The next twelve words", "next", "any"),
]
THEME_ORDER = ["genesis-1", "genesis-people", "kings", "places-1", "places-2", "numbers",
               "family", "body", "animals", "nature", "food", "time", "motion", "speech",
               "describe", "worship", "war", "psalms", "finals", "next"]
FINAL_QUOTA = {"ם": 3, "ן": 3, "ך": 2, "ף": 2, "ץ": 2}
GENESIS_1 = ("Gen", (1, 1), (2, 3))


class VocabError(Exception):
    pass


def read_tsv(name):
    rows = []
    with open(os.path.join(DATA, name), encoding="utf-8") as handle:
        for row in csv.reader(handle, delimiter="\t"):
            if row and not row[0].startswith("#"):
                rows.append([cell.strip() for cell in row])
    return rows


def pos_tags(entry):
    return entry.pos.split()


def is_name(entry):
    return any(tag.startswith("n-pr") for tag in pos_tags(entry))


def is_place(entry):
    return any("loc" in tag for tag in pos_tags(entry))


def is_person(entry):
    tags = pos_tags(entry)
    return any(tag in ("n-pr-m", "n-pr-f") for tag in tags) and not is_place(entry)


def fits(entry, rule):
    tags = pos_tags(entry)
    if rule == "verb":
        return "v" in tags
    if rule == "adjective":
        return "a" in tags or "a-m" in tags
    if rule == "name":
        return is_name(entry)
    if rule == "place":
        return is_place(entry)
    if rule == "noun":
        return "v" not in tags[:1] and not is_name(entry)
    return True


class Lexicon:
    """Strong's entries, counts and the print/exclusion tables, with the eligibility rule."""

    def __init__(self, entries, counts, overrides=None, exclusions=None):
        self.entries = entries
        self.counts = counts
        self.overrides = overrides if overrides is not None else {
            int(r[0]): r[1] for r in read_tsv("headwords.tsv")}
        self.exclusions = exclusions if exclusions is not None else {
            int(r[0]): r[1] for r in read_tsv("exclude.tsv")}

    def pointed(self, sid):
        """The printed pointed form: the headword without cantillation, or its override."""
        text = self.overrides.get(sid) or hebrew.strip_cantillation(self.entries[sid].word)
        return hebrew.nfd(text)

    def grid_form(self, sid):
        return hebrew.consonants(self.pointed(sid))

    def why_not(self, sid):
        """None when the lemma may appear in the book, else the reason."""
        entry = self.entries.get(sid)
        if entry is None:
            return "not in Strong's dictionary"
        if sid in DIVINE_IDS:
            return "name of God"
        if entry.lang == "arc":
            return "Aramaic"
        if any(ch in entry.word for ch in " -־"):
            return "more than one word"
        if sid in self.exclusions:
            return self.exclusions[sid]
        try:
            hebrew.check_run(self.pointed(sid))
        except hebrew.HebrewError as error:
            return str(error)
        if not hebrew.final_form_ok(self.grid_form(sid)):
            return "final letter forms out of place"
        return None

    def eligible_by_frequency(self):
        """Eligible lemmas, most frequent first (ties by Strong's number)."""
        ranked = sorted(self.counts.items(), key=lambda kv: (-kv[1], kv[0]))
        return [sid for sid, _ in ranked if self.why_not(sid) is None]

    def length(self, sid):
        return len(self.grid_form(sid))


def core_words(lex):
    grid = [sid for sid in lex.eligible_by_frequency() if 3 <= lex.length(sid) <= 7]
    return grid[:CORE_SIZE], grid[CORE_SIZE:]


def short_words(lex, size=SHORT_WORDS):
    return [sid for sid in lex.eligible_by_frequency() if lex.length(sid) == 2][:size]


def theme_lists():
    lists = collections.defaultdict(list)
    for row in read_tsv("themes.tsv"):
        lists[row[0]].append(int(row[1]))
    return lists


def conflict(a, b):
    """Two grid words cannot share a page when one is inside the other or inside its
    reverse (in an 8-direction grid both would be found more than once)."""
    return a in b or b in a or a in b[::-1] or b in a[::-1]


def pick_counted(candidates, used, core_set, lex, limit=THEME_SIZE, max_core=MAX_CORE_IN_THEME,
                 forms=None):
    """First `limit` candidates not yet used, at most `max_core` of them core words, no
    two in conflict, no grid form already taken by another word of the book."""
    chosen, n_core = [], 0
    forms = forms if forms is not None else set()
    for sid in candidates:
        if sid in used or not 3 <= lex.length(sid) <= 7:
            continue
        form = lex.grid_form(sid)
        if sid in core_set:
            if n_core >= max_core:
                continue
        elif form in forms:
            continue
        if any(conflict(form, lex.grid_form(other)) for other in chosen):
            continue
        chosen.append(sid)
        n_core += sid in core_set
        if len(chosen) == limit:
            break
    return chosen


def build_themes(lex, core, rest, counts_by):
    """{theme key: [sid]} for the 20 themed puzzles. counts_by maps 'genesis', 'genesis-1',
    'psalms' to Counters of Strong's numbers."""
    core_set = set(core)
    lists = theme_lists()
    used = set()
    forms = {lex.grid_form(sid) for sid in core}
    out = {}

    def take(key, sids):
        out[key] = sids
        used.update(sids)
        forms.update(lex.grid_form(s) for s in sids)

    for key, title, kind, rule in THEMES:
        if kind != "list":
            continue
        sids = lists.get(key, [])
        for sid in sids:
            if lex.why_not(sid) is not None:
                raise VocabError("theme %s: H%d cannot be used (%s)" % (key, sid, lex.why_not(sid)))
            if not fits(lex.entries[sid], rule):
                raise VocabError("theme %s: H%d (%s) is not a %s" % (
                    key, sid, lex.entries[sid].pos, rule))
            if sid in used:
                raise VocabError("theme %s: H%d is already in another theme" % (key, sid))
            if not 3 <= lex.length(sid) <= 7:
                raise VocabError("theme %s: H%d has %d letters" % (key, sid, lex.length(sid)))
            if sid not in core_set and lex.grid_form(sid) in forms:
                raise VocabError("theme %s: H%d spells the same as another word" % (key, sid))
            forms.add(lex.grid_form(sid))
        if len(sids) != THEME_SIZE:
            raise VocabError("theme %s has %d words, wants %d" % (key, len(sids), THEME_SIZE))
        if sum(s in core_set for s in sids) > MAX_CORE_IN_THEME:
            raise VocabError("theme %s repeats more than %d core words" % (key, MAX_CORE_IN_THEME))
        for i, a in enumerate(sids):
            for b in sids[i + 1:]:
                if conflict(lex.grid_form(a), lex.grid_form(b)):
                    raise VocabError("theme %s: H%d and H%d hide inside each other" % (key, a, b))
        out[key] = sids
        used.update(sids)

    def ranked(counter, keep):
        return [sid for sid, _ in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
                if lex.why_not(sid) is None and keep(lex.entries[sid])]

    people = ranked(counts_by["genesis"], is_person)
    take("genesis-people", pick_counted(people, used, core_set, lex, forms=forms))
    take("genesis-1", pick_counted(ranked(counts_by["genesis-1"], lambda e: True), used,
                                   core_set, lex, forms=forms))
    take("psalms", pick_counted(ranked(counts_by["psalms"], lambda e: not is_name(e)), used,
                                core_set, lex, forms=forms))
    # "next" picks before "finals", so it holds the most frequent words after the core that
    # no earlier theme took; its note prints their rank range
    take("next", pick_counted(rest, used, core_set, lex, max_core=0, forms=forms))
    finals = []
    for letter, quota in FINAL_QUOTA.items():
        pool = [sid for sid in rest if lex.grid_form(sid).endswith(letter)]
        finals += pick_counted(pool, used | set(finals), core_set, lex, limit=quota,
                               max_core=0, forms=forms)
    take("finals", finals)
    for key in out:
        if len(out[key]) != THEME_SIZE:
            raise VocabError("theme %s found only %d words" % (key, len(out[key])))
    return out


def theme_note(key, sids, counts_by, rank):
    """The note printed under a counted theme's title. Every number in it is computed from
    the counts (rank: frequency rank among the 3-7 letter words, core words 1-300), and
    note_problems() checks it again; "" for themes without a note."""
    if key == "genesis-1":
        return "Each word occurs %d or more times in Genesis 1:1-2:3." % min(
            counts_by["genesis-1"][s] for s in sids)
    if key == "genesis-people":
        return "Each is named %d or more times in Genesis." % min(
            counts_by["genesis"][s] for s in sids)
    if key == "psalms":
        return "Each word occurs %d or more times in the Psalms." % min(
            counts_by["psalms"][s] for s in sids)
    if key == "finals":
        return "Every word ends in one of the five final letters."
    if key == "next":
        ranks = [rank[s] for s in sids]
        return "Ranked %d-%d by frequency, after the core %d." % (min(ranks), max(ranks),
                                                                  CORE_SIZE)
    return ""


def note_problems(note, sids, lex, counts_by, rank):
    """Reasons a printed theme note is untrue of its words, recomputed from the counts; a
    note whose wording is not one of the known claims is refused."""
    if not note:
        return []
    rules = [
        (r"Each word occurs (\d+) or more times in Genesis 1:1-2:3\.",
         lambda m, s: counts_by["genesis-1"][s] >= int(m.group(1)), "genesis-1"),
        (r"Each is named (\d+) or more times in Genesis\.",
         lambda m, s: is_person(lex.entries[s]) and counts_by["genesis"][s] >= int(m.group(1)),
         "genesis"),
        (r"Each word occurs (\d+) or more times in the Psalms\.",
         lambda m, s: counts_by["psalms"][s] >= int(m.group(1)), "psalms"),
        (r"Every word ends in one of the five final letters\.",
         lambda m, s: lex.grid_form(s)[-1] in hebrew.FINALS, None),
        (r"Ranked (\d+)-(\d+) by frequency, after the core (\d+)\.",
         lambda m, s: int(m.group(3)) == CORE_SIZE < int(m.group(1)) <= rank[s] <= int(m.group(2)),
         None),
    ]
    for pattern, holds, counter in rules:
        m = re.fullmatch(pattern, note)
        if not m:
            continue
        faults = ["H%d does not fit the note %r" % (s, note) for s in sids if not holds(m, s)]
        if counter and int(m.group(1)) < 2:
            faults.append("%r: 'or more times' needs at least 2" % note)
        return faults
    return ["note %r is not a claim the build can check" % note]


def chunk_core(core, lex, puzzles=CORE_PUZZLES):
    """Split the core list in frequency order into puzzles of 12 and 13 words (the first
    puzzles take 12), then swap a word with the next puzzle's when two words of one
    puzzle hide inside each other."""
    size = len(core)
    big = size - 12 * puzzles          # puzzles with 13 words
    sizes = [12] * (puzzles - big) + [13] * big
    groups, i = [], 0
    for n in sizes:
        groups.append(list(core[i:i + n]))
        i += n
    for g in range(len(groups)):
        for _ in range(50):
            bad = [(a, b) for x, a in enumerate(groups[g]) for b in groups[g][x + 1:]
                   if conflict(lex.grid_form(a), lex.grid_form(b))]
            if not bad:
                break
            word = bad[0][1]
            other = groups[g + 1] if g + 1 < len(groups) else groups[g - 1]
            for k, cand in enumerate(other):
                if all(not conflict(lex.grid_form(cand), lex.grid_form(w))
                       for w in groups[g] if w != word) and \
                        all(not conflict(lex.grid_form(word), lex.grid_form(w))
                            for w in other if w != cand):
                    pos = groups[g].index(word)
                    groups[g][pos], other[k] = cand, word
                    break
            else:
                raise VocabError("cannot separate H%d from its look-alike" % word)
        else:
            raise VocabError("puzzle %d keeps a conflict" % (g + 1))
    return groups


# ------------------------------------------------------------------ glosses


def tokens(text):
    return re.findall(r"[a-z]+", text.lower())


def source_words(entry):
    """Every word of the entry's meaning, usage, source and defs, plus the forms the KJV
    usage notation spells out: "even(-ing, tide)" also gives "evening"."""
    text = " ".join([entry.meaning, entry.usage, entry.source] + list(entry.defs))
    words = set(tokens(text)) | set(tokens(text.replace("-", "")))
    for stem, inner in re.findall(r"([A-Za-z]+)\(([^)]*)\)", text):
        for item in inner.split(","):
            item = item.strip()
            if item.startswith("-") and item[1:].isalpha():
                words.add((stem + item[1:]).lower())
    return words


INFLECTIONS = ("s", "es", "d", "ed", "ing")


def occurs(word, allowed):
    """A gloss word occurs when it, or an inflected form of it ("name" for "named"),
    is one of the entry's words."""
    return word in allowed or any(word + end in allowed for end in INFLECTIONS)


def gloss_problems(sid, gloss, entry):
    """Reasons a gloss breaks the rule; empty when every content word is Strong's own."""
    faults = []
    if not gloss:
        return ["no gloss"]
    if len(gloss) > GLOSS_MAX:
        faults.append("longer than %d characters" % GLOSS_MAX)
    text = gloss
    for label in GLOSS_LABELS:
        text = text.replace(label, " ")
    if "(" in text or "[" in text:
        faults.append("unknown label in %r" % gloss)
    allowed = source_words(entry)
    for word in tokens(text):
        if not occurs(word, allowed) and word not in GLOSS_FILLERS:
            faults.append("%r is not in Strong's entry H%d" % (word, sid))
    return faults


def load_glosses():
    return {int(r[0]): r[1] for r in read_tsv("glosses.tsv")}


def load_translit_overrides():
    return {int(r[0]): (r[1], r[2] if len(r) > 2 else "") for r in read_tsv("translit_overrides.tsv")}


def is_proper(entry):
    """Strong's capitalises names and gentilics in its transliteration. The marks for alef
    and ayin (ʼ ʻ) are letters to str.isalpha (Unicode category Lm) but have no case, so
    they are skipped: 'ʼAbrâhâm' is a name."""
    letters = [ch for ch in entry.xlit if ch.isalpha() and unicodedata.category(ch) != "Lm"]
    return bool(letters) and letters[0].isupper()


def transliteration(sid, lex, overrides):
    if sid in overrides:
        return overrides[sid][0]
    return translit.transliterate(lex.pointed(sid), proper=is_proper(lex.entries[sid]))


def reference_xlits(sid, lex):
    """Strong's notation of the form we print: the headword's xlit; a listed alternative's
    xlit when we print that alternative; the headword's xlit without its vowel letters
    when we print the text's majority spelling (headwords.tsv)."""
    entry = lex.entries[sid]
    printed = hebrew.consonants(lex.pointed(sid))
    if printed == hebrew.consonants(hebrew.strip_cantillation(entry.word)):
        return [entry.xlit]
    alts = [x for w, x in entry.alts if hebrew.consonants(hebrew.strip_cantillation(w)) == printed]
    return alts or [translit.xlit_defective(entry.xlit)]


def translit_problems(sid, lex, overrides):
    """Skeleton must match Strong's xlit of the printed form (hard); vowel classes too
    unless an override row decides the word."""
    refs = reference_xlits(sid, lex)
    faults = []
    ours = translit.skeleton(lex.pointed(sid))
    if ours not in [translit.xlit_skeleton(x) for x in refs]:
        faults.append("H%d: consonants %s differ from Strong's %s" % (
            sid, ours, " / ".join(translit.xlit_skeleton(x) for x in refs)))
    if sid not in overrides and \
            translit.vowels_of(lex.pointed(sid)) not in [translit.xlit_vowels(x) for x in refs]:
        faults.append("H%d: vowels %s differ from Strong's %s (add an override row)" % (
            sid, translit.vowels_of(lex.pointed(sid)),
            " / ".join(translit.xlit_vowels(x) for x in refs)))
    return faults


# ------------------------------------------------------------------ written spellings

WRITTEN_SHARE = 0.20      # a printed spelling must be the text's own in this share of tokens


def written_class(morph, text):
    """(class, written stem) of one morphhb word. The stem is the lemma's own morpheme:
    prefixes (and, the, in...) and a pronoun suffix are separate morphemes and are left
    out. The class says which tokens show the dictionary form: 'name' for every proper
    name; 's', 'p' or 'd' (the number) for a noun, adjective or participle in the absolute
    state with no suffix (morphhb tags nouns such as אויב 'enemy' as participles);
    'other' for a particle without suffix. 'bare' is any other token without a suffix
    (construct state, verb forms), used only for a lemma that has no token in a
    dictionary-form class. None for the rest (suffixed forms)."""
    morphs, parts = morph[1:].split("/"), text.split("/")
    i = max(k for k, m in enumerate(morphs) if not m.startswith("S"))
    m, suffix = morphs[i], i < len(morphs) - 1
    stem = hebrew.consonants(parts[i])
    if m.startswith("Np"):
        return "name", stem
    if suffix:
        return None, stem
    participle = m[:1] == "V" and len(m) == 6 and m[2] in "rs"
    if (m[:1] in "NA" or participle) and m.endswith("a"):
        return m[-2], stem
    if m[:1] in "NAV":
        return "bare", stem
    return "other", stem


# classes used only when a lemma has no token in a dictionary-form class, in this order:
# the tokens without a suffix, then every token
FALLBACK = ("bare", "any")


def _dictionary_keys(classes):
    """The classes a printed form is compared with (see FALLBACK)."""
    keys = [k for k in classes if k not in FALLBACK and classes[k]]
    return keys or [k for k in FALLBACK if classes.get(k)][:1]


def is_verb(entry):
    return "v" in pos_tags(entry)


def written_share(form, classes):
    """(share, class, tokens) for the class where `form` reaches its highest share: the
    share of tokens whose written stem is the form, or the form with letters in front of
    it (final letters read as their base letters). A stem with letters after the form is
    another spelling: לילה is not ליל, אליהו is not אליה. Classes are those of
    written_class; the FALLBACK classes are used only when the lemma has no token in a
    dictionary-form class."""
    best = (0.0, None, 0)
    target = hebrew.unify(form)
    for key in _dictionary_keys(classes):
        total = sum(classes[key].values())
        hits = sum(n for stem, n in classes[key].items()
                   if hebrew.unify(stem).endswith(target))
        if (hits / total, total) > (best[0], best[2]):
            best = (hits / total, key, total)
    return best


def majority_written(classes):
    """The most frequent written stem among the dictionary-form tokens (the FALLBACK
    classes when there are none); None for a lemma with no tokens."""
    pool = collections.Counter()
    for key in _dictionary_keys(classes):
        pool.update(classes[key])
    return pool.most_common(1)[0][0] if pool else None


def written_problems(sid, form, entry, classes):
    """The printed consonants must be the text's own spelling in at least WRITTEN_SHARE of
    the lemma's dictionary-form tokens. Verbs are exempt: they are printed in the
    dictionary's citation form (third person perfect, or the infinitive of hollow roots),
    which most verb tokens never show whatever the spelling."""
    if is_verb(entry):
        return []
    share, key, total = written_share(form, classes or {})
    if total and share >= WRITTEN_SHARE:
        return []
    return ["H%d: %s is written so in %.0f%% of %d %s tokens (most often %s)" % (
        sid, form, 100 * share, total, key or "no", majority_written(classes or {}))]


def headword_problems(sid, printed, entry, classes):
    """A printed form from headwords.tsv must spell the headword's consonants, a spelling
    the entry lists ("or ..."), or the majority written form in the pinned text."""
    ours = hebrew.consonants(printed)
    spellings = [hebrew.consonants(hebrew.strip_cantillation(w))
                 for w in [entry.word] + [w for w, _ in entry.alts]]
    if ours in spellings or ours == majority_written(classes or {}):
        return []
    return ["H%d: printed %s is not the headword %s, a listed spelling or the text's "
            "majority form %s" % (sid, ours, spellings[0], majority_written(classes or {}))]
