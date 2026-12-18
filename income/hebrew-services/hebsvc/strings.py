"""App string files: extract to a translation sheet, re-insert translations, check placeholders.

Formats: JSON (nested or flat; i18next / Flutter ARB style), Android res/values/strings.xml
(string, plurals, string-array; translatable="false" is skipped) and iOS .strings
(UTF-8 or UTF-16). The structure, order, comments and every untranslated entry of the
template file are kept; only the values that have a target in the sheet change.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field

from lxml import etree

from . import bidi

# ------------------------------------------------------------------ placeholders

_PRINTF = r"%(?:\d+\$)?[-+0#]*\d*(?:\.\d+)?(?:hh|h|ll|l|L|z|j|t|q)?[diouxXeEfFgGcsSpaA@]|%%"
_PATTERNS = [
    r"\{\{\s*[\w.\-]+\s*\}\}",          # {{name}} i18next / Handlebars
    r"\$\{[\w.\-]+\}",                   # ${name}
    r"%\{[\w.\-]+\}",                    # %{name} Ruby / Rails
    r"\{[\w.\-]+\s*,",                   # {count, plural ...  (ICU message head)
    r"\{[\w.\-]*\}",                     # {name} {0} {}
    r"\$t\([^)]*\)",                     # $t(key) i18next nesting
    _PRINTF,                             # %s %d %1$s %1$d %@ %.2f %lld %%
    r"</?[A-Za-z][\w:.-]*(?:\s+[^<>]*?)?/?>",  # <b> </b> <a href="..."> <br/> <xliff:g ...>
    r"\\[nt]",                           # escaped newline / tab as written in the file
    r"\n",                               # real newline
]
TOKEN_RE = re.compile("|".join(f"(?:{p})" for p in _PATTERNS))
_NONPOS_PRINTF = re.compile(r"%(?!\d+\$)(?!%)[-+0#]*\d*(?:\.\d+)?(?:hh|h|ll|l|L|z|j|t|q)?[diouxXeEfFgGcsSpaA@]")


def tokens(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", t) for t in TOKEN_RE.findall(text or "")]


@dataclass
class PlaceholderResult:
    key: str
    missing: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.missing and not self.extra

    def __str__(self) -> str:
        parts = []
        if self.missing:
            parts.append("missing " + ", ".join(self.missing))
        if self.extra:
            parts.append("unexpected " + ", ".join(self.extra))
        parts.extend(self.warnings)
        return f"{self.key}: " + ("; ".join(parts) if parts else "ok")


def check_placeholders(source: str, target: str, key: str = "", allow: str = "") -> PlaceholderResult:
    """Every placeholder, tag and escape in the source must appear in the target the same
    number of times, written exactly the same. A renamed placeholder shows up as one
    missing plus one unexpected token. `allow` lists tokens (space separated) that the
    translator left out on purpose, for example %d in a Hebrew dual form such as
    "two days"; they are reported as a note, not as a problem."""
    res = PlaceholderResult(key=key)
    if not (target or "").strip():
        res.warnings.append("no translation")
        return res
    src, tgt = Counter(tokens(source)), Counter(tokens(target))
    missing = src - tgt
    for tok in (allow or "").split():
        if missing.get(tok):
            missing[tok] -= 1
            res.warnings.append(f"{tok} left out on purpose (allow column)")
    res.missing = sorted((+missing).elements())
    res.extra = sorted((tgt - src).elements())
    if len(_NONPOS_PRINTF.findall(source)) >= 2:
        res.warnings.append("two or more %s-style placeholders without positions: if the Hebrew word order "
                            "differs, ask the developer for numbered ones (%1$s, %2$s)")
    if target.strip() == source.strip() and bidi.latin_count(source) > 3:
        res.warnings.append("target is identical to source")
    open_tags = Counter(t for t in tokens(target) if t.startswith("<") and not t.startswith("</") and not t.endswith("/>"))
    close_tags = Counter("<" + t[2:] for t in tokens(target) if t.startswith("</"))
    for tag, n in open_tags.items():
        name = re.match(r"<([\w:.-]+)", tag).group(1)
        closes = sum(v for k, v in close_tags.items() if k.startswith("<" + name + ">"))
        if name.lower() not in ("br", "img") and closes < n:
            res.warnings.append(f"tag <{name}> is not closed")
    return res


# ------------------------------------------------------------------ entries

@dataclass
class Entry:
    key: str
    source: str
    note: str = ""


def detect_format(path: str) -> str:
    low = path.lower()
    if low.endswith((".json", ".arb")):
        return "json"
    if low.endswith(".xml"):
        return "android"
    if low.endswith(".strings"):
        return "ios"
    raise ValueError(f"unknown string file type: {path}")


def _read_text(path: str) -> tuple[str, str]:
    with open(path, "rb") as f:
        raw = f.read()
    for bom, enc in ((b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"), (b"\xef\xbb\xbf", "utf-8-sig")):
        if raw.startswith(bom):
            return raw.decode(enc), enc
    return raw.decode("utf-8"), "utf-8"


# ---------------- JSON

def _flatten(node, prefix: str, out: list):
    if isinstance(node, dict):
        for k, v in node.items():
            _flatten(v, f"{prefix}.{k}" if prefix else str(k), out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _flatten(v, f"{prefix}[{i}]", out)
    elif isinstance(node, str):
        out.append((prefix, node))


def _json_extract(path: str) -> list[Entry]:
    data = json.loads(_read_text(path)[0])
    flat: list = []
    _flatten(data, "", flat)
    keys = [k for k, _ in flat]
    if len(keys) != len(set(keys)):
        raise ValueError("two JSON paths flatten to the same key")
    entries = []
    for k, v in flat:
        if k.split(".")[-1].startswith("@"):  # ARB metadata (@key, @@locale): not user-facing
            continue
        entries.append(Entry(k, v.replace("\n", "\\n")))
    return entries


def _json_insert(path: str, targets: dict[str, str], out_path: str) -> int:
    text, _enc = _read_text(path)
    data = json.loads(text)
    count = 0

    def walk(node, prefix):
        nonlocal count
        if isinstance(node, dict):
            for k in list(node.keys()):
                key = f"{prefix}.{k}" if prefix else str(k)
                if isinstance(node[k], str):
                    if key in targets and targets[key].strip():
                        node[k] = targets[key].replace("\\n", "\n")
                        count += 1
                else:
                    walk(node[k], key)
        elif isinstance(node, list):
            for i in range(len(node)):
                key = f"{prefix}[{i}]"
                if isinstance(node[i], str):
                    if key in targets and targets[key].strip():
                        node[i] = targets[key].replace("\\n", "\n")
                        count += 1
                else:
                    walk(node[i], key)

    walk(data, "")
    if isinstance(data, dict) and "@@locale" in data:
        data["@@locale"] = "he"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return count


# ---------------- Android

_ANDROID_UNESC = [("\\'", "'"), ('\\"', '"'), ("\\@", "@"), ("\\?", "?")]


def _inner_xml(el) -> str:
    s = etree.tostring(el, encoding="unicode", with_tail=False)
    s = re.sub(r"^<[^>]+?>", "", s, count=1)
    s = re.sub(r"</[^>]+>$", "", s)
    return "" if s.endswith("/>") and el.text is None and len(el) == 0 else s


def _android_unescape(s: str) -> str:
    for a, b in _ANDROID_UNESC:
        s = s.replace(a, b)
    return s


def _android_escape(s: str) -> str:
    s = re.sub(r"(?<!\\)'", r"\\'", s)
    # double quotes are only escaped outside tags, so <a href="..."> stays valid XML
    parts = re.split(r"(<[^<>]+>)", s)
    s = "".join(p if p.startswith("<") else re.sub(r'(?<!\\)"', r'\\"', p) for p in parts)
    if s[:1] in ("@", "?"):
        s = "\\" + s
    return s


def _android_items(root):
    for el in root:
        if not isinstance(el.tag, str) or el.get("translatable") == "false":
            continue
        name = el.get("name")
        if el.tag == "string":
            yield name, el
        elif el.tag == "plurals":
            for it in el.findall("item"):
                yield f"{name}#{it.get('quantity')}", it
        elif el.tag == "string-array":
            for i, it in enumerate(el.findall("item")):
                yield f"{name}[{i}]", it


def _android_parse(path: str):
    parser = etree.XMLParser(strip_cdata=False, remove_blank_text=False)
    return etree.parse(path, parser)


def _android_extract(path: str) -> list[Entry]:
    tree = _android_parse(path)
    out = []
    for key, el in _android_items(tree.getroot()):
        val = _android_unescape(_inner_xml(el))
        if val.startswith("@string/") or val.startswith("@android:"):
            continue
        out.append(Entry(key, val))
    return out


def _set_inner(el, xml_fragment: str, nsmap: dict) -> None:
    ns_decl = " ".join(f'xmlns:{p}="{u}"' for p, u in nsmap.items() if p)
    try:
        frag = etree.fromstring(f"<x {ns_decl}>{xml_fragment}</x>")
    except etree.XMLSyntaxError:
        safe = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", xml_fragment)
        frag = etree.fromstring(f"<x {ns_decl}>{safe}</x>")
    for child in list(el):
        el.remove(child)
    el.text = frag.text
    for child in frag:
        el.append(child)


def _android_insert(path: str, targets: dict[str, str], out_path: str) -> int:
    tree = _android_parse(path)
    root = tree.getroot()
    count = 0
    for key, el in _android_items(root):
        t = targets.get(key, "")
        if not t.strip():
            continue
        _set_inner(el, _android_escape(t), root.nsmap)
        count += 1
    tree.write(out_path, encoding="utf-8", xml_declaration=True)
    return count


# ---------------- iOS

_IOS_PAIR = re.compile(r'"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)"\s*;', re.S)
_IOS_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)


def _ios_spans(text: str):
    """(key, value, value_start, value_end) outside comments."""
    masked = _IOS_COMMENT.sub(lambda m: " " * len(m.group(0)), text)
    for m in _IOS_PAIR.finditer(masked):
        yield m.group(1), text[m.start(2):m.end(2)], m.start(2), m.end(2)


def _ios_extract(path: str) -> list[Entry]:
    text, _ = _read_text(path)
    return [Entry(k, v.replace('\\"', '"')) for k, v, _s, _e in _ios_spans(text)]


def _ios_insert(path: str, targets: dict[str, str], out_path: str) -> int:
    text, enc = _read_text(path)
    pieces, last, count = [], 0, 0
    for k, _v, s, e in _ios_spans(text):
        t = targets.get(k, "")
        if not t.strip():
            continue
        pieces.append(text[last:s])
        pieces.append(re.sub(r'(?<!\\)"', '\\"', t.replace("\n", "\\n")))
        last = e
        count += 1
    pieces.append(text[last:])
    with open(out_path, "w", encoding="utf-16" if enc == "utf-16" else "utf-8") as f:
        f.write("".join(pieces))
    return count


# ------------------------------------------------------------------ public API

def extract(path: str) -> list[Entry]:
    return {"json": _json_extract, "android": _android_extract, "ios": _ios_extract}[detect_format(path)](path)


def insert(template_path: str, targets: dict[str, str], out_path: str) -> int:
    """Write out_path from the template with targets filled in; returns how many values
    were replaced. Keys missing from targets keep the template value."""
    fn = {"json": _json_insert, "android": _android_insert, "ios": _ios_insert}[detect_format(template_path)]
    return fn(template_path, targets, out_path)


def to_rows(entries: list[Entry], targets: dict[str, str] | None = None) -> list[dict]:
    targets = targets or {}
    return [{"key": e.key, "source": e.source, "target": targets.get(e.key, ""), "note": e.note} for e in entries]


def check_rows(rows: list[dict]) -> list[PlaceholderResult]:
    return [check_placeholders(r.get("source", ""), r.get("target", ""), r.get("key", ""), r.get("allow", "") or "")
            for r in rows]
