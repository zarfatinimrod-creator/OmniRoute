"""Checks shared by the tests and by verify.py (the acceptance run on the real output)."""
import os
import re
import zipfile

from . import config as c
from . import texts

FORMATS = {c.MONEY, c.MONEY2, c.DATE, c.PCT, c.COUNT, "0", "0.0%", "General"}
_SCRATCH = "/" + "tmp" + "/"  # spelled in two parts so this file passes its own scan
_SECRETS = [
    ("email address", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("scratch path", re.compile(re.escape(_SCRATCH))),
    ("token-like string", re.compile(r"\b(?:sk|pk|ghp|gho|xox[abp])[-_][A-Za-z0-9_-]{16,}")),
    ("token-like string", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]
_LONG_RUN = re.compile(r"[A-Za-z0-9+/_-]{32,}")
_TEXT_FILES = (".py", ".cjs", ".js", ".md", ".txt", ".json", ".toml", ".cfg")
_PRODUCT_FILES = (".xlsx", ".png", ".pdf", ".ttf", ".html")


def formulas(wb):
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    yield ws.title, cell.coordinate, cell.value


def functions_used(formula):
    """Function names in a formula, ignoring anything inside text quotes."""
    return set(re.findall(r"([A-Z][A-Z0-9.]*)\(", re.sub(r'"[^"]*"', '""', formula)))


def function_problems(wb):
    """Formulas that use a forbidden function or one outside the shared whitelist."""
    bad = []
    for sheet, cell, formula in formulas(wb):
        used = functions_used(formula)
        if used & c.FORBIDDEN_FUNCS or used - c.ALLOWED_FUNCS:
            bad.append((sheet, cell, sorted(used - c.ALLOWED_FUNCS)))
    return bad


def zip_problems(path):
    names = zipfile.ZipFile(path).namelist()
    return [n for n in names if "vbaProject" in n or "externalLink" in n]


def chart_sources(path):
    """(number of charts, sheet names the charts read from), straight from the xlsx parts."""
    archive = zipfile.ZipFile(path)
    parts = [n for n in archive.namelist() if re.fullmatch(r"xl/charts/chart\d+\.xml", n)]
    sheets = set()
    for part in parts:
        for formula in re.findall(r"<(?:c:)?f>([^<]+)</(?:c:)?f>", archive.read(part).decode()):
            sheets.add(formula.split("!")[0].strip("'").replace("&apos;", ""))
    return len(parts), sheets


def listing_problems(text, title, price):
    """What a listing file is missing, and any banned word in it."""
    wanted = {"title": title, "price": f"{price} ₪", "inside": "מה יש בפנים",
              "for whom": "למי זה מתאים", "refund": texts.REFUND}
    problems = [f"missing {name}" for name, needle in wanted.items() if needle not in text]
    return problems + [f"banned: {word}" for word in texts.BANNED if word in text]


def word_count(text):
    return len(text.split())


def repo_problems(folder):
    """Secrets, scratch paths or built files that must never sit in the public code folder."""
    problems = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for name in files:
            path = os.path.join(root, name)
            relative = os.path.relpath(path, folder)
            if name.endswith(_PRODUCT_FILES):
                problems.append((relative, "built file inside the code folder"))
            if not name.endswith(_TEXT_FILES):
                continue
            with open(path, encoding="utf-8") as handle:
                for number, line in enumerate(handle, start=1):
                    labels = [label for label, pattern in _SECRETS if pattern.search(line)]
                    if any(_looks_random(run) for run in _LONG_RUN.findall(line)):
                        labels.append("token-like string")
                    problems += [(f"{relative}:{number}", label) for label in labels]
    return problems


def _looks_random(run):
    """A long run that mixes digits with both letter cases, or is pure hex: a key, not a name."""
    mixed = any(ch.isdigit() for ch in run) and any(ch.islower() for ch in run) \
        and any(ch.isupper() for ch in run)
    return mixed or bool(re.fullmatch(r"[0-9a-fA-F]+", run))
