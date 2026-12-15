"""
The whole review in one call, shared by the command line (`review`) and the UI (app.py):

    fact cards (cached) -> cross-check (no AI) -> missing documents -> review story

`load_review` opens a finished review from disk without any model call, so reopening a packet
in the UI is instant and free.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .cards import build_cards, cards_dir, model_slug, recheck_quotes, save_cards_report
from .crosscheck import (
    Missing,
    build_context,
    crosscheck_markdown,
    find_missing,
    load_answers,
    run_crosscheck,
)
from .llm import ModelClient
from .reader import DocText, read_packet
from .schemas import CrosscheckReport, StoredCard, Story
from .settings import Settings
from .story import load_story, missing_docs, run_review, save_story
from .vision import transcribe_scanned_pages


@dataclass
class Review:
    folder: Path
    out: Path
    slug: str
    cards: list[StoredCard]
    docs: list[DocText]
    file_names: list[str]
    report: CrosscheckReport
    missing: list[Missing]
    answers: dict
    story: Story | None
    calls: int = 0
    failed: list[str] = field(default_factory=list)

    @property
    def unanswered(self) -> list[Missing]:
        return [m for m in self.missing if m.key not in self.answers]


def out_dir(s: Settings, folder: Path) -> Path:
    d = s.output_dir / folder.resolve().name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _names(inv) -> list[str]:
    return [p.name for p in inv.files] + [r.rsplit("/", 1)[-1] for r, _ in inv.skipped]


def _crosscheck(folder, out, cards, docs, names) -> tuple[CrosscheckReport, list[Missing], dict]:
    answers = load_answers(out)
    report = run_crosscheck(cards, docs, names, folder.name, answers)
    (out / "crosscheck.json").write_text(report.model_dump_json(indent=1), encoding="utf-8")
    (out / "crosscheck.md").write_text(crosscheck_markdown(report), encoding="utf-8")
    missing, _, _ = find_missing(build_context(cards, docs, names, answers))
    return report, missing, answers


def run_full_review(
    folder: Path,
    s: Settings,
    *,
    instructions: str = "",
    focus: str = "",
    fresh: bool = False,
    batch: int = 4,
    on_progress: Callable[[str], None] = print,
) -> Review:
    out = out_dir(s, folder)
    client = ModelClient(s)
    slug = model_slug(client)

    on_progress("Reading the documents (only new or changed files cost a model call)")
    docs, inv = read_packet(folder, out)
    transcribe_scanned_pages(docs, folder, out, client, enabled=s.vision, on_progress=on_progress)
    cards = build_cards(docs, client, out, focus=focus, on_progress=on_progress)
    save_cards_report(cards, out, folder.name, slug)
    failed = [c.file_name for c in cards if c.doc_type == "failed"]

    on_progress("Cross-checking the documents against each other (no AI)")
    names = _names(inv)
    report, missing, answers = _crosscheck(folder, out, cards, docs, names)
    on_progress(f"{len(report.findings)} cross-check finding(s); "
                f"{len(missing)} referenced document(s) missing")

    on_progress("Writing the review story")
    story = None if fresh else load_story(out, slug)
    story = run_review(folder.name, cards, docs, report, missing_docs(missing, answers), client,
                       story, batch_size=batch, instructions=instructions, on_progress=on_progress)
    save_story(story, out, slug)
    return Review(folder, out, slug, cards, docs, names, report, missing, answers, story,
                  calls=client.calls, failed=failed)


def load_review(folder: Path, s: Settings) -> Review | None:
    """A finished review from disk (no model calls). None if this packet was never reviewed
    with the current model."""
    out = out_dir(s, folder)
    slug = model_slug(ModelClient(s))
    story = load_story(out, slug)
    cache = cards_dir(out, ModelClient(s))
    if story is None or not cache.exists():
        return None
    docs, inv = read_packet(folder, out)
    by_sha = {}
    for p in cache.glob("*.json"):
        c = StoredCard.model_validate_json(p.read_text(encoding="utf-8"))
        by_sha[c.sha256] = c
    cards = []
    for d in docs:
        c = by_sha.get(d.sha256)
        if c:
            c.file_name, c.rel_path = d.file_name, d.rel_path
            recheck_quotes(c.facts, c.concerns, d.units)
            cards.append(c)
    names = _names(inv)
    report, missing, answers = _crosscheck(folder, out, cards, docs, names)
    return Review(folder, out, slug, cards, docs, names, report, missing, answers, story)


def new_files(review: Review) -> list[str]:
    """Files in the folder that the story hasn't read yet."""
    done = {(r.sha256, r.vision) for r in review.story.reviewed_files} if review.story else set()
    return [d.file_name for d in review.docs if (d.sha256, d.vision) not in done]


def chat_path(out: Path) -> Path:
    return out / "chat.json"


def load_chat(out: Path) -> list[dict]:
    p = chat_path(out)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def save_chat(out: Path, turns: list[dict]) -> None:
    chat_path(out).write_text(json.dumps(turns, indent=1, ensure_ascii=False), encoding="utf-8")
