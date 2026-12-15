"""
schemas.py - Lesson 4 of PacketCheck

Job: describe the exact SHAPE of every answer we want from the AI, so the
answer arrives as checked data instead of text we have to pick apart.

    You:  "Read this Control Plan. Answer as a FactCard."
    AI:   {"doc_type": "control_plan", "facts": [{"kind": "part_number", ...}], ...}
    Code: FactCard.model_validate(answer)  -> a real Python object, or a clear error

This is the "structured output" your class asks for. The tool is Pydantic.

One rule for every shape in this file: keep it FLAT. No "maybe missing" fields;
an empty string "" means unknown. Every AI provider (Claude, the company
gateway, small local models) handles flat shapes reliably.

This lesson writes the fact-card shapes (Lessons 5-7 use them). Later
lessons add their own shapes to the end of this same file.

Run it:   python -m packetcheck.schemas samples/RC-DEMO-7741
          python -m packetcheck.schemas schema        (what the AI is shown)
"""

# ============================================================================
# PART 1 - Imports and the allowed words
# ============================================================================

import json
import sys
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError   # pydantic: shapes that check themselves

from .reader import read_packet
from .verify import check_quote

# The words the AI should choose from. They go into the field descriptions
# below, so the AI sees them as a list of choices.
DOC_TYPES = [
    "cover_letter", "ppap_checklist", "psw", "drawing", "process_flow", "pfmea", "control_plan",
    "msa", "dimensional_results", "capability_study", "material_cert", "iq", "oq_protocol",
    "oq_report", "pq_protocol", "pq_report", "calibration", "training", "work_instruction",
    "procedure", "change_request", "deviation", "test_report", "other",
]

FACT_KINDS = ["part_number", "revision", "material", "specification", "measurement", "result",
              "date", "signature", "equipment", "document_reference", "change_description", "other"]


# ============================================================================
# PART 2 - One fact, one concern
# ============================================================================
# A Pydantic model looks like a dataclass, but it CHECKS its data: build one
# with a missing field or a wrong type and you get a ValidationError.
# Field(description=...) is not for Python. It's for the AI: every description
# is sent along with the shape, and it's how the AI knows what to put where.
# A docstring under "class ...:" would be sent to the AI too, so the notes
# about each class are plain # comments above it instead.

# One thing a document says, with the proof: where, and the exact words.
class Fact(BaseModel):
    kind: str = Field(description="One of: " + ", ".join(FACT_KINDS))
    subject: str = Field(description="What the fact is about, e.g. 'Wall thickness', 'QA approval', 'Resin grade'")
    value: str = Field(description="The value exactly as written, e.g. '1.20 ±0.05', 'PC-245', '2026-09-03'. "
                                   "Use 'blank' for an empty signature/date field.")
    location: str = Field(description="The [bracketed label] the text came from, plus row/cell for spreadsheets, "
                                      "e.g. 'page 2' or 'sheet Control Plan, R5'")
    quote: str = Field(description="Short text copied character-for-character from the document "
                                   "(under 20 words) that shows this fact")


# A problem the AI can see inside ONE document on its own.
class Concern(BaseModel):
    severity: str = Field(description="critical, major or minor")
    what: str = Field(description="What is wrong, specific, with the values involved")
    location: str = Field(description="Same format as Fact.location")
    quote: str = Field(description="Exact short text from the document that shows the problem")
    why: str = Field(description="Why it matters for approval")


# ============================================================================
# PART 3 - The fact card: the whole answer for one document
# ============================================================================

# What the AI returns after reading one document.
class FactCard(BaseModel):
    doc_type: str = Field(description="Best match from: " + ", ".join(DOC_TYPES))
    title: str = Field(description="Document title as written")
    # default="" : the AI may leave these out, and they become "" (unknown)
    doc_number: str = Field(default="", description="Document/record number, empty if none")
    revision: str = Field(default="", description="This document's own revision, empty if none")
    # list[str] = a list of texts. default_factory=list: a fresh empty list each time
    part_numbers: list[str] = Field(default_factory=list, description="Every part number that appears, as written")
    summary: str = Field(description="2-4 plain sentences: what this document is and what it shows")
    # A model inside a model: facts is a list of Fact, and every one is checked too
    facts: list[Fact] = Field(default_factory=list)
    concerns: list[Concern] = Field(default_factory=list,
                                    description="Problems visible inside THIS document alone. Empty if none.")


# ============================================================================
# PART 4 - What we store, after the quotes are checked
# ============================================================================
# The AI fills in a Fact. Our code then adds two fields of its own: the result
# of check_quote() from Lesson 2. "class CheckedFact(Fact)" means CheckedFact
# INHERITS from Fact: it has all of Fact's fields, plus the new ones.

class CheckedFact(Fact):
    check: str = "unverified"        # verified | relocated | approximate | unverified
    found_in: str = ""               # the unit label where the quote was really found


class CheckedConcern(Concern):
    check: str = "unverified"
    found_in: str = ""


# One document's card as saved to disk: the AI's answer, the checks, and
# where it came from (which file, which model, when).
class StoredCard(BaseModel):
    file_name: str
    rel_path: str                    # the file's path inside the packet folder
    sha256: str                      # the fingerprint from Lesson 1: changed file = new card
    model: str                       # which AI made it
    prompt_version: str              # which version of the instructions (Lesson 6)
    created: str                     # when, like "2026-12-01T09:30:00"
    doc_type: str
    title: str
    doc_number: str = ""
    revision: str = ""
    part_numbers: list[str] = Field(default_factory=list)
    summary: str
    facts: list[CheckedFact] = Field(default_factory=list)
    concerns: list[CheckedConcern] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)      # reading warnings, and so on

    def check_counts(self) -> dict:
        """How many quotes got each result, like {'verified': 4, 'unverified': 1}."""
        counts = {}
        for item in self.facts + self.concerns:          # + joins two lists into one
            counts[item.check] = counts.get(item.check, 0) + 1
        return counts


