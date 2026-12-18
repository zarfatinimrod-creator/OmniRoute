"""Append-only journals: one JSON object per line, written before any outcome exists."""
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


class AlreadyWritten(Exception):
    """write_once was asked to write a file that already exists."""


class TornJournal(Exception):
    """A journal holds a torn line (read_torn), so what it says cannot be relied on."""


def _line(row: dict) -> str:
    return json.dumps(row, ensure_ascii=False) + "\n"


def append_many(path: Path, rows: list[dict]) -> None:
    """Adds the rows, one line each, in one write synced to disk once; a row without "t" gets the
    UTC time now, the same for all of them. A write that dies part way leaves a torn line
    (read_torn), never a shorter run of whole rows that reads as all there was."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data = "".join(_line(row if "t" in row else {**row, "t": now}) for row in rows).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as f:
        # A torn line left by a write that died is closed first, so the new rows stay whole.
        if f.tell() > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                data = b"\n" + data
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def append(path: Path, row: dict) -> None:
    """Adds one row as one line and syncs it to disk; a row without "t" gets the UTC time now."""
    append_many(path, [row])


def _parse(path: Path) -> tuple[list[dict], bool]:
    """The whole rows of the journal, and whether a torn line was skipped. A torn line is one
    that is not a complete JSON object: the trace of a write that died mid-row."""
    rows, torn = [], False
    if not path.exists():
        return rows, torn
    # Split on "\n" only: splitlines() also breaks at U+2028, U+2029 and U+0085, which the
    # writer leaves raw inside a title, and would cut a whole row in two.
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if isinstance(row, dict):
            rows.append(row)
        else:
            torn = True
    return rows, torn


def read(path: Path) -> list[dict]:
    """Every whole row, oldest first; a torn line is skipped. A missing file has no rows."""
    return _parse(path)[0]


def read_torn(path: Path) -> bool:
    """True when read(path) skips a torn line."""
    return _parse(path)[1]


def write_once(path: Path, rows: list[dict]) -> None:
    """Creates the file with these rows; raises AlreadyWritten, changing nothing, if it exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise AlreadyWritten(f"{path} is already written")
    # Written whole beside the target, then linked in: a link never replaces an existing file,
    # and a write that dies leaves no half file under the real name.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.writelines(_line(row) for row in rows)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, path)
        except FileExistsError:
            raise AlreadyWritten(f"{path} is already written") from None
    finally:
        os.unlink(tmp)
