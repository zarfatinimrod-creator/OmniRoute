"""Shared test helpers: paths, loading each Actor's `src` package under its own name
(both are called `src`), a network guard, and running an Actor on the fake.

Importing this module turns the network off for the whole test run: any internet
socket or name lookup raises. Unix sockets stay allowed, because asyncio and
multiprocessing use them inside the machine.
"""
import asyncio
import importlib
import importlib.util
import os
import re
import shutil
import socket
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ACTORS_DIR = os.path.dirname(HERE)
INCOME = os.path.dirname(ACTORS_DIR)
COVER_DIR = os.path.join(ACTORS_DIR, "kdp-cover-template")
INTERIOR_DIR = os.path.join(ACTORS_DIR, "puzzle-book-interior")

os.environ["ACTOR_MEMORY_MBYTES"] = "4096"  # one worker: tests stay single-process
sys.path.insert(0, ACTORS_DIR)


# for the tests that render a PDF to compare it with what was meant (local tool, no network)
needs_pdftoppm = unittest.skipUnless(shutil.which("pdftoppm"),
                                     "pdftoppm (poppler-utils) is not installed")


class NetworkBlocked(OSError):
    pass


_RealSocket = socket.socket


class GuardedSocket(_RealSocket):
    def __init__(self, family=-1, type=-1, proto=-1, fileno=None):
        if family in (socket.AF_INET, socket.AF_INET6) or (family == -1 and fileno is None):
            raise NetworkBlocked("tests must not use the network")
        super().__init__(family, type, proto, fileno)


def _blocked(*args, **kwargs):
    raise NetworkBlocked("tests must not use the network")


socket.socket = GuardedSocket
socket.create_connection = _blocked
socket.getaddrinfo = _blocked

import common  # noqa: E402,F401  (puts income/puzzle-books on the path)
from common.fake_actor import FakeActor  # noqa: E402


def load_actor(folder, name):
    """Import `folder`/src as package `name` and return (package, core, main)."""
    if name not in sys.modules:
        src = os.path.join(folder, "src")
        spec = importlib.util.spec_from_file_location(
            name, os.path.join(src, "__init__.py"), submodule_search_locations=[src])
        package = importlib.util.module_from_spec(spec)
        sys.modules[name] = package
        spec.loader.exec_module(package)
    return (sys.modules[name], importlib.import_module(name + ".core"),
            importlib.import_module(name + ".main"))


def cover_actor():
    return load_actor(COVER_DIR, "kdp_cover_template_src")


def interior_actor():
    return load_actor(INTERIOR_DIR, "puzzle_book_interior_src")


def run(main, actor_input, prices=None, max_total=None):
    actor = FakeActor(actor_input, prices, max_total)
    asyncio.run(main.run(actor))
    return actor


def media_box(pdf_bytes):
    """[(width, height)] in points of every page of a PDF written by reportlab."""
    boxes = re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", pdf_bytes)
    return [(float(w), float(h)) for w, h in boxes]


def png_size(png_bytes):
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    return int.from_bytes(png_bytes[16:20], "big"), int.from_bytes(png_bytes[20:24], "big")
