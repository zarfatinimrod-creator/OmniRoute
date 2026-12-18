"""Translation sheets as CSV (UTF-8 with BOM so Excel and Google Sheets show Hebrew).

Columns: key, source, target, plus optional extra columns (start/end for subtitles,
note for app strings). The two text columns are source and target; the translator
fills target only.
"""

from __future__ import annotations

import csv

BASE_FIELDS = ["key", "source", "target"]


def write_rows(path: str, rows: list[dict], extra: list[str] | None = None) -> None:
    fields = BASE_FIELDS[:1] + (extra or []) + BASE_FIELDS[1:]
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def read_rows(path: str) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"key", "target"} <= set(rows[0].keys()):
        raise ValueError(f"{path}: needs at least the columns key and target")
    return rows
