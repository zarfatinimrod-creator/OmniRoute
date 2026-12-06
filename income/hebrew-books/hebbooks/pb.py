"""Read-only access to the sibling puzzle-books project (KDP sizes, costs, cover geometry,
PDF checks). Its folder is income/puzzle-books next to this one, or $HEBBOOKS_PUZZLEBOOKS.
Nothing here edits that project; tests/test_pb_pins.py pins the values this code relies on.
"""
import os
import sys

from . import data

PB_DIR = os.environ.get("HEBBOOKS_PUZZLEBOOKS") or os.path.join(os.path.dirname(data.CODE),
                                                                 "puzzle-books")
if PB_DIR not in sys.path:
    sys.path.insert(0, PB_DIR)

from puzzlebooks import kdp, pdf_cover, pdfcheck  # noqa: E402

__all__ = ["kdp", "pdf_cover", "pdfcheck", "PB_DIR"]
