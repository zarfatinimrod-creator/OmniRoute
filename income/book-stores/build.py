#!/usr/bin/env python3
"""Prepare the finished puzzle books for more stores beside Amazon KDP.

    python3 build.py --pb PAPERBACKS --out OUT --author "PEN NAME"
    python3 build.py --pb PAPERBACKS --pb2 BATCH2 --out OUT --author "PEN NAME" --wave 2 [--garden-named]
    python3 build.py --verify OUT [--pkg GENERATOR_DIR]
    python3 build.py --bird-names AOS_CHECKLIST.csv --pb PAPERBACKS

PAPERBACKS is the folder the KDP paperbacks were built into (read only). OUT must be
outside this repository. --author must be the paperbacks' author exactly.
--seller-country (or BOOKSTORES_SELLER_COUNTRY) names the seller's country in the
store rules that depend on it; it is never stored in this folder. --owner-notes PATH
(a file outside this repository) adds the owner's own notes as gate 0 of the handover.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bookstores import birdnames, run, verify  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pb", help="folder of the wave-1 paperbacks (read only)")
    parser.add_argument("--pb2", help="folder of the wave-2 paperbacks (read only)")
    parser.add_argument("--out", help="output folder, outside the repository")
    parser.add_argument("--author", default="", help="pen name, exactly as on the paperbacks")
    parser.add_argument("--wave", type=int, default=1, choices=(1, 2),
                        help="2 adds Book 2, Garden Nonograms (with --garden-named) and the bundle")
    parser.add_argument("--garden-named", action="store_true",
                        help="Garden Nonograms passed the owner's naming check of its solutions")
    parser.add_argument("--pkg", default=None, help="puzzle-book generator folder (default ../puzzle-books)")
    parser.add_argument("--font-dir", default=None, help="folder with the Liberation fonts")
    parser.add_argument("--seller-country", default=os.environ.get("BOOKSTORES_SELLER_COUNTRY", ""),
                        help="the seller's country, for store rules that depend on it "
                             "(default: $BOOKSTORES_SELLER_COUNTRY, else general wording)")
    parser.add_argument("--owner-notes", default=None, metavar="PATH",
                        help="file outside this repository with the owner's own notes, one per "
                             "line, shown as gate 0 of the handover (left out without it)")
    parser.add_argument("--verify", metavar="OUT", help="check a finished OUT folder and print PASS/FAIL")
    parser.add_argument("--bird-names", metavar="CSV",
                        help="compare the printed bird names with the AOS checklist CSV (needs --pb)")
    args = parser.parse_args(argv)
    if args.bird_names:
        if not args.pb:
            parser.error("--bird-names needs --pb")
        return 0 if birdnames.main(args.bird_names, args.pb) else 1
    if args.verify:
        return 0 if verify.main(args.verify, pkg_dir=args.pkg, font_dir=args.font_dir,
                                author=args.author) else 1
    if not args.out or not args.pb or not args.author:
        parser.error("--pb, --out and --author are required to build")
    run.build(args)
    return 0 if verify.main(args.out, pkg_dir=args.pkg, font_dir=args.font_dir, author=args.author) else 1


if __name__ == "__main__":
    sys.exit(main())
