"""The Stage 1 gate: the numbers registered once after the pilot, and the one read of the result,
over the first counted weeks at which both groups hold the registered size, or the first counted
weeks up to the cap. Only a contiguous prefix is read: the complete counted weeks before the
first counted week that is not complete."""
import math
from itertools import takewhile
from datetime import datetime, timezone
from functools import lru_cache
from statistics import NormalDist

from shopbot import grade, picks
from shopbot.config import ROOT, load_config
from shopbot.journal import AlreadyWritten, TornJournal, read, read_torn, write_once

GATE_PATH = ROOT / "state" / "gate.json"


def sample_size(p0: float, ratio: float, alpha: float, power: float) -> int:
    """The products each group needs to tell a hit rate of ratio * p0 from p0: a one-sided test
    of two proportions at this alpha and power, by the normal approximation.

    This is the z-test's size, not the gate's power: the gate also asks the observed pick rate
    to be `gate.ratio` times the controls', which a true edge of exactly that ratio shows only
    about half the time, whatever the size. `gate_power` and `size_for_power` give the chance
    that the gate itself passes.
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


def _rate_is_enough(hits_picks: int, n_picks: int, hits_controls: int, n_controls: int, cfg: dict) -> bool:
    """The first half of the gate's rule: the picks' hit rate is at least config `gate.ratio`
    times the controls'. A group with no product has a rate of 0."""
    rate_picks = hits_picks / n_picks if n_picks else 0.0
    rate_controls = hits_controls / n_controls if n_controls else 0.0
    return rate_picks >= cfg["gate"]["ratio"] * rate_controls


def _passes(hits_picks: int, n_picks: int, hits_controls: int, n_controls: int, cfg: dict) -> bool:
    """The gate's full rule on these counts: the rate is enough, and Fisher's one-sided p is
    under config `gate.alpha`."""
    counts = (hits_picks, n_picks, hits_controls, n_controls)
    return _rate_is_enough(*counts, cfg) and fisher_one_sided(*counts) < cfg["gate"]["alpha"]


@lru_cache(maxsize=None)
def _binomial(n: int, p: float) -> tuple[float, ...]:
    """The chance of each number of hits, 0..n, among n products that each hit with chance p."""
    return tuple(math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1))


def _fewest_pick_hits(n: int, rule, cfg: dict) -> list[int]:
    """For each number of control hits 0..n, the fewest pick hits with which the rule holds at n
    per group; n + 1 where no number of pick hits does.

    Under either half of the gate's rule more pick hits never turn a pass into a fail, and more
    control hits never ask for fewer pick hits, so one walk up the pick hits finds every entry
    with about 2n calls of the rule."""
    fewest, a = [], 0
    for b in range(n + 1):
        while a <= n and not rule(a, n, b, n, cfg):
            a += 1
        fewest.append(a)
    return fewest


@lru_cache(maxsize=None)
def _fewest_passing_hits(n: int, ratio: float, alpha: float) -> tuple[int, ...]:
    """`_fewest_pick_hits` for the full rule, kept: it depends on the size and the gate, not on
    the hit rates, and it is where the Fisher tests are."""
    return tuple(_fewest_pick_hits(n, _passes, {"gate": {"ratio": ratio, "alpha": alpha}}))


def _chance(p0: float, true_ratio: float, n: int, fewest) -> float:
    """The chance that the picks reach the fewest hits their controls' hits ask for, when a
    control hits with chance p0 and a pick with chance min(1, true_ratio * p0)."""
    picks = _binomial(n, min(1.0, true_ratio * p0))
    at_least = [0.0] * (n + 2)  # at_least[k]: the chance of k pick hits or more
    for k in range(n, -1, -1):
        at_least[k] = at_least[k + 1] + picks[k]
    return sum(chance * at_least[fewest[b]] for b, chance in enumerate(_binomial(n, p0)))


def gate_power(p0: float, true_ratio: float, n: int, cfg: dict) -> float:
    """The exact chance that the gate passes with n products a group, when a control hits with
    chance p0 and a pick with chance min(1, true_ratio * p0): the sum, over the pairs of hit
    counts the two binomials can give, of the chance of each pair on which the full rule passes
    (the observed pick rate at least config `gate.ratio` times the controls', and
    `fisher_one_sided` under config `gate.alpha`).
    Raises ValueError when p0 is not a chance, true_ratio is negative or n is not 1 or more."""
    if not (0 <= p0 <= 1 and true_ratio >= 0 and type(n) is int and n >= 1):
        raise ValueError(f"refused: no gate power for a control rate of {p0}, an edge of {true_ratio} and {n} a group")
    return _chance(p0, true_ratio, n, _fewest_passing_hits(n, cfg["gate"]["ratio"], cfg["gate"]["alpha"]))


