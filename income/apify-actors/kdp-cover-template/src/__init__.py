"""KDP Cover Template & Spine Width Calculator (an Apify Actor).

In the repository the shared code is imported from income/apify-actors/common and
income/puzzle-books; in the Docker image tools/vendor.py has copied both here.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.abspath(os.path.join(_HERE, "..", ".."))
if os.path.isfile(os.path.join(_REPO, "tools", "__init__.py")):
    sys.path.insert(0, _REPO)  # the repository: always the source, never a stale copy
else:
    sys.path.insert(0, _HERE)  # the Actor image: the vendored copies beside this file
