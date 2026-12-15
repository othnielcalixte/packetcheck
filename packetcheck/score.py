"""
Step 5: score a review story against the answer key. Plain Python, no AI, so the score itself
can be trusted.

For every planted error we look for the story issue that matches it best:
  1. same file: the issue points at the error's file (in its evidence or "where")
  2. same values: at least half of the IDs, decimal numbers, dates, "Rev X" and "step N" in the
     error's found_value + description appear in the issue (3.270 counts as equal to 3.27).
     If the error has such values, sharing words is NOT enough (a step-80 issue must not count
     as catching a step-50 error).
  3. same words: only for errors with no values at all (e.g. "blank" signature), at least half
     of the key words of the error's description appear in the issue

Results per planted error: CAUGHT (open or needs-human issue), CAUGHT THEN CLOSED (counts as
missed), ONLY FLAGGED UNREADABLE (counts as missed), or MISSED. Severity is compared too.

Two rules keep the score honest:
  - an issue that only says "this file/page can't be read" never catches an error, even if it
    names the right values while describing the change. Saying "I couldn't read it" is useful,
    but it is not finding the problem.
  - for an error about a WRONG value (not something missing), the issue must name that wrong
    value (the key's found_value). Sharing only the spec limits from the description is not a
    catch: "the chart is only a photo, no data given" mentions 1.15-1.25 but never saw 1.263.
  - when several issues match, the one naming more of the wrong value wins; if that ties, an open
    issue, then the right severity, then overall overlap decide. The others are listed under
    "also matched", so nothing is hidden. Story issues that match no planted error are
"extra — review": not necessarily wrong (the key lists only what was planted), so a person
looks at them instead of calling them false alarms.

Every story-<model>.json in the review folder is scored, so models can be compared side by side.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from .schemas import Issue, Story
from .verify import norm

_STOP = set("""the and for with from that this not but are was were has have its into than then
there their they what when which while also only every other each such been being does about
should would could under over same file document documents page sheet row column packet""".split())
_ID = re.compile(r"\b(?:[A-Z]{1,6}-\d[\w-]*|\d{3,}-\d{3,}[\w-]*)\b")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_DEC = re.compile(r"(?<![\d.])\d+\.\d+(?![\d.])")
_REV = re.compile(r"\brev(?:ision)?\.?\s*([A-Z0-9]{1,2})\b", re.I)
_STEP = re.compile(r"\bsteps?\s+(\d{1,4})\b", re.I)
# An issue whose title, or the start of its "what", says the content could not be read.
_UNREADABLE = re.compile(
    r"unreadable|illegible|not legible|(?:can ?not|can't|could ?not|couldn't) be read|"
    r"no (?:extractable |readable )?text|image[- ]only|ocr (?:is )?not supported|scanned image",
    re.I)


# Errors about something absent: their found_value describes what IS there, so it can't be required.
_ABSENCE = {"missing_document", "missing_approval", "incomplete_traceability"}


class ErrorResult(BaseModel):
    id: str
    severity: str
    what: str
    status: str               # caught | caught_then_closed | unreadable_only | missed
    issue_id: str = ""
    issue_title: str = ""
    issue_severity: str = ""
    issue_source: str = ""    # crosscheck | review
    severity_match: bool = False
    match_reason: str = ""
    also_matched: list[str] = []   # other issues that matched the same values (ids)


class Extra(BaseModel):
    issue_id: str
    severity: str
    status: str
    source: str
    title: str


class ModelScore(BaseModel):
    model: str
    story_file: str
    story_updated: str
    caught: int
    total: int
    severity_right: int
    verdict: str
    expected_verdict: str
    verdict_right: bool
    errors: list[ErrorResult]
    extras: list[Extra]


class ScoreReport(BaseModel):
    packet: str
    key_file: str
    created: str
    scores: list[ModelScore]


# =========================================================================== matching
def _signals(text: str) -> tuple[set[str], set[float], set[str]]:
    """IDs + dates + revisions (as strings), decimal numbers (as floats), upper-case words."""
    ids = {m.upper() for m in _ID.findall(text)} | set(_DATE.findall(text))
    ids |= {f"REV {m.upper()}" for m in _REV.findall(text)}
    ids |= {f"STEP {m}" for m in _STEP.findall(text)}
    nums = {float(x) for x in _DEC.findall(text)}
    caps = {w for w in re.findall(r"\b[A-Z]{4,}\b", text)} - {"FILE", "WITH", "PRESENT"}
    return ids, nums, caps


def _words(text: str) -> set[str]:
    words = set(re.findall(r"[a-z]{4,}", text.lower())) - _STOP
    words |= {w.lower() for w in re.findall(r"\b[A-Z]{2,3}\b", text)}  # QA, OQ, PQ, CMM ...
    return words


def _issue_text(i: Issue) -> str:
    return " ".join([i.title, i.what, i.why, *(e.quote for e in i.evidence)])


def _issue_files(i: Issue) -> set[str]:
    return {e.file for e in i.evidence} | {w.split(": ", 1)[0] for w in i.where}


def is_unreadable_issue(issue: Issue) -> bool:
    """True when the issue's claim is "this could not be read", not a finding about the content."""
    return bool(_UNREADABLE.search(f"{issue.title} {issue.what[:160]}"))


