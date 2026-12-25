"""Run both Actors on sample inputs and write what a customer gets, plus page
previews and CPU measurements, to a folder outside the repository.

    python3 tools/make_samples.py --out DIR        (or set APIFY_SAMPLES_OUT)
    python3 tools/make_samples.py --out DIR --only cover

The interior sample runs on one worker, like the Actor at its default 4 GB (one
core), so the CPU time it reports is what one run costs. Previews need pdftoppm
(poppler-utils); it is used here only, never shipped in an Actor.
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from tools import ACTORS_DIR, outside_repo  # noqa: E402
from tools import sample_data as sd  # noqa: E402

COVER_BOOKS = [
    {"label": "Sample 6x9 paperback", "trim": "6x9", "pages": 120, "paper": "white",
     "binding": "paperback", "listPriceUsd": 9.99},
    {"label": "Sample 8.5x11 cream paperback", "trim": "8.5x11", "pages": 164, "paper": "cream",
     "binding": "paperback"},
    {"label": "Sample 6x9 hardcover", "trim": "6x9", "pages": 200, "paper": "white",
     "binding": "hardcover", "listPriceUsd": 24.99},
]
INTERIOR_INPUT = {
    "title": "Puzzle Book", "subtitle": "Sudoku, word search and picture puzzles",
    "author": "Your Name", "year": 2026, "trim": "6x9", "binding": "paperback",
    "paper": "white", "seed": "sample-2026-12-06",
    "sudoku": {"count": 40, "minLevel": 1, "maxLevel": 5},
    "wordSearches": sd.word_searches(20), "nonograms": sd.nonograms(),
}


def actor_modules(folder, name):
    import importlib
    import importlib.util

    src = os.path.join(ACTORS_DIR, folder, "src")
    spec = importlib.util.spec_from_file_location(name, os.path.join(src, "__init__.py"),
                                                  submodule_search_locations=[src])
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    spec.loader.exec_module(package)
    return importlib.import_module(name + ".core"), importlib.import_module(name + ".main")


def save_store(actor, folder):
    os.makedirs(folder, exist_ok=True)
    for key, value in actor.store.items():
        name = key if isinstance(value, (bytes, bytearray)) else key + ".json"
        mode = "wb" if isinstance(value, (bytes, bytearray)) else "w"
        with open(os.path.join(folder, name), mode, **({} if "b" in mode else
                                                     {"encoding": "utf-8"})) as handle:
            if "b" in mode:
                handle.write(value)
            else:
                json.dump(value, handle, indent=1, ensure_ascii=False)
                handle.write("\n")
    with open(os.path.join(folder, "dataset.json"), "w", encoding="utf-8") as handle:
        json.dump(actor.dataset, handle, indent=1, ensure_ascii=False)
        handle.write("\n")


def previews(pdf, folder, pages, dpi=60, prefix="page"):
    """PNG previews of `pages` (1-based) of `pdf`, if pdftoppm is installed."""
    if not shutil.which("pdftoppm"):
        return []
    os.makedirs(folder, exist_ok=True)
    out = []
    for page in pages:
        base = os.path.join(folder, "%s-%03d" % (prefix, page))
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-f", str(page),
                        "-l", str(page), pdf, base], check=True)
        out.append(base + ".png")
    return out


def contact_sheet(pdf, path, pages, columns=8, dpi=30):
    """All `pages` of `pdf` side by side in one PNG."""
    if not shutil.which("pdftoppm"):
        return None
    from PIL import Image

    work = path + ".parts"
    files = previews(pdf, work, range(1, pages + 1), dpi, "p")
    images = [Image.open(f) for f in files]
    w, h = images[0].size
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * (w + 8) + 8, rows * (h + 8) + 8), (110, 110, 110))
    for i, image in enumerate(images):
        sheet.paste(image, (8 + (i % columns) * (w + 8), 8 + (i // columns) * (h + 8)))
    sheet.save(path)
    shutil.rmtree(work)
    return path


def make_cover(out):
    from common.fake_actor import FakeActor

    core, main = actor_modules("kdp-cover-template", "kdp_cover_template_src")
    folder = os.path.join(out, "kdp-cover-template", "samples")
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    actor = FakeActor({"books": COVER_BOOKS, "marketplaces": ["US", "UK", "DE"]},
                      core.PRICES_USD)
    asyncio.run(main.run(actor))
    save_store(actor, folder)
    # CPU per template, measured on the core function the Actor calls
    timing = []
    opts = core.options({"books": COVER_BOOKS})
    work = os.path.join(folder, ".timing")
    os.makedirs(work, exist_ok=True)
    for index, book in enumerate(COVER_BOOKS, 1):
        row = core.book_row(index, book, opts)
        start = time.process_time()
        core.make_files(row, work, 300)
        timing.append({"book": book["label"], "cpuSeconds": round(time.process_time() - start, 3)})
    shutil.rmtree(work)
    with open(os.path.join(folder, "timing.json"), "w", encoding="utf-8") as handle:
        json.dump(timing, handle, indent=1)
        handle.write("\n")
    for row in actor.dataset:
        png = os.path.join(folder, row["templatePngKey"])
        small = os.path.join(folder, "preview-" + row["templatePngKey"])
        from PIL import Image

        with Image.open(png) as image:
            base = Image.new("RGBA", image.size, (255, 255, 255, 255))
            base.alpha_composite(image)
            base.thumbnail((1400, 1400))
            base.convert("RGB").save(small)
    print("cover samples: %d templates, CPU %s s" % (len(actor.dataset),
                                                    [t["cpuSeconds"] for t in timing]))
    return actor, timing


def make_interior(out):
    from common.fake_actor import FakeActor

    os.environ["ACTOR_MEMORY_MBYTES"] = "4096"  # one worker, like the Actor's default
    core, main = actor_modules("puzzle-book-interior", "puzzle_book_interior_src")
    folder = os.path.join(out, "puzzle-book-interior", "samples")
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    actor = FakeActor(INTERIOR_INPUT, core.PRICES_USD)
    wall, cpu = time.time(), time.process_time()
    asyncio.run(main.run(actor))
    wall, cpu = time.time() - wall, time.process_time() - cpu
    if actor.failed:
        raise SystemExit("interior sample failed: " + actor.failed)
    save_store(actor, folder)
    with open(os.path.join(folder, "input.json"), "w", encoding="utf-8") as handle:
        json.dump(INTERIOR_INPUT, handle, indent=1)
        handle.write("\n")
    output = actor.store["OUTPUT"]
    pdf = os.path.join(folder, "interior.pdf")
    rows = actor.dataset
    pick = sorted({1, 2, 3, output["solutionsStartPage"]}
                  | {r["page"] for r in rows if r["number"] in (1, 24, 40, 41, 55, 60, 61, 66)}
                  | {r["solutionPage"] for r in rows if r["number"] in (1, 24, 40, 41, 55, 60, 66)})
    previews(pdf, os.path.join(folder, "previews"), pick, dpi=80)
    contact_sheet(pdf, os.path.join(folder, "previews", "all-pages.png"), output["pages"])
    timing = {"pages": output["pages"], "puzzles": len(rows), "cpuSeconds": round(cpu, 1),
              "wallSeconds": round(wall, 1), "workers": 1,
              "cpuSecondsPerPuzzle": round(cpu / len(rows), 3)}
    with open(os.path.join(folder, "timing.json"), "w", encoding="utf-8") as handle:
        json.dump(timing, handle, indent=1)
        handle.write("\n")
    print("interior sample: %d pages, %d puzzles, %.1f s CPU" % (output["pages"], len(rows), cpu))
    return actor, timing


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=os.environ.get("APIFY_SAMPLES_OUT"),
                        help="output folder, outside the repository")
    parser.add_argument("--only", choices=("cover", "interior"))
    args = parser.parse_args(argv)
    if not args.out:
        parser.error("give --out DIR or set APIFY_SAMPLES_OUT")
    try:
        out = outside_repo(args.out)
    except ValueError as error:
        parser.error(str(error))
    sys.path.insert(0, ACTORS_DIR)
    import common  # noqa: F401  (puts puzzlebooks on the path)

    if args.only in (None, "cover"):
        make_cover(out)
    if args.only in (None, "interior"):
        make_interior(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
