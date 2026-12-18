"""Easy Hebrew Stories: build and check a graded Hebrew reader as a Kindle EPUB.

The story texts are the product and never live in this folder: every command takes the
source folder, the output folder and the font cache as arguments (or environment variables).
"""
import os

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TITLE = "Easy Hebrew Stories for Beginners (Level A1)"
# One string for the KDP subtitle field, the cover and the title page: KDP asks that the
# cover's title, subtitle, author and series match the listing, and a subtitle is permanent.
SUBTITLE = "12 Short Stories with Vowel Points, Glossaries, Questions and Translations"
SERIES = "Easy Hebrew Stories"
VOLUME = 1
PLACEHOLDER_AUTHOR = "Pen Name"


def is_placeholder_author(name):
    """True for an empty author or the placeholder: such a build must not be uploaded."""
    return not (name or "").strip() or name.strip().lower() == PLACEHOLDER_AUTHOR.lower()


class PathError(ValueError):
    pass


def repo_root(start=CODE):
    """The git checkout that holds this code (the folder with .git), or None."""
    path = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(path, ".git")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent


def outside_repo(path, what):
    """Return the absolute path, or raise when it lies inside this repository."""
    if not path:
        raise PathError("no %s folder given" % what)
    path = os.path.abspath(path)
    for root in filter(None, {CODE, repo_root()}):
        if path == root or path.startswith(root + os.sep):
            raise PathError("the %s folder must be outside the repository" % what)
    return path
