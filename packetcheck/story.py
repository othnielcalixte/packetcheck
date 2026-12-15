"""
Step 4: the review story. The model reads the fact cards a few at a time and keeps a running
story, the way Frantz used to feed a chatbot 3 documents at a time:
  what's going on / what part is changing / what's driving it / does it make sense /
  deliverables / issues (opened and closed as files arrive) / verdict / questions for the supplier

Division of labour, so nothing important depends on the model's memory:
  - the MODEL writes the narrative, judges the documents' concerns, opens issues, proposes closes,
    writes questions and a verdict. It returns only an update per batch (StoryUpdate).
  - the CODE keeps the books: it merges updates, numbers issues, never loses one, quote-checks
    every new issue and every "closed by" proof, owns the cross-check issues, lists
    deliverables, and guards the verdict (an open critical/major issue always means Not ready).

Incremental: story.json remembers which files (by fingerprint) were reviewed. Adding files later
reviews only the new ones and continues the same story.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from .crosscheck import SEVERITY_ORDER, Missing, role_of
from .llm import ModelClient
from .prompts import STORY_PROMPT_VERSION, STORY_SYSTEM, STORY_USER
from .reader import DocText
from .schemas import (
    VERDICTS,
    CrosscheckReport,
    Evidence,
    Finding,
    Issue,
    MissingDoc,
    ReviewedFile,
    StoredCard,
    Story,
    StoryUpdate,
)
from .verify import check_quote, norm

VERDICT_LABEL = {"ready": "Ready", "ready_with_minor_fixes": "Ready with minor fixes",
                 "not_ready": "Not ready"}
CHECK_TITLE = {
    "part_numbers": "Part number problem", "revision": "Wrong revision referenced",
    "material": "Wrong material", "specs": "Spec doesn't match drawing",
    "measurements": "Out-of-tolerance result", "capability": "Capability below requirement",
    "calibration": "Equipment used past calibration due", "dates": "Record dated after submission",
    "deliverables": "Missing document", "pfmea_coverage": "Process step not in PFMEA",
}
# reading order: context first (what is this packet?), then design, process, evidence
ROLE_ORDER = ["cover_letter", "change_request", "psw", "ppap_checklist", "drawing", "process_flow",
              "pfmea", "control_plan", "msa", "dimensional_results", "capability_study",
              "material_cert", "iq", "oq_protocol", "oq_report", "pq_protocol", "pq_report",
              "calibration"]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def story_paths(out_dir: Path, slug: str) -> tuple[Path, Path]:
    return out_dir / f"story-{slug}.json", out_dir / f"story-{slug}.md"


def load_story(out_dir: Path, slug: str) -> Story | None:
    p = story_paths(out_dir, slug)[0]
    return Story.model_validate_json(p.read_text(encoding="utf-8")) if p.exists() else None


def save_story(story: Story, out_dir: Path, slug: str) -> Path:
    """story.md/.json = latest run; story-<model>.md/.json kept per model for comparing."""
    data, md = story.model_dump_json(indent=1), story_markdown(story)
    for stem in ("story", f"story-{slug}"):
        (out_dir / f"{stem}.json").write_text(data, encoding="utf-8")
        (out_dir / f"{stem}.md").write_text(md, encoding="utf-8")
    return out_dir / "story.md"


# =========================================================================== book-keeping
def _next_id(story: Story) -> str:
    nums = [int(i.id[1:]) for i in story.issues if i.id[1:].isdigit()]
    return f"I{max(nums, default=0) + 1:02d}"


def finding_key(f: Finding) -> str:
    """Stable across runs (the X01 numbers are not): which rule, and which places it points at."""
    return f.check + " | " + " | ".join(sorted(f.where))


def sync_crosscheck(story: Story, report: CrosscheckReport) -> list[str]:
    """Cross-check findings become issues owned by code: opened when found, closed when the
    cross-check no longer reports them (e.g. the missing file was added)."""
    log = []
    current = {finding_key(f): f for f in report.findings}
    existing = {i.key: i for i in story.issues if i.source == "crosscheck"}
    for key, f in current.items():
        title = f"{CHECK_TITLE.get(f.check, f.check)}: {f.evidence[0].file if f.evidence else ''}"
        fields = dict(severity=f.severity, title=title, what=f.what, why=f.why, where=f.where,
                      evidence=f.evidence, check=f.check)
        if key in existing:
            i = existing[key]
            for k, v in fields.items():
                setattr(i, k, v)
            if i.status == "closed":
                i.status, i.closed_by = "open", ""
                i.history.append(f"{_now()[:10]}: reopened, the cross-check finds it again")
        else:
            story.issues.append(Issue(id=_next_id(story), source="crosscheck", key=key,
                                      opened_in="cross-check", quote_check="verified",
                                      history=[f"{_now()[:10]}: found by the cross-check ({f.id})"],
                                      **fields))
            log.append(f"opened {story.issues[-1].id}")
    for key, i in existing.items():
        if key not in current and i.status != "closed":
            i.status = "closed"
            i.closed_by = f"the cross-check no longer finds it (run {report.created[:16]})"
            i.history.append(f"{_now()[:10]}: closed, the cross-check no longer finds it")
            log.append(f"closed {i.id}")
    return log


def _find_doc(name: str, docs: dict[str, DocText]) -> DocText | None:
    if name in docs:
        return docs[name]
    low = name.strip().lower()
    return next((d for n, d in docs.items() if n.lower() == low or n.lower().startswith(low)), None)


def _verify(file: str, location: str, quote: str, docs: dict[str, DocText]) -> tuple[str, str, str]:
    """-> (status, real file name, location where the quote was found)."""
    d = _find_doc(file, docs)
    if not d:
        return "unverified", file, location
    status, found_in = check_quote(quote, location, d.units)
    return status, d.file_name, (location if status == "verified" else found_in or location)


def _duplicate_of(story: Story, file: str, quote: str) -> Issue | None:
    """Same file, and one quote contains the other -> the model is repeating an existing issue."""
    q = norm(quote)
    if len(q) < 8:
        return None
    for i in story.issues:
        if i.status == "closed":
            continue
        for e in i.evidence:
            eq = norm(e.quote)
            if e.file == file and len(eq) >= 8 and (q in eq or eq in q):
                return i
    return None


def apply_update(story: Story, up: StoryUpdate, docs: dict[str, DocText], batch: int) -> list[str]:
    log = []
    for k in ("overview", "parts_changing", "change_driver", "change_makes_sense"):
        if getattr(up, k).strip():
            setattr(story, k, getattr(up, k).strip())

    for n in up.new_issues:
        status, file, loc = _verify(n.file, n.location, n.quote, docs)
        dup = _duplicate_of(story, file, n.quote) if status != "unverified" else None
        if dup:
            dup.history.append(f"batch {batch}: the model raised this again ('{n.title}'), merged")
            continue
        sev = n.severity.strip().lower()
        story.issues.append(Issue(  # no proof found -> a person checks it before it counts
            id=_next_id(story), source="review",
            status="needs_human" if status == "unverified" else "open",
            severity=sev if sev in SEVERITY_ORDER else "major", title=n.title.strip() or n.what[:60],
            what=n.what.strip(), why=n.why.strip(), where=[f"{file}: {loc}"],
            evidence=[Evidence(file=file, location=loc, quote=n.quote)], quote_check=status,
            opened_in=f"batch {batch}",
            history=[f"batch {batch}: opened" + ("; QUOTE NOT FOUND in the document" if status == "unverified" else "")],
        ))
        log.append(f"opened {story.issues[-1].id}")

    by_id = {i.id: i for i in story.issues}
    for ch in up.issue_changes:
        i = by_id.get(ch.issue_id.strip().upper())
        new = ch.new_status.strip().lower().replace(" ", "_")
        if not i or new not in ("open", "closed", "needs_human") or new == i.status:
            continue
        if i.source == "crosscheck":
            i.history.append(f"batch {batch}: the model suggested '{new}' ({ch.reason}); "
                             "cross-check issues are managed by code, so this was not applied")
            continue
        if new == "closed":
            status, file, loc = _verify(ch.file, ch.location, ch.quote, docs)
            if status == "unverified":
                i.status = "needs_human"
                i.history.append(f"batch {batch}: the model wanted to close it ({ch.reason}), but its "
                                 f"proof quote was not found in {ch.file or 'the documents'}: a person must check")
                log.append(f"{i.id} needs a human")
                continue
            i.status, i.closed_by = "closed", f'{file}, {loc}: "{ch.quote}"'
            i.history.append(f"batch {batch}: closed: {ch.reason}")
            log.append(f"closed {i.id}")
        else:
            i.status = new
            i.history.append(f"batch {batch}: {new.replace('_', ' ')}: {ch.reason}")
            log.append(f"{i.id} {new.replace('_', ' ')}")

    if up.questions_for_supplier:
        story.questions_for_supplier = [q.strip() for q in up.questions_for_supplier if q.strip()]
    v = up.verdict.strip().lower().replace(" ", "_").replace("-", "_")
    story.model_verdict = v if v in VERDICTS else "not_ready"
    story.verdict_reasoning = up.verdict_reasoning.strip()
    return log


def guard_verdict(story: Story, unreviewed: list[str]) -> None:
    """The model's verdict may never be friendlier than the open issues allow.
    Recomputed from the model's own verdict every run, so the note always explains the result."""
    story.verdict = story.model_verdict or "not_ready"
    open_ = [i for i in story.issues if i.status == "open"]
    # a critical/major issue still waiting on a person blocks "ready" too (conservative on purpose)
    blocking = [i for i in story.issues if i.status in ("open", "needs_human")
                and i.severity in ("critical", "major")]
    notes = []
    if blocking and story.verdict != "not_ready":
        notes.append(f"Set to Not ready by code: {len(blocking)} critical/major issue(s) open or "
                     f"waiting on a person ({', '.join(i.id for i in blocking[:8])}).")
        story.verdict = "not_ready"
    elif not blocking and open_ and story.verdict == "ready":
        notes.append(f"Set to Ready with minor fixes by code: {len(open_)} open minor issue(s).")
        story.verdict = "ready_with_minor_fixes"
    human = [i.id for i in story.issues if i.status == "needs_human"]
    if human:
        notes.append(f"{len(human)} issue(s) need a person to decide: {', '.join(human)}.")
    if unreviewed:
        notes.append(f"Review not finished: {len(unreviewed)} file(s) not reviewed yet "
                     f"({', '.join(unreviewed[:5])}{' ...' if len(unreviewed) > 5 else ''}).")
    story.verdict_note = " ".join(notes)