def size_for_power(p0: float, true_ratio: float, cfg: dict, power: float | None = None, n_max: int | None = None) -> int | None:
    """The smallest size per group at which `gate_power` reaches the power (config `gate.power`
    when none is given); None when no size up to n_max does. n_max defaults to the most a group
    can hold: config `gate.cap_weeks` weeks of `picks_max` products."""
    power = cfg["gate"]["power"] if power is None else power
    n_max = cfg["gate"]["cap_weeks"] * cfg["picks_max"] if n_max is None else n_max
    for n in range(1, n_max + 1):
        # The chance that the observed rate alone is enough is never under the gate's power and
        # needs no Fisher test: a size it rules out is not looked at further.
        if _chance(p0, true_ratio, n, _fewest_pick_hits(n, _rate_is_enough, cfg)) < power:
            continue
        if gate_power(p0, true_ratio, n, cfg) >= power:
            return n
    return None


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


def _numbers(grades: list[dict], ready: bool, registration: dict, cfg: dict) -> dict:
    """The gate's numbers over these readable grades; `ready` says whether they are the gate's read."""
    arms = {arm: [row for row in grades if row["arm"] == arm] for arm in ("pick", "control")}
    b = f"b_{registration.get('zap_reading')}"
    # A hit is (a) and (b) under the registered reading; a missing product is counted and is no hit.
    hits = {arm: sum(row["status"] == "graded" and row["a"] and row[b] for row in rows) for arm, rows in arms.items()}
    n_picks, n_controls = len(arms["pick"]), len(arms["control"])
    counts = (hits["pick"], n_picks, hits["control"], n_controls)
    return {
        "counted_picks": n_picks,
        "counted_controls": n_controls,
        "hits_picks": hits["pick"],
        "hits_controls": hits["control"],
        "rate_picks": hits["pick"] / n_picks if n_picks else 0.0,
        "rate_controls": hits["control"] / n_controls if n_controls else 0.0,
        "p": fisher_one_sided(*counts),
        "ready": ready,
        "passed": ready and _passes(*counts, cfg),
    }


def gate_status(cfg: dict) -> dict:
    """The gate as it stands, read over complete counted weeks only: the counted picks and
    controls with a grade, their hits and hit rates, Fisher's p, `ready` and `passed` (ready, the
    picks' rate at least config `gate.ratio` times the controls', and p under `gate.alpha`).

    A counted week is complete when every counted pick and control of it in picks.jsonl has a row
    in grades.jsonl, of any status; a week with a row still waiting for its grade is not read.

    The read is fixed by the journals, not by the day of the call. The counted weeks are walked
    by week date, and the walk stops at the first one that is not complete: only the complete
    weeks before it can be read, for the size and for the cap alike, and a complete week after a
    waiting one is never read ahead of it. Of those weeks, up to config `gate.cap_weeks`: the read
    covers the fewest first weeks over which both groups hold the registered size; when no such
    run of weeks exists and they number `gate.cap_weeks`, it covers those. Until then the gate is
    not ready, and the numbers are those of the complete counted weeks before the first waiting one.

    Counted: a grade whose pick was counted, of status "graded" or "missing"; an "unreadable"
    grade completes its week and is in neither group. Before the registration nothing is counted.

    `without_fallback` holds the same numbers over the same weeks without the products picked on
    a model other than the registered one, whatever is left of them: `ready` as the main read,
    `passed` the same rule on its own rows.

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
    by_date = sorted({row["week"] for row in counted})  # ISO dates sort by date
    weeks = list(takewhile(lambda week: week not in waiting, by_date))[: cfg["gate"]["cap_weeks"]]
    readable = [row for row in grades if row["status"] != "unreadable"]
    held = {(week, arm): 0 for week in weeks for arm in ("pick", "control")}
    for row in readable:
        if (row["week"], row["arm"]) in held:
            held[(row["week"], row["arm"])] += 1
    ready, so_far = len(weeks) == cfg["gate"]["cap_weeks"], {"pick": 0, "control": 0}
    for n_weeks, week in enumerate(weeks, 1):
        for arm in so_far:
            so_far[arm] += held[(week, arm)]
        if min(so_far.values()) >= registration["n_per_group"]:
            weeks, ready = weeks[:n_weeks], True
            break
    on_model = {key(row) for row in counted if row["model"] == registration["model"]}
    read_rows = [row for row in readable if row["week"] in weeks]
    status = _numbers(read_rows, ready, registration, cfg)
    status["without_fallback"] = _numbers([row for row in read_rows if key(row) in on_model], ready, registration, cfg)
    if ready:
        write_once(GATE_PATH, [status])
    return status
