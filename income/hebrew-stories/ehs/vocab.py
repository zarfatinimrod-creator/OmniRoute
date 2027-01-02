"""The vocabulary and apparatus checker.

Every Hebrew token in the stories, titles, glossaries and glosses must be a row of forms.tsv
or names.tsv, exactly as pointed (prefixed forms are their own rows; nothing is guessed).
Every form's lemma must be in lemmas.tsv. `check()` returns a report dict; its "errors" list
must be empty before a build is shipped.
"""
import shutil
import subprocess

from .text import consonants, has_hebrew, is_pointed, niqqud_problems, tokens

LIMITS = {
    "lemmas": (250, 320), "names": 15, "story_tokens": (100, 150), "sentence_max": 14,
    "sentence_avg": 9.0, "first_new": 45, "later_new": 30, "glossary": (10, 15),
    "questions": (3, 5), "shared_run": 8,
}
PREFIX_LEMMAS = {"הַ", "וְ", "לְ", "בְּ", "מִן"}
# Story tokens allowed without any vowel point (none are needed in this book so far).
POINTLESS_OK = set()
ALEFBET = "אבגדהוזחטיכךלמםנןסעפףצץקרשת"
FINAL = {"ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"}


def alefbet_key(word):
    """Sort key in alef-bet order (final letters sort with their plain letter)."""
    letters = consonants(word)
    return ([ALEFBET.index(FINAL.get(ch, ch)) for ch in letters], word)


def story_tokens(story):
    """[(sentence number from 1, token)] of a story's sentences (not its title)."""
    return [(n, tok) for n, s in enumerate(story["sentences"], 1) for tok in tokens(s["he"])]


def shared_runs(stories, size):
    """[(story a, story b, run)] for token runs of `size` that occur in two stories."""
    seen, out = {}, []
    for story in stories:
        toks = [t for _, t in story_tokens(story)]
        runs = {tuple(toks[i:i + size]) for i in range(len(toks) - size + 1)}
        for run in sorted(runs):
            if run in seen and seen[run] != story["id"]:
                out.append((seen[run], story["id"], " ".join(run)))
            seen.setdefault(run, story["id"])
    return out


def contains(run, parts):
    """True when the token list `parts` occurs as a contiguous slice of `run`."""
    n = len(parts)
    return any(run[i:i + n] == parts for i in range(len(run) - n + 1))


def _skeleton(word):
    """Letters without the vowel letters vav and yod: two spellings of one word share it."""
    return consonants(word).replace("ו", "").replace("י", "")