def match_strength(err: dict, issue: Issue) -> tuple[float, float, float, str]:
    """(wrong value named, value score, word score, reason). value 0 and words 0 = no match.

    named: share of the key's found_value (the wrong value) that the issue names (0 for errors
    about something missing). value: share of the error's IDs / numbers / dates / revisions found
    in the issue (counts only when the error has such values, and only from 0.5 up).
    words: share of the error's key words.
    """
    if err["file"] not in _issue_files(issue):
        return 0.0, 0.0, 0.0, ""
    text = _issue_text(issue)
    up = text.upper().replace("REVISION", "REV")
    ids, nums, caps = _signals(f"{err.get('found_value', '')} {err.get('what', '')}")
    have_nums = {float(x) for x in _DEC.findall(text)}
    hits = [x for x in ids if re.search(r"\b" + re.escape(x).replace(r"\ ", r"\s*") + r"\b", up)]
    hits += [f"{n:g}" for n in nums if any(abs(n - h) < 1e-9 for h in have_nums)]
    hits += [c for c in caps if c in up]
    total = len(ids) + len(nums) + len(caps)
    want = _words(err.get("what", ""))
    shared = len(want & _words(text))
    words = shared / len(want) if want else 0.0
    if total:
        value = len(hits) / total
        named_share = 0.0
        wrong = _signals(err.get("found_value", ""))
        if err.get("category") not in _ABSENCE and any(wrong):
            named = [x for x in wrong[0] if x in hits] + [x for x in wrong[2] if x in hits]
            named += [n for n in wrong[1] if f"{n:g}" in hits]
            if not named:            # never names the wrong value itself
                return 0.0, 0.0, 0.0, ""
            named_share = len(named) / sum(len(w) for w in wrong)
        if value >= 0.5:
            return named_share, value, words, f"values {', '.join(sorted(hits))} ({len(hits)}/{total})"
        return 0.0, 0.0, 0.0, ""
    if words >= 0.5:
        return 0.0, 0.0, words, f"{shared}/{len(want)} key words"
    return 0.0, 0.0, 0.0, ""


def score_story(story: Story, key: dict, story_file: str = "") -> ModelScore:
    rank = {"open": 0, "needs_human": 0, "closed": 1}
    results, used = [], set()
    for err in key["planted_errors"]:
        real, unreadable = [], []        # matching issues: real findings / "can't read it" issues
        for i in story.issues:
            named, value, words, reason = match_strength(err, i)
            if value or words:
                # prefer: names more of the wrong value, then not closed, then the right severity,
                # then more shared values, then more shared words
                order = (round(named, 3), -rank.get(i.status, 1), i.severity == err["severity"],
                         round(value, 3), words)
                (unreadable if is_unreadable_issue(i) else real).append((order, reason, i))
        if not real and not unreadable:
            results.append(ErrorResult(id=err["id"], severity=err["severity"], what=err["what"],
                                       status="missed"))
            continue
        pool = sorted(real or unreadable, key=lambda c: c[0], reverse=True)
        _, why, i = pool[0]
        used.add(i.id)
        status = ("unreadable_only" if not real else
                  "caught_then_closed" if i.status == "closed" else "caught")
        results.append(ErrorResult(
            id=err["id"], severity=err["severity"], what=err["what"], status=status,
            issue_id=i.id, issue_title=i.title, issue_severity=i.severity, issue_source=i.source,
            severity_match=i.severity == err["severity"], match_reason=why,
            also_matched=[c[2].id for c in pool[1:]],
        ))
    extras = [Extra(issue_id=i.id, severity=i.severity, status=i.status, source=i.source, title=i.title)
              for i in story.issues if i.id not in used and i.status != "closed"]
    caught = [r for r in results if r.status == "caught"]
    expected = key.get("expected_verdict", "").strip().lower().replace(" ", "_")
    return ModelScore(
        model=story.model, story_file=story_file, story_updated=story.updated,
        caught=len(caught), total=len(results),
        severity_right=sum(1 for r in caught if r.severity_match),
        verdict=story.verdict, expected_verdict=expected,
        verdict_right=bool(expected) and story.verdict == expected,
        errors=results, extras=extras,
    )


