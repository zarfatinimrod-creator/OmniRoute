"""The one command line of the shop bot: `python3 -m shopbot <command>`.

Exit 0 when the command did its work, 2 when it was refused, 3 when data could not be read or a
journal is torn. A refusal or a failed read is one Hebrew line on stderr; a failed read names
the source that failed (AliExpress, Zap, or the Bank of Israel's dollar rate)."""
import argparse
import sys
from datetime import date, datetime, timezone

from shopbot import gate, grade, picks, pool, report
from shopbot.config import ROOT, load_config
from shopbot.journal import AlreadyWritten, TornJournal
from shopbot.sources.aliexpress import Unreadable

REFUSED, UNREADABLE = 2, 3
REFUSAL = "refused: "  # how every module starts the message of a refusal
SOURCES = {"pool": "מ-AliExpress ", "pick": "מזאפ "}  # the one source each command reads besides the dollar rate


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        """A command line that does not parse is a refusal like any other, not a usage screen."""
        raise ValueError(f"{REFUSAL}{message}")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="shopbot", description="The shop bot's paper store (Stage 1).")
    commands = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)
    day = dict(type=date.fromisoformat, metavar="YYYY-MM-DD")

    commands.add_parser("pool", help="read the week's candidates and write its pool").add_argument("--week", required=True, **day)
    pick = commands.add_parser("pick", help="record the week's picks, best first, and draw the controls")
    pick.add_argument("--week", required=True, **day)
    pick.add_argument("--ids", required=True, help="product ids, comma-separated")
    pick.add_argument("--model", help="the model that picked, when it is not the config's picker")
    commands.add_parser("grade", help="grade the picks and controls that are due").add_argument("--today", **day)
    commands.add_parser("report", help="write and print the week's summary").add_argument("--week", required=True, **day)
    commands.add_parser("gate", help="print where the gate stands")
    register = commands.add_parser("register", help="freeze the gate's numbers, once, after the pilot")
    register.add_argument("--zap-reading", required=True, help=" or ".join(grade.ZAP_READINGS))
    register.add_argument("--n-per-group", required=True, type=int)
    register.add_argument("--by", required=True, help="who registers")
    sheet = commands.add_parser("plan-sheet", help="print the plan numbers of one recorded pick")
    sheet.add_argument("--week", required=True, **day)
    sheet.add_argument("--id", required=True)
    return parser


def _run(args: argparse.Namespace, cfg: dict) -> str:
    """Does the command; returns what it prints."""
    if args.command == "pool":
        try:
            rows = pool.build_pool(args.week, cfg)
        except AlreadyWritten:
            raise ValueError(f"refused: the pool of {args.week.isoformat()} is already written") from None
        return f"מאגר {args.week.isoformat()}: {len(rows)} מוצרים.\n"
    if args.command == "pick":
        prompt = ROOT / cfg["picker"]["prompt"]
        if not prompt.exists():
            raise ValueError("refused: the picker's prompt file is missing")
        ids = [pid.strip() for pid in args.ids.split(",") if pid.strip()]
        n_picks, n_controls = picks.record(args.week, ids, args.model or cfg["picker"]["model"], prompt, cfg)
        return f"נרשמו {n_picks} בחירות ו-{n_controls} ביקורת, שבוע {args.week.isoformat()}.\n"
    if args.command == "grade":
        today = args.today or datetime.now(timezone.utc).date()
        return f"ציונים חדשים: {len(grade.grade_due(today, cfg))}.\n"
    if args.command == "report":
        text = report.build(args.week, cfg)
        report.write(args.week, text)
        return text
    if args.command == "gate":
        return "\n".join(report.gate_lines(cfg)) + "\n"
    if args.command == "register":
        gate.register(args.zap_reading, args.n_per_group, args.by)
        return f"נרשם: קריאת זאפ {args.zap_reading}, {args.n_per_group} מוצרים בכל קבוצה.\n"
    return report.plan_sheet(args.week, args.id, cfg)


def main(argv: list[str] | None = None) -> int:
    """Runs one command; returns its exit code."""
    try:
        args = _parser().parse_args(argv)
        text = _run(args, load_config())
        sys.stdout.write(text)
        if args.command == "report" and report.torn(args.week):
            # The report says which journal; the exit code keeps the slot from going on as if it had numbers.
            raise TornJournal("the report holds no numbers")
    except ValueError as error:
        if not str(error).startswith(REFUSAL):
            raise  # not a refusal: a fault, shown as one
        print(f"הבקשה נדחתה: {str(error).removeprefix(REFUSAL)}", file=sys.stderr)
        return REFUSED
    except pool.RateUnreadable as error:
        print(f"שער הדולר של בנק ישראל לא נקרא ואין שער שמור, מנסים שוב בריצה הבאה: {error}", file=sys.stderr)
        return UNREADABLE
    except Unreadable as error:
        print(f"הנתונים {SOURCES.get(args.command, '')}אינם קריאים, מנסים שוב בריצה הבאה: {error}", file=sys.stderr)
        return UNREADABLE
    except TornJournal as error:
        print(f"יומן קרוע, יש לתקן לפני שממשיכים: {error}", file=sys.stderr)
        return UNREADABLE
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # the lines are Hebrew whatever the locale
    sys.exit(main())
