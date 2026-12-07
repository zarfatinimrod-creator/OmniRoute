"""Code shared by the Apify Actors in this folder.

The puzzle and KDP logic is not here: it lives in income/puzzle-books/puzzlebooks
and is imported, never copied by hand. In the repository that package is found
next door; in an Actor's Docker image tools/vendor.py has copied it beside this one.
"""
import importlib.util
import os
import sys

if importlib.util.find_spec("puzzlebooks") is None:
    _SOURCE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "puzzle-books"))
    if os.path.isdir(os.path.join(_SOURCE, "puzzlebooks")):
        sys.path.insert(0, _SOURCE)