# ============================================================================
# PART 5 - Try it from the terminal
# ============================================================================
#   python -m packetcheck.schemas samples/RC-DEMO-7741
#       checks a pretend AI answer about the Control Plan, step by step
#   python -m packetcheck.schemas schema
#       prints the shape exactly as the AI will be shown it (JSON Schema)

# What an AI might send back for the Control Plan. In Lesson 6 a real AI writes
# this; here it's typed by hand, including one made-up quote.
EXAMPLE_ANSWER = {
    "doc_type": "control_plan",
    "title": "Control Plan",
    "doc_number": "CP-7741-0215",
    "revision": "D",
    "part_numbers": ["7741-0251"],
    "summary": "Control plan for the housing: what is measured, how, and how often.",
    "facts": [
        {"kind": "part_number", "subject": "Part number", "value": "7741-0251",
         "location": "sheet Control Plan, R2", "quote": "Part Number | 7741-0251"},
        {"kind": "specification", "subject": "Wall thickness", "value": "1.20 ±0.10",
         "location": "sheet Control Plan, R6", "quote": "3. Wall thickness | 1.20 ±0.10"},
        {"kind": "material", "subject": "Resin grade", "value": "PC-245",
         "location": "sheet Control Plan, R9", "quote": "Material grade | PC-245"},
        {"kind": "equipment", "subject": "CMM calibration", "value": "2026-08-15",
         "location": "sheet Control Plan, R4", "quote": "CMM-02 calibrated on 2026-08-15"},
    ],
    "concerns": [
        {"severity": "major",
         "what": "The part number is 7741-0251, but the plan's own number says 7741-0215",
         "location": "sheet Control Plan, R2", "quote": "CP-7741-0215 | Part Number | 7741-0251",
         "why": "A control plan for the wrong part number does not control this part."},
    ],
}

# A broken answer: no summary, a number where text belongs, a fact with no quote.
BROKEN_ANSWER = {
    "doc_type": "control_plan",
    "title": "Control Plan",
    "facts": [{"kind": "part_number", "subject": "Part number", "value": 7741,
               "location": "sheet Control Plan, R2"}],
}


def show_problems(error: ValidationError) -> None:
    """Print each problem Pydantic found on its own line, like 'facts.0.quote: Field required'."""
    for problem in error.errors():
        place = ".".join(str(step) for step in problem["loc"])   # ('facts', 0, 'quote') -> facts.0.quote
        print(f"   {place}: {problem['msg']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")

    if len(sys.argv) == 2 and sys.argv[1] == "schema":
        # model_json_schema() = the shape as JSON Schema, the standard format AI services read
        print(json.dumps(FactCard.model_json_schema(), indent=2, ensure_ascii=False))
        sys.exit(0)

    if len(sys.argv) != 2:
        print("Usage: python -m packetcheck.schemas <packet folder>   or   python -m packetcheck.schemas schema")
        sys.exit(1)

    print("1. Check the AI's answer against the FactCard shape")
    card = FactCard.model_validate(EXAMPLE_ANSWER)          # dict -> FactCard, checking every field
    print(f"   ok: {card.doc_type}, {len(card.facts)} facts, {len(card.concerns)} concern")
    print(f"   card.facts[1].value = {card.facts[1].value!r}   (dot access, like a dataclass)\n")

    print("2. A broken answer is refused, with every problem named")
    try:
        FactCard.model_validate(BROKEN_ANSWER)
    except ValidationError as error:
        show_problems(error)
    print()

    print("3. Check every quote against the real file (Lesson 2)")
    docs, skipped, duplicates = read_packet(Path(sys.argv[1]))
    doc = None
    for candidate in docs:
        if candidate.file_name.startswith("06_"):
            doc = candidate
    if doc is None:
        print("   The Control Plan (06_...) is not in that folder.")
        sys.exit(1)

    checked_facts = []
    for fact in card.facts:
        # model_dump() turns the Fact into a plain dict; ** unpacks it as name=value pairs
        checked = CheckedFact(**fact.model_dump())
        checked.check, checked.found_in = check_quote(checked.quote, checked.location, doc.units)
        checked_facts.append(checked)
        print(f"   {checked.check:11} {checked.quote!r}")

    checked_concerns = []
    for concern in card.concerns:
        checked = CheckedConcern(**concern.model_dump())
        checked.check, checked.found_in = check_quote(checked.quote, checked.location, doc.units)
        checked_concerns.append(checked)
        print(f"   {checked.check:11} {checked.quote!r}   (the concern)")
    print()

    print("4. Store it, and read it back")
    stored = StoredCard(
        file_name=doc.file_name,
        rel_path=doc.file_name,
        sha256=doc.sha256,
        model="typed by hand",
        prompt_version="lesson-4",
        created=datetime.now().isoformat(timespec="seconds"),
        doc_type=card.doc_type,
        title=card.title,
        doc_number=card.doc_number,
        revision=card.revision,
        part_numbers=card.part_numbers,
        summary=card.summary,
        facts=checked_facts,
        concerns=checked_concerns,
    )
    print(f"   check counts: {stored.check_counts()}")
    saved_text = stored.model_dump_json(indent=1)            # the text that would go in a .json file
    print(f"   as JSON: {len(saved_text)} characters")
    loaded = StoredCard.model_validate_json(saved_text)       # JSON text -> StoredCard again
    print(f"   read back identical: {loaded == stored}")
