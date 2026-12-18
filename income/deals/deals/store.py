"""The output folder: plans per day and the journal of what was sent. Always outside the
repository and outside the shop bot's folder."""
import json
import os
import re
import tempfile
from pathlib import Path

from deals.errors import Refused, Unreadable

PROJECT = Path(__file__).resolve().parents[1]
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _git_root(path: Path) -> Path | None:
    for folder in (path, *path.parents):
        if (folder / ".git").exists():
            return folder
    return None


REPO = _git_root(PROJECT) or PROJECT
SHOP_STATE = REPO / "shop-bot" / "state"


def _shop_root(path: Path) -> Path:
    """The shop bot's folder as seen from its pool folder or its picks journal."""
    folder = path if path.is_dir() or not path.suffix else path.parent
    if folder.name == "pool":
        folder = folder.parent
    return folder.parent if folder.name == "state" else folder


def guard_out(out, *shop_paths) -> Path:
    """The output folder, refused when it lies inside the repository, inside the shop bot's
    folder, or inside a repository that holds the shop bot's files."""
    out = Path(out).resolve()
    forbidden = {REPO}
    for path in shop_paths:
        root = _shop_root(Path(path).resolve())
        forbidden |= {root, _git_root(root) or root}
    if any(out == folder or folder in out.parents for folder in forbidden):
        raise Refused("תיקיית הפלט חייבת להיות מחוץ למאגר הקוד ומחוץ לתיקיית בוט החנות")
    return out


def atomic_write(path: Path, text: str) -> None:
    """Writes the whole file beside the target, then moves it in: never a half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)  # mkstemp makes it private; the page is uploaded and the plans are read by a person
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def planned_dates(out: Path) -> list[str]:
    """Every day that has a plan, oldest first."""
    if not out.is_dir():
        return []
    return sorted(p.name for p in out.iterdir() if _DAY.match(p.name) and (p / "posts.json").is_file())


def read_posts(out: Path, day: str) -> list[dict] | None:
    """The day's planned posts; None when the day has no plan."""
    path = out / day / "posts.json"
    if not path.is_file():
        return None
    try:
        posts = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        posts = None
    if not isinstance(posts, list) or not all(isinstance(p, dict) and "product_id" in p for p in posts):
        raise Unreadable(f"התכנון של {day} אינו קריא")
    return posts


def write_posts(out: Path, day: str, posts: list[dict]) -> None:
    atomic_write(out / day / "posts.json", json.dumps(posts, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def read_posted(out: Path) -> list[dict]:
    """Every sent post, oldest first: date, week, product_id, message_id. A torn line is
    unreadable: it could be a post that went out."""
    path = out / "posted.jsonl"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict) or not {"date", "week", "product_id"} <= row.keys():
            raise Unreadable("יומן הפוסטים שנשלחו קטוע")
        rows.append(row)
    return rows


def append_posted(out: Path, row: dict) -> None:
    """Adds one sent post as one line, synced to disk before the next message goes."""
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "posted.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
