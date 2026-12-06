#!/usr/bin/env python3
"""Build the Alef Bet Steps fonts, specimen, worksheets, covers, listing and zip.

    python3 build.py --out DIR        (or set TRACING_FONT_OUT=DIR)

There is no default output folder, and a folder inside the repository is refused.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tracingfont.layout import LayoutError  # noqa: E402
from tracingfont.pipeline import BuildError, build  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--out", default=os.environ.get("TRACING_FONT_OUT"),
                    help="output folder (outside the repository)")
    ap.add_argument("--fonts-only", action="store_true", help="build the six fonts only")
    args = ap.parse_args(argv)
    try:
        result = build(args.out, documents=not args.fonts_only)
    except (BuildError, LayoutError) as e:
        print("build failed: %s" % e, file=sys.stderr)
        return 2
    print("built %d fonts into %s" % (len(result["fonts"]), result["out"]))
    if "zip" in result:
        print("zip: %s" % result["zip"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