# =========================================================================== prompt text
def _story_text(story: Story) -> str:
    if not story.reviewed_files and not story.issues:
        return "(nothing yet: this is the first batch)"
    parts = [f"Overview: {story.overview or '(not yet written)'}",
             f"Parts changing: {story.parts_changing or '?'}",
             f"Change driver: {story.change_driver or '?'}",
             f"Does the change make sense: {story.change_makes_sense or '?'}",
             f"Verdict so far: {story.verdict} ({story.verdict_reasoning})" if story.reviewed_files else "",
             "", "Issues:"]
    for i in sorted(story.issues, key=lambda x: (x.status != "open", SEVERITY_ORDER.get(x.severity, 9))):
        src = "cross-check" if i.source == "crosscheck" else "review"
        q = f' quote: "{i.evidence[0].quote[:100]}"' if i.evidence else ""
        parts.append(f"{i.id} [{i.status}][{i.severity}][{src}] {i.title}: {i.what} "
                     f"(at {'; '.join(i.where[:2])};{q})")
    if not story.issues:
        parts.append("(none yet)")
    if story.questions_for_supplier:
        parts += ["", "Questions for the supplier so far:"] + [f"- {q}" for q in story.questions_for_supplier]
    return "\n".join(p for p in parts if p is not None)


def _card_text(card: StoredCard, n: int, total: int) -> str:
    out = [f"### FILE {n}/{total}: {card.file_name}",
           f"type: {card.doc_type} | title: {card.title} | doc no: {card.doc_number or '-'} | "
           f"rev: {card.revision or '-'} | part numbers: {', '.join(card.part_numbers) or '-'}",
           f"summary: {card.summary}"]
    if card.notes:
        out.append(f"notes: {'; '.join(card.notes)}")
    out.append("facts:")
    for f in card.facts:
        loc = f.location if f.check in ("verified", "approximate") else (f.found_in or f.location)
        bad = " (quote not found in document)" if f.check == "unverified" else ""
        out.append(f'- [{f.kind}] {f.subject} = {f.value} | {loc} | "{f.quote}"{bad}')
    if card.concerns:
        out.append("concerns (from reading this file alone):")
        for c in card.concerns:
            loc = c.location if c.check in ("verified", "approximate") else (c.found_in or c.location)
            bad = " (quote not found in document)" if c.check == "unverified" else ""
            out.append(f'- [{c.severity.upper()}] {c.what} | {loc} | "{c.quote}"{bad} | why: {c.why}')
    return "\n".join(out)


