"""
Step 2: one fact card per document.

Long documents are split into windows of CHUNK_CHARS; each window gets its own model call and
the partial cards are merged. Every fact and concern is then quote-checked against the source.
Cards are cached per file fingerprint + model + prompt version.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from .llm import ModelClient
from .prompts import FACT_CARD_SYSTEM, FACT_CARD_USER, PROMPT_VERSION
from .reader import DocText, Unit
from .schemas import CheckedConcern, CheckedFact, FactCard, StoredCard
from .verify import check_quote


def model_slug(client: ModelClient) -> str:
    """'claude:claude-sonnet-5-5' -> 'claude_claude-sonnet-5-5' (safe as a folder/file name)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", f"{client.s.provider}_{client.s.model}")


def cards_dir(out_dir: Path, client: ModelClient) -> Path:
    """Each model gets its own cache, so switching models to compare never re-pays for old cards."""
    return out_dir / "cards" / model_slug(client)


def windows(units: list[Unit], max_chars: int) -> list[list[Unit]]:
    """Group units into model-sized windows; split any single oversized unit by lines."""
    pieces: list[Unit] = []
    for u in units:
        if len(u.text) <= max_chars:
            pieces.append(u)
            continue
        buf: list[str] = []
        for line in u.text.splitlines():
            if buf and sum(len(x) + 1 for x in buf) + len(line) > max_chars:
                pieces.append(Unit(u.label, "\n".join(buf)))
                buf = []
            buf.append(line)
        if buf:
            pieces.append(Unit(u.label, "\n".join(buf)))
    out, cur, size = [], [], 0
    for p in pieces:
        if cur and size + len(p.text) > max_chars:
            out.append(cur)
            cur, size = [], 0
        cur.append(p)
        size += len(p.text) + len(p.label) + 4
    if cur:
        out.append(cur)
    return out


def _merge(parts: list[FactCard]) -> FactCard:
    first = parts[0]
    pick = lambda attr: next((getattr(p, attr) for p in parts if getattr(p, attr)), "")
    pns: list[str] = []
    for p in parts:
        pns += [x for x in p.part_numbers if x not in pns]
    seen, facts, concerns = set(), [], []
    for p in parts:
        for f in p.facts:
            k = (f.subject.lower(), f.value.lower(), f.location.lower())
            if k not in seen:
                seen.add(k)
                facts.append(f)
        concerns += p.concerns
    summary = " ".join(p.summary for p in parts if p.summary)
    return FactCard(
        doc_type=first.doc_type or pick("doc_type"),
        title=first.title or pick("title"),
        doc_number=pick("doc_number"),
        revision=pick("revision"),
        part_numbers=pns,
        summary=summary[:1500],
        facts=facts,
        concerns=concerns,
    )


def recheck_quotes(
    facts: list[CheckedFact], concerns: list[CheckedConcern], units: list[Unit]
) -> None:
    """Run the quote check (pure Python, free). Also used on cached cards, so an improved
    verify.py applies immediately without paying for new model calls."""
    for x in [*facts, *concerns]:
        x.check, x.found_in = check_quote(x.quote, x.location, units)


def build_card(doc: DocText, client: ModelClient, focus: str = "") -> StoredCard:
    notes = list(doc.warnings)
    if not doc.units:
        return StoredCard(
            file_name=doc.file_name,
            rel_path=doc.rel_path,
            sha256=doc.sha256,
            model=client.s.model,
            prompt_version=PROMPT_VERSION,
            created=_now(),
            doc_type="unreadable",
            title=doc.file_name,
            summary="No text could be extracted from this file.",
            notes=notes,
            vision=doc.vision,
        )
    wins = windows(doc.units, client.s.chunk_chars)
    if len(wins) > 1:
        notes.append(
            f"read in {len(wins)} parts of up to {client.s.chunk_chars} characters"
        )
    parts = []
    for i, win in enumerate(wins, 1):
        user = FACT_CARD_USER.format(
            file_name=doc.file_name,
            notes="; ".join(doc.warnings) or "none",
            focus=f"Reviewer focus: {focus}\n" if focus else "",
            part=f" (part {i} of {len(wins)})" if len(wins) > 1 else "",
            text=doc.as_prompt_text(win),
        )
        parts.append(client.structured(FactCard, FACT_CARD_SYSTEM, user))
    card = _merge(parts)
    facts = [CheckedFact(**f.model_dump()) for f in card.facts]
    concerns = [CheckedConcern(**c.model_dump()) for c in card.concerns]
    recheck_quotes(facts, concerns, doc.units)

    return StoredCard(
        file_name=doc.file_name,
        rel_path=doc.rel_path,
        sha256=doc.sha256,
        model=f"{client.s.provider}:{client.s.model}",
        prompt_version=PROMPT_VERSION,
        created=_now(),
        doc_type=card.doc_type,
        title=card.title,
        doc_number=card.doc_number,
        revision=card.revision,
        part_numbers=card.part_numbers,
        summary=card.summary,
        facts=facts,
        concerns=concerns,
        notes=notes,
        vision=doc.vision,
    )


