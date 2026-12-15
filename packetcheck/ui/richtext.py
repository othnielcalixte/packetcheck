"""Display only: turns plain review text into structured, highlighted HTML for the UI.

Nothing is added, removed or reworded. The text is only:
  - split where it already breaks (blank lines, "- " bullets, sentence ends),
  - laid out as a lead sentence followed by bullets, the way a chat answer reads,
  - given small "chips" for things the eye looks for: issue ids (I04), file names,
    dates, revisions (Rev D), part/record ids (PC-245, CMM-02) and decimal values (1.21).

Everything is HTML-escaped FIRST, so text from a document or the model can never inject HTML.
No Streamlit import here, so the tests can check it offline.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

esc = lambda x: html.escape(str(x or ""))  # noqa: E731

# colour names used by style.css (.t-red, .t-orange ...)
SEVERITY_TONE = {"critical": "red", "major": "orange", "minor": "blue"}
STATUS_TONE = {"closed": "green", "needs_human": "purple"}
VERDICT_TONE = {"not_ready": "red", "ready_with_minor_fixes": "orange", "ready": "green"}


def issue_tone(severity: str, status: str) -> str:
    """Closed issues are green, needs-a-human purple, open ones take their severity colour."""
    return STATUS_TONE.get(status) or SEVERITY_TONE.get(severity, "ink")


# document cards: a colour per family of document, and short letters for the badge
DOC_FAMILY = {
    "drawing": "design",
    "process_flow": "process", "pfmea": "process", "control_plan": "process",
    "work_instruction": "process", "procedure": "process", "training": "process",
    "msa": "measurement", "dimensional_results": "measurement", "capability_study": "measurement",
    "calibration": "measurement",
    "material_cert": "material",
    "iq": "validation", "oq_protocol": "validation", "oq_report": "validation",
    "pq_protocol": "validation", "pq_report": "validation", "test_report": "validation",
}  # anything else (cover letter, checklist, PSW, change request, deviation, other): "admin"
FAMILY_TONE = {"design": "blue", "process": "purple", "measurement": "cyan", "material": "orange",
               "validation": "green", "admin": "slate"}
DOC_ABBR = {"cover_letter": "CL", "ppap_checklist": "CHK", "psw": "PSW", "drawing": "DWG",
            "process_flow": "PF", "pfmea": "FMEA", "control_plan": "CP", "msa": "MSA",
            "dimensional_results": "DIM", "capability_study": "CPK", "material_cert": "MAT", "iq": "IQ",
            "oq_protocol": "OQP", "oq_report": "OQR", "pq_protocol": "PQP", "pq_report": "PQR",
            "calibration": "CAL", "training": "TRN", "work_instruction": "WI", "procedure": "SOP",
            "change_request": "CR", "deviation": "DEV", "test_report": "TST"}


def doc_style(doc_type: str) -> tuple[str, str, str]:
    """(tone, family, badge letters) for a document type."""
    family = DOC_FAMILY.get(doc_type, "admin")
    return FAMILY_TONE[family], family, DOC_ABBR.get(doc_type, "DOC")


@dataclass
class Context:
    """What the highlighter knows about this packet."""

    files: list[str] = field(default_factory=list)  # exact file names to chip
    issues: dict[str, tuple[str, str]] = field(default_factory=dict)  # id -> (tone, hover text)


# ------------------------------------------------------------------------------ sentences
# words that end with a dot but don't end a sentence ("R. Patel", "e.g. the", "Rev. C")
_ABBREV = {"e.g", "i.e", "vs", "no", "nos", "rev", "approx", "ref", "fig", "etc", "mr", "ms",
           "mrs", "dr", "inc", "ltd", "co", "st", "min", "max", "nom", "qty", "dept", "sec", "para"}
# a single letter after these words is a label ("Rev D.", "Level B."), not an initial ("R. Patel")
_LETTER_LABELS = {"rev", "revision", "level", "grade", "class", "type", "zone", "step", "section",
                  "appendix", "annex", "part", "sheet", "table", "figure", "option", "phase", "line",
                  "cell", "row", "column", "tool", "press", "lot", "item", "plan", "version"}
_END = re.compile(r"[.!?][\"”’')\]]*\s+")


def sentences(text: str) -> list[str]:
    """Split a paragraph at sentence ends. Joining the pieces with spaces gives the text back."""
    text = (text or "").strip()
    out, start = [], 0
    for m in _END.finditer(text):
        nxt = text[m.end(): m.end() + 1]
        if not (nxt.isupper() or nxt.isdigit() or nxt in "\"“'(["):
            continue  # "3.27 (limit" or "ok. then": not a new sentence
        if text[m.start()] == ".":
            words = text[start: m.start()].split()
            w = words[-1].lower().lstrip("(\"“'") if words else ""
            before = words[-2].lower().rstrip(".,:") if len(words) > 1 else ""
            initial = len(w) == 1 and w.isalpha() and before not in _LETTER_LABELS
            if initial or w in _ABBREV:
                continue  # an initial or an abbreviation
        out.append(text[start: m.end()].strip())
        start = m.end()
    if text[start:].strip():
        out.append(text[start:].strip())
    return out


# ------------------------------------------------------------------------------ blocks
_BULLET = re.compile(r"^\s*[-*•]\s+")
_NUMBERED = re.compile(r"^\s*\d{1,2}[.)]\s+")
_HEADING = re.compile(r"^\s*#{1,6}\s+")


def blocks(text: str) -> list[tuple[str, str]]:
    """Lines of the text as ("p" | "ul" | "ol" | "h", line). Explicit structure is kept."""
    items = []
    for line in (text or "").strip().splitlines():
        if not line.strip():
            continue
        if _BULLET.match(line):
            items.append(("ul", _BULLET.sub("", line).strip()))
        elif _NUMBERED.match(line):
            items.append(("ol", _NUMBERED.sub("", line).strip()))
        elif _HEADING.match(line):
            items.append(("h", _HEADING.sub("", line).strip()))
        else:
            items.append(("p", line.strip()))
    return items


# ------------------------------------------------------------------------------ chips
_GENERIC_FILE = r"(?<![\w.-])[\w][\w.\-]*\.(?:pdf|docx?|xlsx?|xlsm|csv|txt|md|msg|pptx?)(?![\w-])"
_DATE = r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?\b"
_REF = r"\b[IX]\d{2,3}\b"
_REV = r"\bRev\.? ?[A-Z0-9]{1,2}\b"
_ID = r"\b[A-Z]{1,5}-(?=[A-Z0-9-]*\d)[A-Z0-9]+(?:-[A-Z0-9]+)*\b|\b\d{3,}-\d{3,}\b"
_NUM = r"(?<![\w.])\d+\.\d+(?![\w.]*\w)"


def _token_re(files: list[str]) -> re.Pattern:
    known = sorted({esc(f) for f in files if f}, key=len, reverse=True)
    parts = []
    if known:
        parts.append(r"(?P<file>(?<![\w.-])(?:" + "|".join(map(re.escape, known)) + r")(?![\w-]))")
    parts += [f"(?P<gfile>{_GENERIC_FILE})", f"(?P<date>{_DATE})", f"(?P<ref>{_REF})",
              f"(?P<rev>{_REV})", f"(?P<id>{_ID})", f"(?P<num>{_NUM})"]
    return re.compile("|".join(parts))


_cache: dict[tuple, re.Pattern] = {}


def inline(text: str, ctx: Context | None = None) -> str:
    """Escaped text with chips. Also honours **bold** and `code` if the model used them."""
    ctx = ctx or Context()
    key = tuple(sorted(set(ctx.files)))
    rx = _cache.get(key) or _cache.setdefault(key, _token_re(ctx.files))

    def chip(m: re.Match) -> str:
        kind, s = m.lastgroup, m.group(0)
        if kind in ("file", "gfile"):
            return f'<span class="pc-file">{s}</span>'
        if kind == "date":
            return f'<span class="pc-date">{s}</span>'
        if kind == "ref":
            tone, hover = ctx.issues.get(s, ("slate", ""))
            title = f' title="{esc(hover)}"' if hover else ""
            return f'<span class="pc-ref t-{tone}"{title}>{s}</span>'
        if kind == "num":
            return f'<b class="pc-num">{s}</b>'
        return f'<span class="pc-val">{s}</span>'  # rev, id

    out = rx.sub(chip, esc(text))
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", out)


# ------------------------------------------------------------------------------ layouts
def structured(text: str, ctx: Context | None = None, min_bullets: int = 3, lead: bool = True) -> str:
    """Chat-style layout of a piece of text: a lead sentence, then bullets.
    Short text (fewer than `min_bullets` sentences) stays one paragraph."""
    items = blocks(text)
    if not items:
        return '<p class="pc-p pc-empty">-</p>'
    html_parts, open_list = [], ""

    def close() -> None:
        nonlocal open_list
        if open_list:
            html_parts.append(f"</{open_list}>")
            open_list = ""

    for n, (kind, line) in enumerate(items):
        if kind in ("ul", "ol"):
            if open_list != kind:
                close()
                html_parts.append(f'<{kind} class="pc-bul{" pc-ol" if kind == "ol" else ""}">')
                open_list = kind
            html_parts.append(f"<li>{inline(line, ctx)}</li>")
            continue
        close()
        if kind == "h":
            html_parts.append(f'<div class="pc-label">{inline(line, ctx)}</div>')
            continue
        sents = sentences(line)
        if n == 0 and lead and len(sents) >= min_bullets:
            html_parts.append(f'<p class="pc-lead">{inline(sents[0], ctx)}</p><ul class="pc-bul">')
            html_parts += [f"<li>{inline(s, ctx)}</li>" for s in sents[1:]]
            html_parts.append("</ul>")
        elif n == 0 and lead and len(items) > 1:
            html_parts.append(f'<p class="pc-lead">{inline(line, ctx)}</p>')
        else:
            html_parts.append(f'<p class="pc-p">{inline(line, ctx)}</p>')
    close()
    return "".join(html_parts)


_BATCH = re.compile(r"^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}) (cross-check|batch \d+)(?: \((.*)\))?: (.*)$")


def _change_tone(change: str) -> str:
    if change.startswith("closed"):
        return "green"
    if "needs a human" in change:
        return "purple"
    return "ink" if change.startswith("opened") else "slate"


def timeline(lines: list[str], ctx: Context | None = None) -> str:
    """The story's batch log ("<time> batch 2 (files): opened I15, closed I03") as a timeline.
    A line that doesn't have that shape is shown as it is."""
    items = []
    for line in lines:
        m = _BATCH.match(line)
        if not m:
            items.append(f'<li><div class="pc-tl-text">{inline(line, ctx)}</div></li>')
            continue
        day, hm, label, names, changes = m.groups()
        files = f'<div class="pc-tl-files">{inline(names, ctx)}</div>' if names else ""
        chips = "".join(
            f'<span class="pc-change t-{_change_tone(c)}">{inline(c, ctx)}</span>'
            for c in changes.split(", ")
        )
        items.append(
            f'<li><div class="pc-tl-head"><b>{esc(label)}</b><span class="pc-date">{day} {hm}</span></div>'
            f'{files}<div class="pc-tl-chg">{chips}</div></li>'
        )
    return f'<ol class="pc-tl">{"".join(items)}</ol>'


_HIST = re.compile(r"^(\d{4}-\d{2}-\d{2}|batch \d+|cross-check):\s+(.*)$", re.S)


def history(lines: list[str], ctx: Context | None = None) -> str:
    """An issue's history ("2026-11-18: found by the cross-check (X01)") as a small timeline."""
    items = []
    for line in lines:
        m = _HIST.match(line)
        head = f'<span class="pc-tl-when">{esc(m.group(1))}</span>' if m else ""
        items.append(f'<li>{head}<span class="pc-tl-text">{inline(m.group(2) if m else line, ctx)}</span></li>')
    return f'<ol class="pc-tl pc-tl-sm">{"".join(items)}</ol>'
