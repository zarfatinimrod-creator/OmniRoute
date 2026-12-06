"""The uniqueness registry: one JSON file in the output folder that remembers a
fingerprint of every puzzle of every book built there. A build is refused when
one of its puzzles already belongs to another book, so two books can never share
a puzzle by accident. Rebuilding a book replaces its own entries.
"""
import json
import os


class DuplicateError(Exception):
    pass


def load(path):
    if not os.path.exists(path):
        return {"version": 1, "books": {}}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def check(registry, slug, hashes):
    """Raise DuplicateError if `hashes` repeat inside the book or in another book."""
    if len(set(hashes)) != len(hashes):
        raise DuplicateError("book %s repeats one of its own puzzles" % slug)
    mine = set(hashes)
    for other, theirs in registry["books"].items():
        if other == slug:
            continue
        shared = mine & set(theirs)
        if shared:
            raise DuplicateError(
                "book %s shares %d puzzle(s) with %s, already built here" % (slug, len(shared), other)
            )


def record(path, slug, hashes):
    """Check, then store the book's fingerprints. Returns the number stored."""
    registry = load(path)
    check(registry, slug, hashes)
    registry["books"][slug] = sorted(hashes)
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(registry, handle, indent=1, sort_keys=True)
        handle.write("\n")
    return len(hashes)
