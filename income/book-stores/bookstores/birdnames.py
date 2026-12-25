"""Compare the bird names printed in Birdwatcher's Word Search with the American
Ornithological Society's checklist, before a listing repeats the claim that they are
the AOS names.

The checklist is not shipped here. Download it as CSV from
checklist.americanornithology.org ("Checklist CSV Export") and pass the file:

    python3 build.py --bird-names CHECKLIST.csv --pb PAPERBACKS

The CSV needs the columns rank and common_name; status_accidental, status_extinct and
status_hawaiian are used when present. Standard library only; no network.
"""
import csv
import json
import os

FLAGS = (("status_accidental", "accidental visitor"), ("status_extinct", "extinct"),
         ("status_hawaiian", "Hawaii only"))


def printed_names(puzzles_json):
    with open(puzzles_json, encoding="utf-8") as handle:
        data = json.load(handle)
    return sorted({name for puzzle in data["puzzles"] for name in puzzle["names"]})


def checklist(csv_path):
    with open(csv_path, encoding="utf-8-sig", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r.get("rank", "species") == "species"]
    if not rows or "common_name" not in rows[0]:
        raise ValueError("%s has no species rows with a common_name column" % csv_path)
    return {r["common_name"].strip(): r for r in rows}


def compare(names, official):
    """Problems as (name, reason); empty when every name is a species name on the
    checklist and none is flagged accidental, extinct or Hawaii-only."""
    problems = []
    for name in names:
        row = official.get(name)
        if row is None:
            problems.append((name, "not on the checklist"))
            continue
        for flag, label in FLAGS:
            if (row.get(flag) or "").strip():
                problems.append((name, label))
    return problems


def main(csv_path, pb_dir):
    names = printed_names(os.path.join(pb_dir, "birdwatcher", "puzzles.json"))
    problems = compare(names, checklist(csv_path))
    for name, reason in problems:
        print("PROBLEM  %s: %s" % (name, reason))
    print("%d printed names checked against %s, %d problems" % (
        len(names), os.path.basename(csv_path), len(problems)))
    if problems:
        print("Do not call the names the current AOS names; say which checklist was used.")
    return not problems
