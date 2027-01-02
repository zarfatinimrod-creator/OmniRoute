"""Build the 3D-print products (spec section 5).

    python3 build.py --out DIR [--only P1,P5] [--shop-name NAME] [--jobs N]

DIR may also come from the environment variable PRINT3D_OUT. There is no default folder, and a
folder inside this repository is refused: finished products never go into the repo.
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def repo_root():
    try:
        top = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        top = ""
    return os.path.realpath(top or os.path.join(HERE, "..", ".."))


def check_out_dir(out):
    """Absolute real path of the output folder; SystemExit if missing or inside the repo."""
    if not out:
        raise SystemExit("no output folder: pass --out DIR or set PRINT3D_OUT")
    real = os.path.realpath(os.path.abspath(out))
    for guard in {repo_root(), os.path.realpath(HERE)}:
        if real == guard or real.startswith(guard + os.sep):
            raise SystemExit("refusing an output folder inside the repository: %s" % out)
    return real


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.environ.get("PRINT3D_OUT"),
                    help="output folder (outside the repository); or env PRINT3D_OUT")
    ap.add_argument("--only", default="", help="comma-separated product ids, e.g. P1,P5")
    ap.add_argument("--shop-name", default=None, help="shop name for the licence and links")
    ap.add_argument("--jobs", type=int, default=1, help="products built in parallel")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    out = check_out_dir(args.out)
    os.makedirs(out, exist_ok=True)
    from print3d import pipeline
    only = [s.strip() for s in args.only.split(",") if s.strip()]
    t = time.time()
    invs = pipeline.build(out, only=only, shop=args.shop_name, jobs=max(1, args.jobs))
    print("built %d products in %.0f s into %s" % (len(invs), time.time() - t, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
