"""Shared bits for the tests.  Tests never touch the network or the voice model."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCRIPTS = ROOT / "scripts"


def all_scripts() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SCRIPTS.glob("*.json"))]


def script(prefix: str) -> dict:
    return json.loads(next(SCRIPTS.glob(prefix + "*.json")).read_text(encoding="utf-8"))