def _deliverables_text(story: Story) -> str:
    out = [f"Received ({len(story.received)}): " + "; ".join(story.received)]
    if story.missing:
        out.append("Referenced but NOT in the packet:")
        for m in story.missing:
            note = f", reviewer note: {m.note}" if m.note else ""
            out.append(f"- {m.label} ({m.level}; request: {m.request_status}{note})")
    else:
        out.append("Nothing referenced is missing.")
    return "\n".join(out)


# =========================================================================== run
def order_cards(cards: list[StoredCard]) -> list[StoredCard]:
    rank = lambda c: ROLE_ORDER.index(role_of(c)) if role_of(c) in ROLE_ORDER else len(ROLE_ORDER)
    return sorted(cards, key=lambda c: (rank(c), c.file_name))


def missing_docs(missing: list[Missing], answers: dict) -> list[MissingDoc]:
    out = []
    for m in missing:
        a = answers.get(m.key, {})
        out.append(MissingDoc(label=m.label, level=m.level, request_status=a.get("status", "open"),
                              note=a.get("note", ""), cited_in=sorted({e.file for e in m.evidence})))
    return out


def run_review(
    packet: str,
    cards: list[StoredCard],
    docs: list[DocText],
    report: CrosscheckReport,
    missing: list[MissingDoc],
    client: ModelClient,
    story: Story | None = None,
    *,
    batch_size: int = 4,
    instructions: str = "",
    on_progress: Callable[[str], None] = print,
) -> Story:
    model_id = f"{client.s.provider}:{client.s.model}"
    if story and story.prompt_version != STORY_PROMPT_VERSION:
        on_progress(f"The story prompt changed ({story.prompt_version} -> {STORY_PROMPT_VERSION}): "
                    "starting a fresh story.")
        story = None
    story = story or Story(packet=packet, model=model_id, prompt_version=STORY_PROMPT_VERSION,
                           created=_now(), updated=_now())
    if instructions:
        story.instructions = instructions
    story.received = [f"{c.file_name} ({role_of(c)})" for c in order_cards(cards)]
    story.missing = missing

    log = sync_crosscheck(story, report)
    if log:
        story.batches.append(f"{_now()[:16]} cross-check: " + ", ".join(log))

    by_name = {d.file_name: d for d in docs}
    done = {(r.sha256, r.vision) for r in story.reviewed_files}
    usable = [c for c in order_cards(cards) if c.doc_type not in ("failed",)]
    todo = [c for c in usable if (c.sha256, c.vision) not in done]  # new, changed or newly transcribed
    batches = [todo[i:i + batch_size] for i in range(0, len(todo), batch_size)]
    total = len(usable)
    for b, batch in enumerate(batches, 1):
        num = max((r.batch for r in story.reviewed_files), default=0) + 1
        names = [c.file_name for c in batch]
        on_progress(f"[batch {b}/{len(batches)}] reading {', '.join(names)} ...")
        start = len(story.reviewed_files)
        user = STORY_USER.format(
            packet=packet,
            instructions=f"Reviewer instructions: {story.instructions}\n" if story.instructions else "",
            story=_story_text(story),
            deliverables=_deliverables_text(story),
            batch_label=f"batch {num}, files {start + 1}-{start + len(batch)} of {total}",
            cards="\n\n".join(_card_text(c, start + k + 1, total) for k, c in enumerate(batch)),
            remaining="\n".join(f"- {c.file_name}" for c in todo[todo.index(batch[-1]) + 1:])
            or "(none: this is the last batch; give the final verdict)",
        )
        update = client.structured(StoryUpdate, STORY_SYSTEM, user)
        changes = apply_update(story, update, by_name, num)
        story.reviewed_files = [r for r in story.reviewed_files      # an older reading of the same file
                                if r.sha256 not in {c.sha256 for c in batch}]
        story.reviewed_files += [ReviewedFile(file_name=c.file_name, sha256=c.sha256, batch=num,
                                              vision=c.vision) for c in batch]
        story.batches.append(f"{_now()[:16]} batch {num} ({', '.join(names)}): "
                             + (", ".join(changes) or "no issue changes"))
        on_progress(f"    {', '.join(changes) or 'no issue changes'} | model's verdict so far: "
                    f"{VERDICT_LABEL.get(story.model_verdict, story.model_verdict)}")

    current = {(c.sha256, c.vision) for c in cards}
    story.reviewed_files = [r for r in story.reviewed_files if (r.sha256, r.vision) in current]
    reviewed = {(r.sha256, r.vision) for r in story.reviewed_files}
    guard_verdict(story, [c.file_name for c in cards if (c.sha256, c.vision) not in reviewed])
    story.model, story.updated = model_id, _now()
    return story


