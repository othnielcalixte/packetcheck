"""
"Talk to it": questions about the packet, answered from its own documents with citations.

  1. retrieve: every page / sheet / section is cut into chunks of ~1,200 characters, and the
     chunks are ranked against the question with BM25 (a classic keyword-search score, pure
     Python). Exact hits on IDs like "CMM-02" or "PQR-7741-01" count extra.
  2. answer: the model gets the story summary, the open issues and the top chunks, and must cite
     file + location + exact quote for every fact (structured output: ChatAnswer).
  3. verify: every citation goes through the same quote check as the fact cards.

This is the RAG part of the project: Retrieval (step 1) Augments the Generation (step 2).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .llm import ModelClient
from .prompts import ASK_SYSTEM, ASK_USER
from .reader import DocText
from .schemas import ChatAnswer, Story
from .story import VERDICT_LABEL
from .verify import check_quote

CHUNK_CHARS = 1200
_ID = re.compile(r"[a-z0-9]+(?:[-./][a-z0-9]+)+")  # 7741-0215, cmm-02, 3.27, 2026-09-03
_STOP = set(
    """a an and are as at be by can do does for from has have how i in is it its me my
of on or so than that the their them then there these they this to was were what when where
which who why will with you your about any did there's""".split()
)


@dataclass
class Chunk:
    file: str
    location: str
    text: str


def tokens(text: str) -> list[str]:
    low = text.lower()
    words = [w for w in re.findall(r"[a-z0-9]+", low) if w not in _STOP and len(w) > 1]
    return words + _ID.findall(low)  # IDs also count as whole tokens


def chunk_docs(docs: list[DocText]) -> list[Chunk]:
    out = []
    for d in docs:
        for u in d.units:
            buf: list[str] = []
            for line in u.text.splitlines():
                if buf and sum(len(x) + 1 for x in buf) + len(line) > CHUNK_CHARS:
                    out.append(Chunk(d.file_name, u.label, "\n".join(buf)))
                    buf = []
                buf.append(line)
            if buf:
                out.append(Chunk(d.file_name, u.label, "\n".join(buf)))
    return out


def retrieve(question: str, chunks: list[Chunk], k: int = 6) -> list[Chunk]:
    """BM25 ranking. The file name counts as part of each chunk, so 'the OQ report' finds it."""
    if not chunks:
        return []
    docs = [tokens(f"{c.file.replace('_', ' ')} {c.text}") for c in chunks]
    avg = sum(len(t) for t in docs) / len(docs)
    df = Counter(w for t in docs for w in set(t))
    q = tokens(question)
    k1, b = 1.5, 0.75
    scored = []
    for c, t in zip(chunks, docs):
        tf = Counter(t)
        s = 0.0
        for w in q:
            if w not in tf:
                continue
            idf = math.log(1 + (len(docs) - df[w] + 0.5) / (df[w] + 0.5))
            s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / avg))
            if _ID.fullmatch(w):
                s += 2 * idf  # an exact ID match is strong evidence
        scored.append((s, c))
    scored.sort(key=lambda x: -x[0])
    return [c for s, c in scored[:k] if s > 0]


def story_brief(story: Story | None) -> str:
    if story is None:
        return "(no review story yet)"
    lines = [
        f"Verdict: {VERDICT_LABEL.get(story.verdict, story.verdict)}. {story.verdict_reasoning}",
        f"Overview: {story.overview}",
        f"Part changing: {story.parts_changing}",
        f"Change driver: {story.change_driver}",
        "Issues not closed:",
    ]
    for i in story.issues:
        if i.status != "closed":
            where = "; ".join(i.where[:2])
            lines.append(
                f"- {i.id} [{i.severity}, {i.status.replace('_', ' ')}] {i.title}: {i.what} ({where})"
            )
    closed = [i.id for i in story.issues if i.status == "closed"]
    if closed:
        lines.append(f"Closed issues: {', '.join(closed)}")
    if story.missing:
        lines.append(
            "Missing documents: "
            + "; ".join(f"{m.label} ({m.request_status})" for m in story.missing)
        )
    return "\n".join(lines)


def ask(
    question: str,
    docs: list[DocText],
    story: Story | None,
    client: ModelClient,
    history: list[dict] | None = None,
    packet: str = "",
) -> dict:
    """Returns a chat turn: {question, answer, citations: [{file, location, quote, check}], sources}."""
    hits = retrieve(question, chunk_docs(docs))
    excerpts = (
        "\n\n".join(f"[[{c.file} | {c.location}]]\n{c.text}" for c in hits)
        or "(no matching text found)"
    )
    recent = (history or [])[-4:]
    convo = (
        "\n".join(f"Q: {t['question']}\nA: {t['answer']}" for t in recent) or "(none)"
    )
    user = ASK_USER.format(
        packet=packet,
        story=story_brief(story),
        excerpts=excerpts,
        history=convo,
        question=question,
    )
    reply: ChatAnswer = client.structured(ChatAnswer, ASK_SYSTEM, user)

    units = {d.file_name: d.units for d in docs}
    cites = []
    for c in reply.citations:
        name = (
            c.file
            if c.file in units
            else next((n for n in units if n.lower() == c.file.strip().lower()), c.file)
        )
        status, found = (
            check_quote(c.quote, c.location, units[name])
            if name in units
            else ("unverified", "")
        )
        cites.append(
            {
                "file": name,
                "location": (
                    found if status in ("relocated", "approximate") else c.location
                ),
                "quote": c.quote,
                "check": status,
            }
        )
    return {
        "question": question,
        "answer": reply.answer.strip(),
        "citations": cites,
        "sources": [f"{c.file} | {c.location}" for c in hits],
    }
