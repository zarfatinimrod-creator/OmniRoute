"""The Stage 1 gate: the numbers registered once after the pilot, and the one read of the result,
over complete counted weeks, at the first moment both groups reach the registered size or the
complete counted weeks reach the cap."""
import math
from datetime import datetime, timezone
from statistics import NormalDist

from shopbot import grade, picks
from shopbot.config import ROOT, load_config
from shopbot.journal import AlreadyWritten, TornJournal, read, read_torn, write_once

GATE_PATH = ROOT / "state" / "gate.json"


def sample_size(p0: float, ratio: float, alpha: float, power: float) -> int:
    """The products each group needs to tell a hit rate of ratio * p0 from p0: a one-sided test
    of two proportions at this alpha and power, by the normal approximation.
    Raises ValueError when the two rates are not both real and different (0 < p0 < ratio * p0 <= 1)."""
    p1 = ratio * p0
    if not 0 < p0 < p1 <= 1:
        raise ValueError(f"refused: no sample size for hit rates {p0} and {p1}")
    z_alpha, z_power = NormalDist().inv_cdf(1 - alpha), NormalDist().inv_cdf(power)
    pooled = (p0 + p1) / 2
    spread = z_alpha * math.sqrt(2 * pooled * (1 - pooled)) + z_power * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return math.ceil((spread / (p1 - p0)) ** 2)


def fisher_one_sided(a: int, n1: int, b: int, n2: int) -> float:
    """Fisher's exact test, one-sided: with a hits among n1 picks and b among n2 controls, the
    chance of at least a hits among the picks if the a + b hits fell on the products at random."""
    hits = a + b
    ways = sum(math.comb(n1, k) * math.comb(n2, hits - k) for k in range(a, min(hits, n1) + 1))
    return ways / math.comb(n1 + n2, hits)


def register(zap_reading: str, n_per_group: int, by: str) -> None:
    """Writes state/registration.json, once: the Zap reading of condition (b), the size of each
    group, the picker's prompt and model as they are now, when and by whom.
    Raises ValueError ("refused: ..."), with nothing written, when a registration exists or a
    value is not one it can hold."""
    if zap_reading not in grade.ZAP_READINGS:
        raise ValueError(f"refused: the Zap reading is one of {', '.join(grade.ZAP_READINGS)}")
    if type(n_per_group) is not int or n_per_group < 1:
        raise ValueError("refused: the size of a group is a whole number, 1 or more")
    if not by.strip():
        raise ValueError("refused: a registration names who made it")
    picker = load_config()["picker"]
    row = {
        "zap_reading": zap_reading,
        "n_per_group": n_per_group,
        "prompt_sha": picks.prompt_sha(ROOT / picker["prompt"]),
        "model": picker["model"],
        "registered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "by": by.strip(),
    }
    try:
        write_once(picks.REGISTRATION_PATH, [row])
    except AlreadyWritten:
        raise ValueError("refused: already registered; the registration is written once") from None


def _numbers(grades: list[dict], n_weeks: int, registration: dict, cfg: dict) -> dict:
    """The gate's numbers over these grades, the readable grades of n_weeks complete counted weeks."""
    arms = {arm: [row for row in grades if row["arm"] == arm] for arm in ("pick", "control")}
    b = f"b_{registration.get('zap_reading')}"
    # A hit is (a) and (b) under the registered reading; a missing product is counted and is no hit.
    hits = {arm: sum(row["status"] == "graded" and row["a"] and row[b] for row in rows) for arm, rows in arms.items()}
    n_picks, n_controls = len(arms["pick"]), len(arms["control"])
    rate_picks = hits["pick"] / n_picks if n_picks else 0.0
    rate_controls = hits["control"] / n_controls if n_controls else 0.0
    p = fisher_one_sided(hits["pick"], n_picks, hits["control"], n_controls)
    full = bool(registration) and min(n_picks, n_controls) >= registration["n_per_group"]
    ready = full or n_weeks >= cfg["gate"]["cap_weeks"]
    return {
        "counted_picks": n_picks,
        "counted_controls": n_controls,
        "hits_picks": hits["pick"],
        "hits_controls": hits["control"],
        "rate_picks": rate_picks,
        "rate_controls": rate_controls,
        "p": p,
        "ready": ready,
        "passed": ready and rate_picks >= cfg["gate"]["ratio"] * rate_controls and p < cfg["gate"]["alpha"],
    }


def gate_status(cfg: dict) -> dict:
    """The gate as it stands, read over complete counted weeks only: the counted picks and
    controls with a grade, their hits and hit rates, Fisher's p, `ready` and `passed` (ready, the
    picks' rate at least config `gate.ratio` times the controls', and p under `gate.alpha`).

    A counted week is complete when every counted pick and control of it in picks.jsonl has a row
    in grades.jsonl, of any status; a week with a row still waiting for its grade is not read.
    The read covers the first config `gate.cap_weeks` complete counted weeks, by week date, and
    no later week. `ready`: both groups hold the registered size over those weeks, or those weeks
    number `gate.cap_weeks`.

    Counted: a grade whose pick was counted, of status "graded" or "missing"; an "unreadable"
    grade completes its week and is in neither group. Before the registration nothing is counted.

    `without_fallback` holds the same numbers over the same weeks without the products picked on
    a model other than the registered one; it is ready by the same rule, on the weeks it is left
    with.

    The first read that is ready is written to state/gate.json, once; every later call returns
    that result as it was written, whatever was graded since.

    Raises TornJournal when the registration, picks.jsonl, grades.jsonl or gate.json is torn."""
    for path in (picks.REGISTRATION_PATH, picks.PICKS_PATH, grade.GRADES_PATH, GATE_PATH):
        if read_torn(path):
            raise TornJournal(f"{path.name} has a torn line; the gate is not read until it is repaired")
    frozen = read(GATE_PATH)
    if frozen:
        return frozen[0]
    registration = (read(picks.REGISTRATION_PATH) or [{}])[0]
    key = lambda row: (row["week"], row["arm"], row["product_id"])
    counted = [row for row in read(picks.PICKS_PATH) if registration and row["counted"]]
    grades = [row for row in read(grade.GRADES_PATH) if registration and row["counted"]]
    has_grade = {key(row) for row in grades}
    waiting = {row["week"] for row in counted if key(row) not in has_grade}
    weeks = sorted({row["week"] for row in counted} - waiting)[: cfg["gate"]["cap_weeks"]]  # ISO dates sort by date
    on_model = {key(row) for row in counted if row["model"] == registration["model"]}
    readable = [row for row in grades if row["week"] in weeks and row["status"] != "unreadable"]
    status = _numbers(readable, len(weeks), registration, cfg)
    weeks_on_model = {week for week, _, _ in on_model}.intersection(weeks)
    status["without_fallback"] = _numbers([row for row in readable if key(row) in on_model], len(weeks_on_model), registration, cfg)
    if status["ready"]:
        write_once(GATE_PATH, [status])
    return status
