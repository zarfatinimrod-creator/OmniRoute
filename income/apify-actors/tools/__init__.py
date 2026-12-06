"""Build and sample tools for the Actors. Nothing here writes inside the repository
except tools/vendor.py, whose copies are git-ignored build products."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ACTORS_DIR = os.path.dirname(HERE)
ACTORS = ("kdp-cover-template", "puzzle-book-interior")


def repo_root(start=ACTORS_DIR):
    """The nearest folder above `start` that holds a .git entry, else `start`'s parent
    two levels up (income/apify-actors -> the repository)."""
    path = os.path.realpath(start)
    while True:
        if os.path.exists(os.path.join(path, ".git")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return os.path.realpath(os.path.join(start, "..", ".."))
        path = parent


def outside_repo(path):
    """`path` made absolute; raises ValueError when it lies inside the repository."""
    real = os.path.realpath(path)
    root = repo_root()
    if real == root or real.startswith(root + os.sep):
        raise ValueError("refusing to write inside the repository: %s" % path)
    return real
