"""The Apify side of the Puzzle Book Interior Generator: a thin wrapper round
core.py. `run(actor)` takes apify.Actor or common.fake_actor.FakeActor.

Order of a run: check the input; work out the most the book can cost and stop
cleanly, charging nothing, when the run's maximum charge is lower; generate and
check the book; save the files and the dataset rows; only then charge `puzzle` and
`expert-sudoku` once each with a count, and record what was charged in OUTPUT.
If the run is aborted after the files are saved, the aborting handler charges for
them; before that nothing is charged.
"""
import asyncio
import tempfile
from decimal import Decimal

from . import core

CONTENT_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".json": "application/json"}


def pricing(actor):
    """(per-event prices, money the run may still charge) when the run is pay per
    event, else None: nothing will be charged, so there is nothing to check."""
    try:
        manager = actor.get_charging_manager()
        info = manager.get_pricing_info()
    except AttributeError:
        return None
    if not info.is_pay_per_event:
        return None
    prices = {e: Decimal(str(info.per_event_prices.get(e, 0))) for e in core.PRICES_USD}
    left = Decimal(str(info.max_total_charge_usd)) - manager.calculate_total_charged_amount()
    return prices, left


def money(value):
    """Dollars with as many decimals as the amount needs (at least 2, at most 5), so a
    limit of $0.09995 left after Apify's $0.00005 start event never prints as $0.10."""
    if not value.is_finite():
        return "no limit"
    whole, decimals = format(value, ".5f").split(".")
    return "$%s.%s" % (whole, decimals.rstrip("0").ljust(2, "0"))


async def run(actor, aborting_event=None):
    raw = await actor.get_input()
    try:
        spec, rejected = core.validate(raw or {})
    except core.InputError as error:
        await actor.fail(status_message="Input error: %s" % error)
        return
    standard, expert = core.requested(spec)
    priced = pricing(actor)
    if priced:
        prices, left = priced
        most = standard * prices[core.EVENT_PUZZLE] + expert * prices[core.EVENT_EXPERT]
        if most > left:
            message = ("This book costs up to %s (%d puzzles, %d expert sudoku) but the run's "
                       "maximum charge leaves %s. Set the maximum charge at least $0.001 above "
                       "the book price (Apify's start event uses $0.00005), or ask for fewer "
                       "puzzles. Nothing was made and nothing was charged." % (
                           money(most), standard, expert, money(left)))
            await actor.set_value("OUTPUT", {"stopped": message, "rejected": rejected,
                                             "seed": spec["seed"]})
            await actor.set_status_message(message, is_terminal=True)
            return

    state = {"saved": False, "charged": None, "counts": (0, 0)}

    async def charge_saved():
        if state["saved"] and state["charged"] is None:
            state["charged"] = {}
            for event, count in zip((core.EVENT_PUZZLE, core.EVENT_EXPERT), state["counts"]):
                if count:
                    result = await actor.charge(event, count=count)
                    state["charged"][event] = result.charged_count
        return state["charged"]

    async def on_abort(*_):
        await charge_saved()

    if aborting_event is not None and hasattr(actor, "on"):
        actor.on(aborting_event, on_abort)

    with tempfile.TemporaryDirectory() as folder:
        try:
            puzzles, rows, output, files = await asyncio.to_thread(
                core.make_book, spec, rejected, folder, core.workers(), actor.log.info)
        except core.CheckError as error:
            await actor.fail(status_message="A check failed, nothing was charged: %s" % error)
            return
        for name in files:
            with open("%s/%s" % (folder, name), "rb") as handle:
                await actor.set_value(name, handle.read(),
                                      content_type=CONTENT_TYPES[name[name.rindex("."):]])
        await actor.push_data(rows)
        state["counts"] = core.counts(puzzles)
        state["saved"] = True
        charged = await charge_saved()
    standard, expert = state["counts"]
    output["priceUsd"] = core.price(standard, expert)
    output["charged"] = {core.EVENT_PUZZLE: charged.get(core.EVENT_PUZZLE, 0),
                         core.EVENT_EXPERT: charged.get(core.EVENT_EXPERT, 0)}
    if priced is None:
        output["charged"]["note"] = "this run was not pay per event, so nothing was charged"
    await actor.set_value("OUTPUT", output)
    message = "%d pages, %d puzzles (%d expert sudoku), %d items rejected and not charged" % (
        output["pages"], len(puzzles), expert, len(rejected))
    await actor.set_status_message(message, is_terminal=True)


def entry(argv):
    """`python3 -m src` on Apify; `python3 -m src --input FILE --out DIR` locally."""
    if argv:
        from common.fake_actor import run_local

        return run_local(run, argv, "Puzzle book interior generator, run locally")

    from apify import Actor, Event

    async def platform():
        async with Actor:
            await run(Actor, Event.ABORTING)

    asyncio.run(platform())
    return 0


if __name__ == "__main__":  # pragma: no cover
    import sys

    sys.exit(entry(sys.argv[1:]))
