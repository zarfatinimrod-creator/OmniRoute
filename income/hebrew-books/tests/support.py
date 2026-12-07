"""Shared test setup: puts the code folder on sys.path and finds the optional data folder.

Tests that need the pinned downloads (fonts, morphhb, Strong's) run only when HEBBOOKS_DATA
names a folder that already holds them; they never download anything.
"""
import os
import sys
import unittest

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)

DATA_DIR = os.environ.get("HEBBOOKS_DATA")


def data_paths():
    """{name: path} of the pinned files, or skip the test when they are not on disk."""
    from hebbooks import data
    if not DATA_DIR:
        raise unittest.SkipTest("HEBBOOKS_DATA is not set; data-backed test skipped")
    try:
        return data.ensure(DATA_DIR, fetch=False)
    except data.DataError as error:
        raise unittest.SkipTest("pinned data not available: %s" % error)


def fonts():
    from hebbooks import hebtext
    data_paths()
    return hebtext.Fonts(DATA_DIR)
