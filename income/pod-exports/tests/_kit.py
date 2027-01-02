"""Shared set-up for the tests: the kit folder on sys.path and design-catalog importable."""
import os
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIT not in sys.path:
    sys.path.insert(0, KIT)

import podexports  # noqa: E402

podexports.use_catalog()
