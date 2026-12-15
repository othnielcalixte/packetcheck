"""
Offline stand-in for a real model (PROVIDER=fake). It needs no key and no internet, so you can
test the whole pipeline anywhere. It does NOT understand documents: it just copies a few lines
from each page/sheet as "facts", plus two deliberate mistakes so you can see the quote check work:
  - an invented quote            -> should come back UNVERIFIED
  - a real quote with a wrong page (multi-page files only) -> should come back "OK (moved)"

For the review story it opens one issue per batch from a real line, invents one quote in the
first batch (should be flagged QUOTE NOT FOUND), tries to close an earlier issue with an invented
proof (should go to "needs a human"), and always says "ready" (the code must override that).
"""

from __future__ import annotations

import re

from .schemas import (ChatAnswer, Citation, Fact, FactCard, IssueChange, NewIssue, PageTranscription,
                      StoryUpdate)

_UNIT = re.compile(
    r"^\[(?P<label>[^\]\n]+)\]\n(?P<body>.*?)(?=^\[[^\]\n]+\]\n|^--- END OF DOCUMENT TEXT|\Z)",
    re.M | re.S,
)


class FakeChat:
    def structured(self, schema, system: str, user: str):
        if schema is StoryUpdate:
            return _fake_story(user)
        if schema is ChatAnswer:
            return _fake_answer(user)
        if schema is PageTranscription:
            name = re.search(r"File name: (.+)", user).group(1).strip()
            page = re.search(r"Page: (\d+)", user).group(1)
            return PageTranscription(
                text=f"FAKE TRANSCRIPTION of {name} page {page}\nGrade | PC-210 | Lot | R-55821",
                legibility="good", notes="fake model: it cannot see the image")
        if schema is not FactCard:
            raise NotImplementedError("the fake model only produces FactCards and StoryUpdates")
        name = re.search(r"File name: (.+)", user).group(1).strip()
        units = [(m["label"], m["body"]) for m in _UNIT.finditer(user)]
        facts = []
        for label, body in units:
            lines = [
                l.strip()
                for l in body.splitlines()
                if len(l.strip()) > 8 and "SYNTHETIC" not in l
            ]
            for line in lines[:3]:
                quote = " ".join(line.split()[:12])
                facts.append(
                    Fact(
                        kind="other",
                        subject="Line copied by fake model",
                        value=quote[:60],
                        location=label,
                        quote=quote,
                    )
                )
        facts.append(
            Fact(
                kind="other",
                subject="Self-test: invented quote (should be UNVERIFIED)",
                value="n/a",
                location=units[0][0] if units else "page 1",
                quote="this sentence was invented by the fake model",
            )
        )
        copied = [f for f in facts if f.subject.startswith("Line copied")]
        real = (
            next((f for f in copied if f.location != units[-1][0]), None)
            if len(units) > 1
            else None
        )
        if real:
            facts.append(
                Fact(
                    kind="other",
                    subject="Self-test: right quote, wrong location (should be moved)",
                    value="n/a",
                    location=units[-1][0],
                    quote=real.quote,
                )
            )
        return FactCard(
            doc_type="other",
            title=name,
            summary=f"Offline fake card for {name}.",
            facts=facts,
        )

    def invoke(self, messages):
        class _R:  # mimic a LangChain AIMessage
            content = "OK (fake model)"

        return _R()


_FACT_END = re.compile(r'\| ([^|]+?) \| "(.*)"$')


def _fake_story(user: str) -> StoryUpdate:
    blocks = re.split(r"^### FILE \d+/\d+: ", user, flags=re.M)[1:]
    names, new = [], []
    for block in blocks:
        name = block.splitlines()[0].strip()
        names.append(name)
        for line in block.splitlines():
            m = _FACT_END.search(line) if line.startswith("- [") else None
            if m and not new:
                new.append(NewIssue(severity="minor", title="Fake issue from a real line",
                                    what=f"Fake model copied a line from {name}.", file=name,
                                    location=m[1].strip(), quote=m[2], why="Offline test only."))
    first = "=== THIS BATCH (batch 1," in user
    if first and names:
        new.append(NewIssue(severity="major", title="Fake issue with invented quote",
                            what="Should be flagged: the quote does not exist.", file=names[0],
                            location="page 1", quote="this sentence was invented by the fake model",
                            why="Offline test only."))
    earlier = re.search(r"^(I\d+) \[open\]\[\w+\]\[review\]", user, re.M)
    changes = [] if first or not earlier or not names else [IssueChange(
        issue_id=earlier[1], new_status="closed", reason="fake close with invented proof",
        file=names[0], location="page 1", quote="invented proof that does not exist")]
    return StoryUpdate(
        overview=f"Fake review. Files read in this batch: {', '.join(names)}.",
        parts_changing="unknown (fake model)", change_driver="unknown (fake model)",
        change_makes_sense="unknown (fake model)", new_issues=new, issue_changes=changes,
        questions_for_supplier=[f"Fake question about {n}?" for n in names[:1]],
        verdict="ready", verdict_reasoning="The fake model always says ready; the code must override it.",
    )


def _fake_answer(user: str) -> ChatAnswer:
    """Cites the first line of the best excerpt (should verify) plus one invented quote
    (should be flagged)."""
    m = re.search(r"^\[\[(.+?) \| (.+?)\]\]\n(.+)$", user, re.M)
    if not m:
        return ChatAnswer(answer="The fake model found nothing about that in the packet.", citations=[])
    file, loc, line = m[1], m[2], m[3].strip()
    return ChatAnswer(
        answer=f"Fake answer: the best match is in {file} ({loc}).",
        citations=[Citation(file=file, location=loc, quote=line[:80]),
                   Citation(file=file, location=loc, quote="an invented quote from the fake model")],
    )
