#!/usr/bin/env python3
"""Compare books/birds.json with an official checklist file.

The checklist is not shipped with this project. Download the species list of the
American Ornithological Society's Check-list of North and Middle American Birds
as CSV (checklist.americanornithology.org, "Download checklist") and pass its
path. The script needs a column named common_name; it uses the columns rank,
status_accidental, status_extinct and status_hawaiian when they are there.

    python3 tools/verify_birds.py /path/to/checklist.csv

Exit code 0 when every name in birds.json is a current species name.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from puzzlebooks import wordsearch  # noqa: E402


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[1], encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r.get("rank", "species") == "species"]
    official = {r["common_name"].strip(): r for r in rows}
    with open(os.path.join(HERE, "..", "books", "birds.json"), encoding="utf-8") as handle:
        book = json.load(handle)
    bad = 0
    seen = {}
    total = 0
    for habitat in book["habitats"]:
        for name in habitat["birds"]:
            total += 1
            hidden = wordsearch.hidden_form(name)
            if hidden in seen:
                print("DUPLICATE  %s (%s and %s)" % (name, seen[hidden], habitat["id"]))
                bad += 1
            seen[hidden] = habitat["id"]
            row = official.get(name)
            if row is None:
                print("NOT FOUND  %s (%s)" % (name, habitat["id"]))
                bad += 1
                continue
            for flag, label in (
                ("status_accidental", "accidental visitor"),
                ("status_extinct", "extinct"),
                ("status_hawaiian", "Hawaii only"),
            ):
                if row.get(flag):
                    print("FLAGGED    %s: %s" % (name, label))
                    bad += 1
    print("%d names checked, %d problems" % (total, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
