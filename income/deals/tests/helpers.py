"""Fixtures: a fake shop-bot folder (pool + picks journal) and an output folder, both in a
temporary directory. No test touches the network or the real shop bot."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from deals import cli

WEEK = "2026-11-29"  # a Sunday
DAY = "2026-12-01"
FAKE_TOKEN = "1" * 9 + ":" + "A" * 35  # the shape of a bot token, not a real one
FAKE_CHAT = "@fixture_channel"
TEMPLATE = "https://s.click.aliexpress.com/x?k={tracking_id}&u={url}"
LRI, PDI = chr(0x2066), chr(0x2069)  # the invisible marks around an amount, as code points


def amount(text: str) -> str:
    """An amount as a post writes it: inside a left-to-right isolate."""
    return LRI + text + PDI


def bare(text: str) -> str:
    """A post without the invisible marks, as a reader sees it."""
    return text.replace(LRI, "").replace(PDI, "")


def row(product_id: str, **over) -> dict:
    """A pool row as the shop bot writes it, good enough to be posted unless changed."""
    base = {
        "product_id": product_id, "title": f"Folding Stand {product_id}", "price_usd": 4.2, "price_kind": "regular",
        "ship_usd": 5.0, "ship_assumed": True, "landed_usd": 9.2, "sold_floor": 1000, "usd_ils": 3.3,
        "planned_price_ils": 59.0, "margin": 0.4, "queries": {"same_item": "x", "same_type": "phone stand"},
        "query": "phone stand", "page": 1, "sold_band": "1000-10000", "price_band": "<10", "rating": 4.8,
        "url_path": f"/item/{product_id}.html",
    }
    return {**base, **over}


def pick(product_id: str, arm: str = "pick", week: str = WEEK, counted: bool = True) -> dict:
    return {"week": week, "arm": arm, "product_id": product_id, "rank": 1, "model": "m", "counted": counted,
            "readings": [], "zap_day0": None, "t": "2026-11-29T00:00:00+00:00"}


class Case(unittest.TestCase):
    """A test with a fake shop-bot folder and an output folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.shop = self.tmp / "shop-bot"
        self.pool_dir = self.shop / "state" / "pool"
        self.picks = self.shop / "state" / "picks.jsonl"
        self.out = self.tmp / "out"
        self.pool_dir.mkdir(parents=True)
        # Two products of the experiment that no test wants posted, so the week counts as recorded.
        self.write_picks([pick("900001"), pick("900002", arm="control")])

    def write_pool(self, rows: list[dict], week: str = WEEK) -> None:
        (self.pool_dir / f"{week}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def write_picks(self, rows: list[dict]) -> None:
        self.picks.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def add_picks(self, rows: list[dict]) -> None:
        with open(self.picks, "a", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)

    def run_cli(self, *argv, env=None, shop=True):
        """Runs one command against the fixture; returns (exit code, stdout, stderr)."""
        argv = list(argv)
        if shop and argv[0] != "links":
            argv += ["--picks", str(self.picks)]
        if argv[0] == "plan" and "--pool-dir" not in argv:
            argv += ["--pool-dir", str(self.pool_dir)]
        if "--out" not in argv:
            argv += ["--out", str(self.out)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = cli.main(argv, environ=env or {})
            except SystemExit as stop:  # argparse refuses with exit 2
                code = stop.code
        return code, stdout.getvalue(), stderr.getvalue()

    def plan(self, *extra, day: str = DAY):
        return self.run_cli("plan", "--week", WEEK, "--date", day, *extra)

    def posts(self, day: str = DAY) -> list[dict]:
        return json.loads((self.out / day / "posts.json").read_text(encoding="utf-8"))

    def ids(self, day: str = DAY) -> list[str]:
        return [post["product_id"] for post in self.posts(day)]

    def write_links(self, product_ids, name: str = "links.csv") -> Path:
        path = self.tmp / name
        path.write_text("product_id,url\n" + "".join(
            f"{pid},https://s.click.aliexpress.com/e/_fixture{pid}\n" for pid in product_ids), encoding="utf-8")
        return path

    def out_files(self) -> list[Path]:
        return sorted(p for p in self.out.rglob("*") if p.is_file()) if self.out.exists() else []
