"""Loads config.json, the one place every number of the shop bot lives."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"


def load_config(path: Path | None = None) -> dict:
    """The config as a dict; the default file is shop-bot/config.json."""
    with open(path or CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)
