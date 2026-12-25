#!/usr/bin/env python3
"""Turn a filled-in WhatsApp order form (text pasted or forwarded from a phone) into order.json.

    python3 intake.py --text form.txt --out order.json      (or pipe the text on stdin)
    python3 intake.py --form                                 print the blank form to send a client

Prints what it understood, every guess it made (check those) and what is missing.
Exit 0: ready to render. Exit 3: something is missing or invalid (order.json is still written).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from invite import intake  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", help="file with the filled-in form (default: stdin)")
    ap.add_argument("--out", help="where to write order.json")
    ap.add_argument("--form", action="store_true", help="print the blank order form and exit")
    args = ap.parse_args(argv)
    if args.form:
        sys.stdout.write(intake.form_text())
        return 0
    if not args.out:
        ap.error("--out is required unless --form is given")
    text = open(args.text, encoding="utf-8").read() if args.text else sys.stdin.read()
    order, warnings, missing = intake.parse(text)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(order, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps(order, ensure_ascii=False, indent=2))
    for w in warnings:
        print(f"check: {w}")
    for m in missing:
        print(f"missing: {m}")
    print("READY TO RENDER" if not missing else "NOT READY - ask the client for the missing details")
    return 0 if not missing else 3


if __name__ == "__main__":
    sys.exit(main())
