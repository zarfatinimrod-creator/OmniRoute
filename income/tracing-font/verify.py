#!/usr/bin/env python3
"""Run the acceptance checks (spec section 5, item 3a-3o) on a finished build.

    python3 verify.py --out DIR [--only 3a,3e]

Writes DIR/verify-report.txt and exits 1 if any check fails.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tracingfont.checks import run  # noqa: E402
from tracingfont.pipeline import BuildError, check_out_dir  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--out", default=os.environ.get("TRACING_FONT_OUT"), help="the build folder")
    ap.add_argument("--only", help="comma-separated check keys, e.g. 3a,3e")
    args = ap.parse_args(argv)
    try:
        out = check_out_dir(args.out)
    except BuildError as e:
        print("verify failed: %s" % e, file=sys.stderr)
        return 2
    only = set(args.only.split(",")) if args.only else None
    results = run(out, only)
    lines = ["%s %s  %s" % ("PASS" if ok else "FAIL", key, detail) for key, ok, detail in results]
    failed = sum(1 for _, ok, _ in results if not ok)
    lines.append("")
    lines.append("%d checks, %d passed, %d failed" % (len(results), len(results) - failed, failed))
    text = "\n".join(lines) + "\n"
    if not only:
        with open(os.path.join(out, "verify-report.txt"), "w", encoding="utf-8") as f:
            f.write(text)
    sys.stdout.write(text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
