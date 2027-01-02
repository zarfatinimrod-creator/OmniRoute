"""Copy what an Actor needs into its src/ folder, so its Docker image is complete:
the puzzlebooks modules it imports (followed import by import), the shared common/
package, the five Liberation fonts and their OFL licence. Writes VENDORED.json with
the sha256 of every copied file; tests/test_vendor.py checks the copies against the
sources.

    python3 tools/vendor.py                     # into each Actor's src/ (gitignored)
    python3 tools/vendor.py --dest-root DIR     # a deployable copy of each Actor in DIR

The copies are build products: edit the sources, never the copies. A source that git
does not hold as committed is listed in VENDORED.json ("uncommittedSources") and printed
as a warning: a "Git repository" build on Apify sees only committed files.
"""
import argparse
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import ACTORS, ACTORS_DIR, outside_repo  # noqa: E402

INCOME = os.path.dirname(ACTORS_DIR)
PUZZLEBOOKS = os.path.join(INCOME, "puzzle-books", "puzzlebooks")
COMMON = os.path.join(ACTORS_DIR, "common")
FONT_FILES = ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf",
              "LiberationSerif-Italic.ttf", "LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf")
FONT_DIRS = ("/usr/share/fonts/truetype/liberation2", "/usr/share/fonts/truetype/liberation",
             "/usr/share/fonts")
LICENCE_FILES = ("/usr/share/doc/fonts-liberation2/copyright",
                 "/usr/share/doc/fonts-liberation/copyright")
DATA_FILES = {"wordsearch": ["blocklist.rot13.txt"]}  # files a module reads beside itself
VENDORED = ("puzzlebooks", "common", "fonts", "VENDORED.json")


def imports_of(path, package=None):
    """Module names a file imports: from puzzlebooks (absolute) or, when `package` is
    given, from its own package (relative)."""
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), path)
    names = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level == 0 and node.module and node.module.split(".")[0] == "puzzlebooks":
            parts = node.module.split(".")
            names.update([parts[1]] if len(parts) > 1 else [a.name for a in node.names])
        elif node.level == 1 and package:
            names.update([node.module] if node.module else [a.name for a in node.names])
    return names


def puzzlebooks_closure(actor_dir):
    """Every puzzlebooks module the Actor's own code and common/ need, imports followed."""
    sources = [os.path.join(actor_dir, "src", f) for f in os.listdir(os.path.join(actor_dir, "src"))
               if f.endswith(".py")]
    sources += [os.path.join(COMMON, f) for f in os.listdir(COMMON) if f.endswith(".py")]
    todo = set()
    for path in sources:
        todo |= imports_of(path)
    done = set()
    while todo:
        name = todo.pop()
        path = os.path.join(PUZZLEBOOKS, name + ".py")
        if name in done or not os.path.isfile(path):
            continue
        done.add(name)
        todo |= imports_of(path, package="puzzlebooks") - done
    return sorted(done)


def find_file(name, folders):
    for folder in folders:
        for root, _, files in os.walk(folder) if os.path.isdir(folder) else ():
            if name in files:
                return os.path.join(root, name)
    raise FileNotFoundError("%s not found (install fonts-liberation2)" % name)