# =========================================================================== files + report
def find_key(folder: Path, key: str | None) -> Path:
    """The answer key must live OUTSIDE the packet folder (the model must never see it)."""
    if key:
        path = Path(key).expanduser()
    else:   # answer_key_<packet>.json next to the packet if there is one, else answer_key.json
        own = folder.parent / f"answer_key_{folder.name}.json"
        path = own if own.exists() else folder.parent / "answer_key.json"
    if not path.exists():
        raise FileNotFoundError(f"No answer key at {path}. Pass one with --key.")
    if folder.resolve() in path.resolve().parents:
        raise ValueError(f"{path} is inside the packet folder. Move it out: the model must never read it.")
    return path


def score_folder(out_dir: Path, key_path: Path, packet: str) -> ScoreReport:
    key = json.loads(key_path.read_text(encoding="utf-8"))
    scores = []
    for p in sorted(out_dir.glob("story-*.json")):
        story = Story.model_validate_json(p.read_text(encoding="utf-8"))
        scores.append(score_story(story, key, p.name))
    return ScoreReport(packet=packet, key_file=str(key_path),
                       created=datetime.now().isoformat(timespec="seconds"), scores=scores)


def score_markdown(r: ScoreReport) -> str:
    label = {"caught": "CAUGHT", "caught_then_closed": "CAUGHT, THEN CLOSED",
             "unreadable_only": "ONLY FLAGGED UNREADABLE", "missed": "MISSED"}
    verdict = lambda v: v.replace("_", " ").upper() if v else "?"
    out = [f"# Score: {r.packet}", "",
           f"Story issues compared to `{Path(r.key_file).name}` (plain Python, no AI). {r.created}.", ""]
    if not r.scores:
        return "\n".join(out + ["No stories yet. Run `python -m packetcheck review` first.", ""])
    out += ["| Model | Caught | Severity right | Missed | Extra — review | Verdict |",
            "|---|---|---|---|---|---|"]
    for s in r.scores:
        out.append(f"| {s.model} | **{s.caught}/{s.total}** | {s.severity_right}/{s.caught} | "
                   f"{s.total - s.caught} | {len(s.extras)} | {verdict(s.verdict)} "
                   f"{'✓' if s.verdict_right else '✗ expected ' + verdict(s.expected_verdict)} |")
    out.append("")
    for s in r.scores:
        out += [f"## {s.model}", "", f"Story: `{s.story_file}` (updated {s.story_updated})", "",
                "| Error | Result | Story issue | Found by | Severity (key → story) | Matched on |",
                "|---|---|---|---|---|---|"]
        for e in s.errors:
            sev = f"{e.severity} → {e.issue_severity}" + ("" if e.severity_match or not e.issue_id else " ⚠")
            src = {"crosscheck": "cross-check", "review": "model"}.get(e.issue_source, "")
            issue = f"{e.issue_id} {e.issue_title}".replace("|", "\\|") if e.issue_id else "-"
            out.append(f"| {e.id} | {label[e.status]} | {issue} | {src} | "
                       f"{sev if e.issue_id else e.severity} | {e.match_reason or '-'}"
                       f"{' (also matched: ' + ', '.join(e.also_matched) + ')' if e.also_matched else ''} |")
        missed = [e for e in s.errors if e.status != "caught"]
        if missed:
            out += ["", "**Missed:**"] + [f"- {e.id}: {e.what}" for e in missed]
        out += ["", f"**Extra — review ({len(s.extras)}):** story issues that match no planted error. "
                "Not necessarily wrong: the key lists only what was planted.", ""]
        out += [f"- {x.issue_id} [{x.severity}, {x.status.replace('_', ' ')}, "
                f"{'cross-check' if x.source == 'crosscheck' else 'model'}] {x.title}" for x in s.extras]
        out.append("")
    return "\n".join(out)
