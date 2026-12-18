"""The Apify side of the KDP Cover Template & Spine Width Calculator: a thin
wrapper round core.py. `run(actor)` takes apify.Actor or common.fake_actor.FakeActor.

Per book: the files are saved and the row is pushed first, then one event is
charged (cover-template, or print-quote when numbersOnly is set). A book with an
error is pushed but never charged. Before each book the run checks that the
user's maximum charge still covers it, and stops cleanly when it does not.
"""
import tempfile

from . import core


def budget_left(actor, event):
    """How many `event`s the run may still charge; None = no limit."""
    try:
        return actor.get_charging_manager().calculate_max_event_charge_count_within_limit(event)
    except AttributeError:
        return None


async def run(actor):
    raw = await actor.get_input()
    try:
        opts = core.options(raw or {})
    except core.InputError as error:
        await actor.fail(status_message="Input error: %s" % error)
        return
    event = core.EVENT_QUOTE if opts["numbersOnly"] else core.EVENT_TEMPLATE
    rows, made, errors, stopped = [], 0, 0, None
    for index, book in enumerate(opts["books"], 1):
        row = core.book_row(index, book, opts)
        if row["error"]:
            errors += 1
            rows.append(row)
            await actor.push_data(row)
            continue
        if budget_left(actor, event) == 0:
            stopped = index
            break
        if not opts["numbersOnly"]:
            with tempfile.TemporaryDirectory() as folder:
                pdf, png = core.make_files(row, folder, opts["pngDpi"])
                for path, key, kind in ((pdf, row["templatePdfKey"], "application/pdf"),
                                        (png, row["templatePngKey"], "image/png")):
                    with open(path, "rb") as handle:
                        await actor.set_value(key, handle.read(), content_type=kind)
        rows.append(row)
        await actor.push_data(row)
        await actor.charge(event, count=1)
        made += 1
    await actor.set_value("OUTPUT", rows)
    what = ("numbers-only row", "numbers-only rows") if opts["numbersOnly"] else (
        "cover template", "cover templates")
    message = "%d %s, %d %s (not charged)" % (made, what[made != 1], errors,
                                              "book with an error" if errors == 1 else
                                              "books with errors")
    if stopped:
        message += "; stopped before book %d: the run's maximum charge is used up" % stopped
    await actor.set_status_message(message, is_terminal=True)


def entry(argv):
    """`python3 -m src` on Apify; `python3 -m src --input FILE --out DIR` locally."""
    if argv:
        from common.fake_actor import run_local

        return run_local(run, argv, "KDP cover template and spine width calculator, run locally")
    import asyncio

    from apify import Actor

    async def platform():
        async with Actor:
            await run(Actor)

    asyncio.run(platform())
    return 0


if __name__ == "__main__":  # pragma: no cover
    import sys

    sys.exit(entry(sys.argv[1:]))