def ofl_text():
    """The OFL 1.1 text and the copyright lines from the Debian copyright file."""
    path = next((p for p in LICENCE_FILES if os.path.isfile(p)), None)
    if path is None:
        raise FileNotFoundError("the Liberation fonts copyright file is missing")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    start = text.index("Copyright:")
    head = text[start:text.index("License:", start)]
    body = text[text.index("License: SIL-OFL-1.1"):]
    body = body.split("\n\n")[0]
    lines = [line[1:] if line.startswith(" ") else line for line in body.splitlines()[1:]]
    lines = ["" if line == "." else line for line in lines]
    return ("Liberation Fonts 2.1 (Liberation Serif, Liberation Sans)\n\n%s\nLicensed under the "
            "SIL Open Font License, Version 1.1:\n\n%s\n" % (head.strip() + "\n", "\n".join(lines)))


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def uncommitted(sources):
    """The labels of `sources` ({label: path}) that git does not hold as committed:
    modified, added or untracked. [] when git or the repository is not there."""
    def git(*args):
        return subprocess.run(["git", "-C", ACTORS_DIR] + list(args), capture_output=True,
                              text=True, check=True, timeout=60).stdout
    try:
        top = git("rev-parse", "--show-toplevel").strip()
        listed = git("status", "--porcelain", "-z", "--untracked-files=all", "--",
                     *sources.values()).split("\0")
    except (OSError, subprocess.SubprocessError):
        return []
    dirty = {os.path.realpath(os.path.join(top, entry[3:])) for entry in listed if entry[3:]}
    return sorted(label for label, path in sources.items() if os.path.realpath(path) in dirty)


def vendor_into(actor, src):
    """Copy the vendored files into `src` (an Actor's src folder). Returns the record."""
    actor_dir = os.path.join(ACTORS_DIR, actor)
    for name in VENDORED:
        path = os.path.join(src, name)
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.isfile(path):
            os.remove(path)
    files = []  # (source label, source path, target path relative to src)
    modules = ["__init__"] + puzzlebooks_closure(actor_dir)
    for name in modules:
        files.append(("puzzle-books/puzzlebooks/%s.py" % name,
                      os.path.join(PUZZLEBOOKS, name + ".py"), "puzzlebooks/%s.py" % name))
        for data in DATA_FILES.get(name, []):
            files.append(("puzzle-books/puzzlebooks/" + data, os.path.join(PUZZLEBOOKS, data),
                          "puzzlebooks/" + data))
    for name in sorted(os.listdir(COMMON)):
        if name.endswith(".py"):
            files.append(("apify-actors/common/" + name, os.path.join(COMMON, name),
                          "common/" + name))
    for name in FONT_FILES:
        files.append(("system font " + name, find_file(name, FONT_DIRS), "fonts/" + name))
    record = {"actor": actor, "files": [], "uncommittedSources": uncommitted(
        {label: source for label, source, _ in files if not label.startswith("system font")})}
    for label, source, target in files:
        path = os.path.join(src, target)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copyfile(source, path)
        record["files"].append({"path": target, "source": label, "sha256": sha256(path)})
    licence = os.path.join(src, "fonts", "OFL.txt")
    with open(licence, "w", encoding="utf-8") as handle:
        handle.write(ofl_text())
    record["files"].append({"path": "fonts/OFL.txt", "source": "Debian fonts-liberation2 "
                            "copyright file", "sha256": sha256(licence)})
    with open(os.path.join(src, "VENDORED.json"), "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=1)
        handle.write("\n")
    return record


def copy_actor(actor, dest_root):
    """A deployable copy of the Actor's folder in dest_root (no caches)."""
    target = os.path.join(dest_root, actor)
    if os.path.isdir(target):
        shutil.rmtree(target)
    shutil.copytree(os.path.join(ACTORS_DIR, actor), target,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", *VENDORED))
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--actor", action="append", choices=ACTORS,
                        help="only this Actor (repeatable); default both")
    parser.add_argument("--dest-root", help="write a deployable copy of each Actor here "
                        "(must be outside the repository) instead of into the Actor folders")
    args = parser.parse_args(argv)
    for actor in args.actor or ACTORS:
        if args.dest_root:
            folder = copy_actor(actor, outside_repo(args.dest_root))
        else:
            folder = os.path.join(ACTORS_DIR, actor)
        record = vendor_into(actor, os.path.join(folder, "src"))
        print("%s: %d files vendored into %s" % (actor, len(record["files"]),
                                                  os.path.join(folder, "src")))
        if record["uncommittedSources"]:
            print("  warning: %d sources are not committed as they are, so a Git-repository "
                  "build cannot see them; commit them first, or deploy this copy with "
                  "apify push: %s" % (len(record["uncommittedSources"]),
                                      ", ".join(record["uncommittedSources"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
