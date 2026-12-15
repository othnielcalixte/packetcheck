"""Review-story tests. Offline: PROVIDER=fake (see packetcheck/fake.py for what the fake does)."""

import shutil
from pathlib import Path

from packetcheck.cards import build_cards
from packetcheck.crosscheck import build_context, find_missing, run_crosscheck
from packetcheck.llm import ModelClient
from packetcheck.reader import read_packet
from packetcheck.schemas import Evidence, Issue, IssueChange, NewIssue, Story, StoryUpdate
from packetcheck.settings import Settings
from packetcheck.story import (
    apply_update,
    guard_verdict,
    missing_docs,
    run_review,
    story_markdown,
)

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "samples" / "RC-DEMO-7741"
quiet = lambda m: None


def _client(tmp_path):
    s = Settings.load()
    s.provider, s.model, s.output_dir, s.max_rpm = "fake", "fake", tmp_path, 0
    return ModelClient(s)


def _review(folder, out, client, story=None):
    docs, inv = read_packet(folder, out)
    cards = build_cards(docs, client, out, on_progress=quiet)
    names = [p.name for p in inv.files]
    report = run_crosscheck(cards, docs, names, folder.name)
    missing, _, _ = find_missing(build_context(cards, docs, names))
    return run_review(folder.name, cards, docs, report, missing_docs(missing, {}), client, story,
                      on_progress=quiet)


def test_review_offline_end_to_end(tmp_path):
    story = _review(PACKET, tmp_path, _client(tmp_path))
    assert len(story.reviewed_files) == 13
    # the fake always says "ready"; open critical cross-check issues force Not ready
    assert story.model_verdict == "ready" and story.verdict == "not_ready"
    assert "by code" in story.verdict_note
    cc = [i for i in story.issues if i.source == "crosscheck"]
    assert cc and all(i.status == "open" for i in cc)
    # invented quote -> flagged and sent to a person, not trusted
    invented = next(i for i in story.issues if i.title == "Fake issue with invented quote")
    assert invented.quote_check == "unverified" and invented.status == "needs_human"
    # a close with invented proof -> needs a human, never "closed"
    assert any("proof quote was not found" in h for i in story.issues for h in i.history)
    assert not any(i.status == "closed" for i in story.issues)
    md = story_markdown(story)
    for heading in ("## Verdict: NOT READY", "## What's going on", "## Deliverables",
                    "## Issues", "## Questions for the supplier", "PQ Report"):
        assert heading in md, heading


def test_review_is_incremental_and_closes_fixed_crosscheck_issues(tmp_path):
    folder = tmp_path / "RC-DEMO-7741"
    shutil.copytree(PACKET, folder)
    out = tmp_path / "out"
    client = _client(tmp_path)
    story = _review(folder, out, client)
    pq = next(i for i in story.issues if i.check == "deliverables")
    assert pq.status == "open"

    # nothing new -> no model calls at all
    calls = client.calls
    story = _review(folder, out, client, story)
    assert client.calls == calls

    # the missing PQ report arrives -> 1 card call + 1 story call, and the issue closes itself
    (folder / "14_PQ_Report_PQR-7741-01.txt").write_text(
        "PQ Report PQR-7741-01\nPerformance qualification for 7741-0215 Rev D.\n", encoding="utf-8")
    story = _review(folder, out, client, story)
    assert client.calls == calls + 2
    assert len(story.reviewed_files) == 14
    pq = next(i for i in story.issues if i.id == pq.id)
    assert pq.status == "closed" and "no longer finds it" in pq.closed_by


def _story_with_crosscheck_issue():
    s = Story(packet="p", model="m", prompt_version="v", created="", updated="")
    s.issues.append(Issue(
        id="I01", source="crosscheck", key="k", check="measurements", severity="critical",
        title="Out-of-tolerance result", what="S4 = 3.27 outside 3.20-3.25, marked ACCEPT", why="",
        where=["08_Dimensional_Results.xlsx: sheet Dimensional Results, R7"],
        evidence=[Evidence(file="08_Dimensional_Results.xlsx", location="sheet Dimensional Results, R7",
                           quote="4 | Hole diameter | 3.2 | +0.05 / 0.00 | 3.214 | 3.221 | 3.208 | 3.27 | 3.226 | ACCEPT")],
    ))
    return s


def _update(**kw):
    base = dict(overview="o", parts_changing="p", change_driver="d", change_makes_sense="m",
                verdict="ready", verdict_reasoning="r")
    return StoryUpdate(**{**base, **kw})


def test_model_cannot_duplicate_or_close_crosscheck_issues(tmp_path):
    docs = {d.file_name: d for d in read_packet(PACKET, tmp_path)[0]}
    s = _story_with_crosscheck_issue()
    up = _update(
        new_issues=[NewIssue(severity="critical", title="Hole diameter accepted out of tolerance",
                             what="S4 3.27 > 3.25 but ACCEPT", file="08_Dimensional_Results.xlsx",
                             location="sheet Dimensional Results, R7",
                             quote="3.214 | 3.221 | 3.208 | 3.27 | 3.226 | ACCEPT", why="CTQ")],
        issue_changes=[IssueChange(issue_id="I01", new_status="closed", reason="looks fine",
                                   file="08_Dimensional_Results.xlsx", location="sheet Dimensional Results, R7",
                                   quote="ACCEPT")],
    )
    apply_update(s, up, docs, batch=1)
    assert len(s.issues) == 1                                  # repeat was merged, not added
    assert s.issues[0].status == "open"                        # code owns cross-check issues
    assert any("merged" in h for h in s.issues[0].history)
    assert any("not applied" in h for h in s.issues[0].history)


def test_verdict_guard():
    s = _story_with_crosscheck_issue()
    s.model_verdict = "ready"
    guard_verdict(s, unreviewed=[])
    assert s.verdict == "not_ready" and "by code" in s.verdict_note
    s.issues[0].status, s.issues[0].severity = "open", "minor"
    guard_verdict(s, unreviewed=["x.pdf"])
    assert s.verdict == "ready_with_minor_fixes" and "not finished" in s.verdict_note
    s.issues[0].status = "closed"
    guard_verdict(s, unreviewed=[])
    assert s.verdict == "ready" and s.verdict_note == ""
