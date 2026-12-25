"""The week's picks and controls, written to the journal with their day-0 readings before any
outcome exists. The picks are the picker's; the controls are a seeded draw from the same pool."""
import hashlib
import random
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path

from shopbot.config import ROOT
from shopbot.journal import append_many, read, read_torn
from shopbot.pool import pool_path
from shopbot.sources.zap import zap_count

PICKS_PATH = ROOT / "state" / "picks.jsonl"
REGISTRATION_PATH = ROOT / "state" / "registration.json"


def prompt_sha(path: Path) -> str:
    """The first 12 hex digits of the sha256 of the prompt file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def recorded_before(week: date) -> dict[str, str]:
    """The products recorded in a week earlier than this one, as a pick or as a control, each
    with the week of its first record. One product, one trial: none of them is tried again."""
    first = {}
    for row in read(PICKS_PATH):
        if row["week"] < week.isoformat():  # ISO dates sort by date
            first[row["product_id"]] = min(row["week"], first.get(row["product_id"], row["week"]))
    return first


def _stratum(row: dict) -> tuple[str, str, int]:
    return row["sold_band"], row["price_band"], row["page"]


def _band_start(label: str) -> float:
    """Where a band label of the pool starts: "<10" below everything, "10-25" at 10, "75+" at 75."""
    return -1.0 if label.startswith("<") else float(re.match(r"[\d.]+", label).group())


def _quotas(counts: Counter, n: int) -> dict:
    """n split over the strata in proportion to these counts; the leftover of the rounding goes
    to the largest remainders."""
    total = sum(counts.values())
    quotas = {stratum: count * n // total for stratum, count in counts.items()}
    by_remainder = sorted(counts, key=lambda stratum: (-(counts[stratum] * n % total), stratum))
    for stratum in by_remainder[: n - sum(quotas.values())]:
        quotas[stratum] += 1
    return quotas


def draw_controls(pool: list[dict], picks: set[str], n: int, seed: str) -> list[dict]:
    """n pool rows drawn at random from the products that are not picks: the same seed gives the
    same rows, whatever the order of the pool.

    The draw follows the picks' strata over (sold_band, price_band, page), the page being the
    search page the pool found the product on: a stratum with a third of the picks gives a third
    of the controls. A stratum with too few products left is filled from the nearest strata that
    have some, by steps along the three ladders (the two bands and the page). A pool that is too
    small gives fewer than n rows."""
    rng = random.Random(seed)
    rows = sorted(pool, key=lambda row: row["product_id"])
    free: dict[tuple, list[dict]] = {}
    for row in rows:
        if row["product_id"] not in picks:
            free.setdefault(_stratum(row), []).append(row)
    for stratum in sorted(free):
        rng.shuffle(free[stratum])
    # With no pick in the pool there are no strata to follow: the pool's own are used.
    counts = Counter(_stratum(row) for row in rows if row["product_id"] in picks) or Counter(map(_stratum, rows))
    if not counts:
        return []
    controls, short = [], []
    for stratum, quota in sorted(_quotas(counts, n).items()):
        drawn = [free[stratum].pop() for _ in range(min(quota, len(free.get(stratum, []))))]
        controls += drawn
        short += [stratum] * (quota - len(drawn))
    # The rungs of each ladder are the bands, or the pages, the pool holds, lowest first.
    rungs = [sorted({row[key] for row in rows}, key=_band_start) for key in ("sold_band", "price_band")]
    rungs.append(sorted({row["page"] for row in rows}))

    def steps(a: tuple, b: tuple) -> int:
        return sum(abs(ladder.index(x) - ladder.index(y)) for ladder, x, y in zip(rungs, a, b))

    for stratum in short:
        stocked = [other for other in sorted(free) if free[other]]
        if not stocked:
            break
        controls.append(free[min(stocked, key=lambda other: steps(other, stratum))].pop())
    return controls


def record(week: date, ids: list[str], model: str, prompt: Path, cfg: dict, zap=zap_count, sleep=time.sleep) -> tuple[int, int]:
    """Records the week's picks (best first) and draws and records as many controls, from the
    pool's products that no earlier week recorded. Returns (picks, controls).

    Every pick and control gets one row in state/picks.jsonl: week, arm ("pick" or "control"),
    product_id, rank (picks only, 1 = best), model, prompt_sha, counted, readings (the product's
    pool row) and zap_day0 (the offers and stores Zap shows today for its same_item and same_type
    queries). `counted` is False in the pilot (no state/registration.json) and when the prompt
    file is not the registered one.

    Zap is read after the draw and before anything is written: same_item for each product and
    same_type once per pool query, config `zap_min_seconds_between_calls` apart. The week's rows
    are then written in one write: a write that dies leaves a torn line, not a short week.

    Raises ValueError ("refused: ..."), before Zap is asked and with nothing written, when: a
    journal it reads is torn; the week has no pool; the number of ids is outside config
    `picks_min`..`picks_max`; an id is repeated or not in the week's pool; the week already has
    rows; an id was recorded in an earlier week, as a pick or a control; the pool has too few
    other products for the controls. Raises Unreadable, with nothing written, when a Zap read
    fails: the next run draws the same controls."""
    pool_file = pool_path(week)
    for path in (pool_file, PICKS_PATH, REGISTRATION_PATH):
        if read_torn(path):
            raise ValueError(f"refused: {path.name} has a torn line; nothing is recorded until it is repaired")
    if not pool_file.exists():
        raise ValueError(f"refused: the week {week.isoformat()} has no pool")
    if not cfg["picks_min"] <= len(ids) <= cfg["picks_max"]:
        raise ValueError(f"refused: {len(ids)} picks; a week takes {cfg['picks_min']} to {cfg['picks_max']}")
    if len(set(ids)) != len(ids):
        raise ValueError("refused: a product is picked twice")
    pool = {row["product_id"]: row for row in read(pool_file)}
    unknown = [pid for pid in ids if pid not in pool]
    if unknown:
        raise ValueError(f"refused: not in the pool of {week.isoformat()}: {', '.join(unknown)}")
    if any(row.get("week") == week.isoformat() for row in read(PICKS_PATH)):
        raise ValueError(f"refused: the picks of {week.isoformat()} are already recorded")
    tried = recorded_before(week)
    repeated = [f"{pid} ({tried[pid]})" for pid in ids if pid in tried]
    if repeated:
        raise ValueError(f"refused: one product, one trial; these were in an earlier week: {', '.join(repeated)}")
    fresh = [row for row in pool.values() if row["product_id"] not in tried]
    controls = draw_controls(fresh, set(ids), len(ids), week.isoformat())
    if len(controls) < len(ids):
        raise ValueError(f"refused: the pool leaves {len(controls)} products for {len(ids)} controls")

    sha = prompt_sha(prompt)
    registration = read(REGISTRATION_PATH)
    counted = bool(registration) and registration[0].get("prompt_sha") == sha
    chosen = [pool[pid] for pid in ids] + controls
    wanted = [row["queries"]["same_item"] for row in chosen]
    wanted += sorted({row["queries"]["same_type"] for row in chosen} - set(wanted))
    counts = {}
    for query in wanted:
        if query not in counts:
            if counts:
                sleep(cfg["zap_min_seconds_between_calls"])
            found = zap(query)
            counts[query] = {"offers": found.offers, "stores": found.stores}
    rows = []
    for place, reading in enumerate(chosen):
        is_pick = place < len(ids)
        rows.append({
            "week": week.isoformat(),
            "arm": "pick" if is_pick else "control",
            "product_id": reading["product_id"],
            **({"rank": place + 1} if is_pick else {}),
            "model": model,
            "prompt_sha": sha,
            "counted": counted,
            "readings": reading,
            "zap_day0": {kind: counts[reading["queries"][kind]] for kind in ("same_item", "same_type")},
        })
    append_many(PICKS_PATH, rows)
    return len(ids), len(controls)