# =========================================================================== report
def story_markdown(s: Story) -> str:
    cell = lambda x: str(x).replace("|", "\\|").replace("\n", " ")
    sev = lambda i: SEVERITY_ORDER.get(i.severity, 9)
    open_ = sorted([i for i in s.issues if i.status == "open"], key=sev)
    human = sorted([i for i in s.issues if i.status == "needs_human"], key=sev)
    closed = [i for i in s.issues if i.status == "closed"]
    counts = {k: sum(1 for i in open_ if i.severity == k) for k in SEVERITY_ORDER}
    out = [
        f"# Packet review: {s.packet}",
        "",
        f"## Verdict: {VERDICT_LABEL.get(s.verdict, s.verdict).upper()}",
        "",
        s.verdict_reasoning,
        "",
    ]
    if s.verdict_note:
        out += [f"> {s.verdict_note}", ""]
    out += [
        f"Open issues: {counts['critical']} critical, {counts['major']} major, {counts['minor']} minor"
        f"{f'; {len(human)} need a human' if human else ''}; {len(closed)} closed. "
        f"Reviewed {len(s.reviewed_files)} file(s) with {s.model}; updated {s.updated}.",
        "",
        "*Decision support only: a person makes the approval decision.*",
        "",
    ]
    if s.instructions:
        out += [f"**Reviewer instructions:** {s.instructions}", ""]
    out += [
        "## What's going on", "", s.overview or "-", "",
        "## What part is changing", "", s.parts_changing or "-", "",
        "## What's driving the change", "", s.change_driver or "-", "",
        "## Does the change make sense?", "", s.change_makes_sense or "-", "",
        "## Deliverables", "",
        f"**Received ({len(s.received)}):** " + ", ".join(s.received), "",
    ]
    if s.missing:
        status = {"open": "requested, no answer yet", "provided": "added",
                  "not_available": "not available", "not_needed": "not needed"}
        out += ["**Referenced but missing:**", ""]
        out += [f"- {m.label} ({m.level}; {status.get(m.request_status, m.request_status)}"
                f"{': ' + m.note if m.note else ''}); cited in {', '.join(m.cited_in)}" for m in s.missing]
        out.append("")
    else:
        out += ["Nothing that the packet lists or cites is missing.", ""]

    out += ["## Issues", "", "| ID | Status | Severity | Issue | Where | Source |", "|---|---|---|---|---|---|"]
    for i in open_ + human + closed:
        src = "cross-check" if i.source == "crosscheck" else "review"
        out.append(f"| {i.id} | {i.status.replace('_', ' ')} | {i.severity.upper()} | {cell(i.title)} | "
                   f"{cell('; '.join(i.where[:2]))} | {src} |")
    out.append("")
    icon = {"verified": "quote OK", "relocated": "quote OK (moved)", "approximate": "quote ~",
            "unverified": "QUOTE NOT FOUND"}
    for i in open_ + human + closed:
        out += [f"### {i.id} · {i.status.replace('_', ' ').upper()} · {i.severity.upper()} · {i.title}",
                f"- **What:** {i.what}", f"- **Why:** {i.why}"]
        for e in i.evidence[:4]:
            check = f" ({icon.get(i.quote_check, i.quote_check)})" if i.source == "review" else ""
            out.append(f'- **Evidence:** `{e.file}`, {e.location}: "{cell(e.quote)}"{check}')
        if i.closed_by:
            out.append(f"- **Closed by:** {i.closed_by}")
        out.append(f"- **History:** {' / '.join(i.history)}")
        out.append("")

    out += ["## Questions for the supplier", ""]
    out += [f"{n}. {q}" for n, q in enumerate(s.questions_for_supplier, 1)] or ["-"]
    out += ["", "## How this review was built", ""] + [f"- {b}" for b in s.batches]
    return "\n".join(out) + "\n"


def story_summary(s: Story) -> dict:
    """Small dict for printing and for the UI."""
    open_ = [i for i in s.issues if i.status == "open"]
    return {
        "verdict": VERDICT_LABEL.get(s.verdict, s.verdict),
        "open": {k: sum(1 for i in open_ if i.severity == k) for k in SEVERITY_ORDER},
        "needs_human": sum(1 for i in s.issues if i.status == "needs_human"),
        "closed": sum(1 for i in s.issues if i.status == "closed"),
        "missing": sum(1 for m in s.missing if m.request_status in ("open", "not_available")),
    }


def dumps(s: Story) -> str:
    return json.dumps(s.model_dump(), indent=1, ensure_ascii=False)