def build_cards(
    docs: list[DocText],
    client: ModelClient,
    out_dir: Path,
    *,
    force: bool = False,
    focus: str = "",
    on_progress: Callable[[str], None] = print,
) -> list[StoredCard]:
    cache = cards_dir(out_dir, client)
    cache.mkdir(parents=True, exist_ok=True)
    model_id = f"{client.s.provider}:{client.s.model}"
    cards = []
    for n, doc in enumerate(docs, 1):
        path = cache / f"{doc.sha256[:16]}.json"
        if path.exists() and not force:
            old = StoredCard.model_validate_json(path.read_text(encoding="utf-8"))
            if (old.prompt_version == PROMPT_VERSION and old.model == model_id
                    and old.vision == doc.vision):  # scanned pages read since: rebuild
                old.file_name, old.rel_path = doc.file_name, doc.rel_path
                recheck_quotes(old.facts, old.concerns, doc.units)
                on_progress(f"[{n}/{len(docs)}] {doc.file_name}: cached")
                cards.append(old)
                continue
        on_progress(f"[{n}/{len(docs)}] {doc.file_name}: reading with {model_id} ...")
        try:
            card = build_card(doc, client, focus)
        except (
            Exception
        ) as exc:  # noqa: BLE001 - keep going; record the failure on the card
            on_progress(f"    FAILED: {exc}")
            card = StoredCard(
                file_name=doc.file_name,
                rel_path=doc.rel_path,
                sha256=doc.sha256,
                model=model_id,
                prompt_version="failed",
                created=_now(),
                doc_type="failed",
                title=doc.file_name,
                summary="The model call failed for this file.",
                notes=[str(exc)[:2000]],
            )
        else:
            path.write_text(card.model_dump_json(indent=1), encoding="utf-8")
            c = card.check_counts()
            on_progress(
                f"    {len(card.facts)} facts, {len(card.concerns)} concerns | quote check: "
                + ", ".join(f"{k} {v}" for k, v in sorted(c.items()))
            )
        cards.append(card)
    return cards


def cards_markdown(cards: list[StoredCard], packet_name: str) -> str:
    icon = {
        "verified": "OK",
        "relocated": "OK (moved)",
        "approximate": "~",
        "unverified": "UNVERIFIED",
    }
    out = [
        f"# Fact cards: {packet_name}",
        "",
        "Quote check: **OK** = found where the model said, **OK (moved)** = found on a different page/sheet "
        "(location corrected), **~** = close paraphrase, **UNVERIFIED** = not found in the document.",
        "",
    ]
    for c in cards:
        out += [
            f"## {c.file_name}",
            f"- **Type:** {c.doc_type}  |  **Doc no.:** {c.doc_number or '-'}  |  **Rev:** {c.revision or '-'}",
            f"- **Part numbers:** {', '.join(c.part_numbers) or '-'}",
            f"- **Summary:** {c.summary}",
        ]
        if c.notes:
            out.append(f"- **Notes:** {'; '.join(c.notes)}")
        if c.concerns:
            out += ["", "**Concerns in this document**", ""]
            for x in c.concerns:
                where = x.found_in or x.location
                out.append(
                    f'- **{x.severity.upper()}:** {x.what} *({where}; quote: "{x.quote}"; '
                    f"{icon.get(x.check, x.check)})*. Why: {x.why}"
                )
        if c.facts:
            out += [
                "",
                "| Kind | Subject | Value | Where | Quote check |",
                "|---|---|---|---|---|",
            ]
            for f in c.facts:
                cell = lambda s: str(s).replace("|", "\\|")
                out.append(
                    f"| {f.kind} | {cell(f.subject)} | {cell(f.value)} | "
                    f"{cell(f.found_in or f.location)} | {icon.get(f.check, f.check)} |"
                )
        out.append("")
    return "\n".join(out)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def save_cards_report(
    cards: list[StoredCard], out_dir: Path, packet_name: str, slug: str
) -> Path:
    """Writes cards.md/.json (latest run) plus cards-<model>.md/.json (kept per model for comparing)."""
    data = json.dumps([c.model_dump() for c in cards], indent=1, ensure_ascii=False)
    md_text = cards_markdown(cards, f"{packet_name} ({slug})")
    for suffix in ("", f"-{slug}"):
        (out_dir / f"cards{suffix}.json").write_text(data, encoding="utf-8")
        (out_dir / f"cards{suffix}.md").write_text(md_text, encoding="utf-8")
    return out_dir / "cards.md"