def check(book):
    """The report: per-story numbers, totals, errors (must be empty) and warnings."""
    errors, warnings = [], []
    known = set(book.forms) | set(book.names)
    lemma_tokens = {t for lemma in book.lemmas for t in tokens(lemma)}

    def out_of_list(text, where, allowed=known):
        for tok in tokens(text):
            if tok not in allowed:
                errors.append("out of list: %s (%s)" % (tok, where))

    for key, form in book.forms.items():
        for lemma in form.lemmas:
            if lemma not in book.lemmas:
                errors.append("form %s: lemma %s not in lemmas.tsv" % (key, lemma))
        out_of_list(form.en, "gloss of %s" % key, known | lemma_tokens)
        if form.translit and not form.reason:
            errors.append("form %s: override without a reason" % key)
    for key, lemma in book.lemmas.items():
        out_of_list(lemma.en, "gloss of lemma %s" % key, known | lemma_tokens)
        if lemma.translit and not lemma.reason:
            errors.append("lemma %s: override without a reason" % key)
    for key, name in book.names.items():
        if name.name not in book.names:
            errors.append("name %s: base name %s has no row" % (key, name.name))
    for text in list(book.forms) + list(book.lemmas) + list(book.names):
        for problem in niqqud_problems(text):
            errors.append("niqqud: %s (%s)" % (problem, text))

    used_forms, used_lemmas, used_names = set(), set(), set()
    seen_lemmas, earlier_runs, glossed = set(), [], {}
    per_story, ids, titles_he, titles_en = [], set(), set(), set()
    for index, story in enumerate(book.stories):
        sid = story["id"]
        if sid in ids:
            errors.append("story id %s twice" % sid)
        ids.add(sid)
        if story["title_he"] in titles_he or story["title_en"] in titles_en:
            errors.append("%s: title used twice" % sid)
        titles_he.add(story["title_he"])
        titles_en.add(story["title_en"])
        texts = [("title", story["title_he"])] + [
            ("sentence %d" % n, s["he"]) for n, s in enumerate(story["sentences"], 1)]
        new, story_forms = [], set()
        for where, text in texts:
            for problem in niqqud_problems(text):
                errors.append("niqqud: %s (%s %s)" % (problem, sid, where))
            out_of_list(text, "%s %s" % (sid, where))
            for tok in tokens(text):
                story_forms.add(tok)
                if tok not in POINTLESS_OK and not is_pointed(tok):
                    errors.append("not pointed: %s (%s %s)" % (tok, sid, where))
                if tok in book.names:
                    used_names.add(book.names[tok].name)
                    continue
                if tok not in book.forms:
                    continue
                used_forms.add(tok)
                for lemma in book.forms[tok].lemmas:
                    used_lemmas.add(lemma)
                    if lemma not in seen_lemmas:
                        seen_lemmas.add(lemma)
                        new.append(lemma)
        lengths = [len(tokens(s["he"])) for s in story["sentences"]]
        count = sum(lengths)
        lo, hi = LIMITS["story_tokens"]
        if not lo <= count <= hi:
            errors.append("%s: %d tokens, limit %d-%d" % (sid, count, lo, hi))
        if lengths and max(lengths) > LIMITS["sentence_max"]:
            errors.append("%s: a sentence of %d tokens" % (sid, max(lengths)))
        average = count / len(lengths) if lengths else 0
        if average > LIMITS["sentence_avg"]:
            errors.append("%s: average sentence %.1f tokens" % (sid, average))
        cap = LIMITS["first_new"] if index == 0 else LIMITS["later_new"]
        if len(new) > cap:
            errors.append("%s: %d new lemmas, cap %d" % (sid, len(new), cap))
        for n, s in enumerate(story["sentences"], 1):
            if not s["en"].strip() or has_hebrew(s["en"]):
                errors.append("%s sentence %d: translation missing or not English" % (sid, n))
        gloss = story["glossary"]
        lo, hi = LIMITS["glossary"]
        if not lo <= len(gloss) <= hi:
            errors.append("%s: %d glossary entries, limit %d-%d" % (sid, len(gloss), lo, hi))
        sentence_runs = [tokens(s["he"]) for s in story["sentences"]]
        for entry in gloss:
            form = entry["form"]
            parts = tokens(form)
            if not parts or not any(contains(run, parts) for run in sentence_runs):
                errors.append("%s glossary: %s does not occur in the story" % (sid, form))
            if any(p not in book.forms for p in parts):
                errors.append("%s glossary: %s is not made of forms.tsv rows" % (sid, form))
            elif not any(l in new for p in parts for l in book.forms[p].lemmas
                         if l not in PREFIX_LEMMAS):
                warnings.append("%s glossary: %s brings no new lemma" % (sid, form))
            if any(contains(run, parts) for run in earlier_runs):
                errors.append("%s glossary: %s already occurs in an earlier story" % (sid, form))
            if form in glossed:
                errors.append("%s glossary: %s also glossed in %s" % (sid, form, glossed[form]))
            glossed[form] = sid
            if not entry["en"].strip():
                errors.append("%s glossary: %s has no English" % (sid, form))
        questions = story["questions"]
        lo, hi = LIMITS["questions"]
        if not lo <= len(questions) <= hi:
            errors.append("%s: %d questions, limit %d-%d" % (sid, len(questions), lo, hi))
        for q in questions:
            if not q["q"].strip() or not q["a"].strip():
                errors.append("%s: a question or answer is empty" % sid)
            if not 0 <= q.get("sentence_index", -1) < len(story["sentences"]):
                errors.append("%s: question %r points outside the story" % (sid, q["q"]))
        earlier_runs += sentence_runs
        per_story.append({
            "id": sid, "title_en": story["title_en"], "tokens": count,
            "sentences": len(lengths), "max_sentence": max(lengths) if lengths else 0,
            "average_sentence": round(average, 2), "new_lemmas": len(new), "new_lemma_cap": cap,
            "new_lemma_list": new, "glossary": len(gloss), "questions": len(questions),
        })

    for run in shared_runs(book.stories, LIMITS["shared_run"]):
        errors.append("stories %s and %s share the run: %s" % run)
    for key in sorted(set(book.forms) - used_forms):
        errors.append("forms.tsv row not used in any story: %s" % key)
    for key in sorted(set(book.lemmas) - used_lemmas):
        errors.append("lemma never used: %s" % key)
    unused_names = {n.name for n in book.names.values()} - used_names
    for key in sorted(unused_names):
        errors.append("name never used: %s" % key)
    lo, hi = LIMITS["lemmas"]
    if not lo <= len(used_lemmas) <= hi:
        errors.append("%d lemmas, limit %d-%d" % (len(used_lemmas), lo, hi))
    if len(used_names) > LIMITS["names"]:
        errors.append("%d names, limit %d" % (len(used_names), LIMITS["names"]))
    groups = {}
    for key, form in book.forms.items():
        groups.setdefault((form.lemmas, form.en, _skeleton(key)), []).append(key)
    for (lemmas, _, _), group in groups.items():
        if len(group) > 1:
            errors.append("two spellings of one word (%s): %s" % (
                " + ".join(lemmas), " / ".join(sorted(group))))
    homographs = {}
    for key in used_forms:
        homographs.setdefault(consonants(key), set()).add(key)
    homograph_list = sorted(" / ".join(sorted(v)) for v in homographs.values() if len(v) > 1)

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "limits": LIMITS,
        "stories": per_story,
        "totals": {
            "stories": len(book.stories),
            "tokens": sum(s["tokens"] for s in per_story),
            "lemmas": len(used_lemmas),
            "forms": len(used_forms),
            "names": len(used_names),
            "out_of_list": sum(1 for e in errors if e.startswith("out of list")),
            "shared_runs": sum(1 for e in errors if e.startswith("stories ")),
        },
        "homographs_unpointed": homograph_list,
    }


def word_list(book):
    """Lemmas used in the stories, in alef-bet order."""
    used = {l for f in book.forms.values() for l in f.lemmas}
    return sorted((l for l in book.lemmas if l in used), key=alefbet_key)


def hspell_flags(words):
    """Words that hspell does not know, from their unpointed letters; None without hspell.
    hspell reads ISO-8859-8, so the words go through that encoding. Warnings only."""
    if not shutil.which("hspell"):
        return None
    unpointed = sorted({consonants(w) for w in words if consonants(w)})
    data = "\n".join(unpointed).encode("iso-8859-8")
    result = subprocess.run(["hspell"], input=data, capture_output=True, check=False)
    flagged = result.stdout.decode("iso-8859-8").split()
    letters = set(unpointed)
    return sorted({w for w in flagged if w in letters})
