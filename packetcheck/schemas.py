"""Pydantic schemas: what the model must return, and what we store after checking it.

Kept deliberately flat (no Optional/null fields, empty string = unknown) so small local
models and OpenAI-compatible gateways both handle them reliably.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

DOC_TYPES = [
    "cover_letter", "ppap_checklist", "psw", "drawing", "process_flow", "pfmea", "control_plan",
    "msa", "dimensional_results", "capability_study", "material_cert", "iq", "oq_protocol",
    "oq_report", "pq_protocol", "pq_report", "calibration", "training", "work_instruction",
    "procedure", "change_request", "deviation", "test_report", "other",
]

FACT_KINDS = ["part_number", "revision", "material", "specification", "measurement", "result",
              "date", "signature", "equipment", "document_reference", "change_description", "other"]


class Fact(BaseModel):
    kind: str = Field(description="One of: " + ", ".join(FACT_KINDS))
    subject: str = Field(description="What the fact is about, e.g. 'Wall thickness', 'QA approval', 'Resin grade'")
    value: str = Field(description="The value exactly as written, e.g. '1.20 ±0.05', 'PC-245', '2026-09-03'. "
                                   "Use 'blank' for an empty signature/date field.")
    location: str = Field(description="The [bracketed label] the text came from, plus row/cell for spreadsheets, "
                                      "e.g. 'page 2' or 'sheet Control Plan, R5'")
    quote: str = Field(description="Short text copied character-for-character from the document "
                                   "(under 20 words) that shows this fact")


class Concern(BaseModel):
    severity: str = Field(description="critical, major or minor")
    what: str = Field(description="What is wrong, specific, with the values involved")
    location: str = Field(description="Same format as Fact.location")
    quote: str = Field(description="Exact short text from the document that shows the problem")
    why: str = Field(description="Why it matters for approval")


class FactCard(BaseModel):
    doc_type: str = Field(description="Best match from: " + ", ".join(DOC_TYPES))
    title: str = Field(description="Document title as written")
    doc_number: str = Field(default="", description="Document/record number, empty if none")
    revision: str = Field(default="", description="This document's own revision, empty if none")
    part_numbers: list[str] = Field(default_factory=list, description="Every part number that appears, as written")
    summary: str = Field(description="2-4 plain sentences: what this document is and what it shows")
    facts: list[Fact] = Field(default_factory=list)
    concerns: list[Concern] = Field(default_factory=list,
                                    description="Problems visible inside THIS document alone. Empty if none.")


# ---- stored form (after quote verification) --------------------------------------------
class CheckedFact(Fact):
    check: str = "unverified"        # verified | relocated | approximate | unverified
    found_in: str = ""               # unit label where the quote was actually found


class CheckedConcern(Concern):
    check: str = "unverified"
    found_in: str = ""


class StoredCard(BaseModel):
    file_name: str
    rel_path: str
    sha256: str
    model: str
    prompt_version: str
    created: str
    doc_type: str
    title: str
    doc_number: str = ""
    revision: str = ""
    part_numbers: list[str] = []
    summary: str
    facts: list[CheckedFact] = []
    concerns: list[CheckedConcern] = []
    notes: list[str] = []            # extraction warnings, chunk info
    vision: str = ""                 # transcription tag of the text it was built from ("" = no scanned pages)

    def check_counts(self) -> dict:
        out: dict[str, int] = {}
        for x in [*self.facts, *self.concerns]:
            out[x.check] = out.get(x.check, 0) + 1
        return out


# ---- cross-check findings (made by crosscheck.py in plain Python, never by the model) -----
FINDING_CATEGORIES = ["data_mismatch", "revision_mismatch", "failed_acceptance_criterion",
                      "missing_approval", "missing_document", "incomplete_traceability"]


class Evidence(BaseModel):
    file: str
    location: str                    # "page 1", "sheet Control Plan, R6", "section: Enclosed deliverables"
    quote: str                       # exact text from that location


class Finding(BaseModel):
    id: str                          # X01, X02 ... (stable order: severity, then check)
    check: str                       # which rule made it, e.g. "part_numbers"
    severity: str                    # critical | major | minor
    category: str                    # one of FINDING_CATEGORIES (same words as the answer key)
    what: str
    where: list[str]                 # "file: location" for every place involved
    why: str
    evidence: list[Evidence]
    basis: str                       # "document text" or "fact card (quote verified)"


class CheckRun(BaseModel):
    check: str
    status: str                      # ran | skipped
    findings: int
    note: str                        # what was compared, or why it was skipped


class CrosscheckReport(BaseModel):
    packet: str
    created: str
    cards_model: str
    ref_document: str                # the design record everything is compared against
    ref_part_number: str
    ref_revision: str
    ref_material: str
    findings: list[Finding]
    checks: list[CheckRun]
    files_without_cards: list[str]


# ---- story: what the model returns for each batch (flat; empty string = unknown) ------------
VERDICTS = ["ready", "ready_with_minor_fixes", "not_ready"]
ISSUE_STATUSES = ["open", "closed", "needs_human"]


class NewIssue(BaseModel):
    severity: str = Field(description="critical, major or minor")
    title: str = Field(description="Short label, under 10 words, e.g. 'OQ report missing QA approval'")
    what: str = Field(description="What is wrong, specific, with the values involved")
    file: str = Field(description="Exact file name the quote comes from")
    location: str = Field(description="Location as given on the fact card, e.g. 'page 2' or 'sheet Checklist, R15'")
    quote: str = Field(description="Exact quote from that file's fact card (fact or concern quote)")
    why: str = Field(description="Why it matters for approval")


class IssueChange(BaseModel):
    issue_id: str = Field(description="Existing issue id, e.g. 'I03'")
    new_status: str = Field(description="closed, needs_human or open")
    reason: str = Field(description="Why the status changes")
    file: str = Field(description="For 'closed': the file that resolves it. Otherwise empty")
    location: str = Field(description="For 'closed': where in that file. Otherwise empty")
    quote: str = Field(description="For 'closed': exact quote that proves it is resolved. Otherwise empty")


class StoryUpdate(BaseModel):
    overview: str = Field(description="What's going on: the packet, its purpose, who submitted it")
    parts_changing: str = Field(description="What part(s) are changing, from what to what")
    change_driver: str = Field(description="What is driving the change")
    change_makes_sense: str = Field(description="Whether the change and its evidence make sense")
    new_issues: list[NewIssue] = Field(default_factory=list)
    issue_changes: list[IssueChange] = Field(default_factory=list)
    questions_for_supplier: list[str] = Field(default_factory=list,
                                              description="The full current list of questions")
    verdict: str = Field(description="ready, ready_with_minor_fixes or not_ready")
    verdict_reasoning: str = Field(description="2-4 sentences naming the issues that drive the verdict")


# ---- story: stored form (built and kept by story.py) -----------------------------------------
class Issue(BaseModel):
    id: str                          # I01, I02 ... never renumbered
    source: str                      # crosscheck (owned by code) | review (raised by the model)
    key: str = ""                    # crosscheck: stable key used to match it on the next run
    check: str = ""                  # crosscheck rule name
    status: str = "open"             # open | closed | needs_human
    severity: str
    title: str
    what: str
    why: str
    where: list[str] = []
    evidence: list[Evidence] = []
    quote_check: str = ""            # review issues: verified | relocated | approximate | unverified
    opened_in: str = ""              # "batch 2", "cross-check"
    closed_by: str = ""              # 'file, location: "quote"' or what closed it
    history: list[str] = []


class ReviewedFile(BaseModel):
    file_name: str
    sha256: str
    batch: int
    vision: str = ""                 # same tag as the card: a new transcription means read it again


class MissingDoc(BaseModel):
    label: str
    level: str                       # required | enclosed | referenced
    request_status: str              # open | provided | not_available | not_needed
    note: str = ""
    cited_in: list[str] = []


class Story(BaseModel):
    packet: str
    model: str
    prompt_version: str
    created: str
    updated: str
    instructions: str = ""
    overview: str = ""
    parts_changing: str = ""
    change_driver: str = ""
    change_makes_sense: str = ""
    verdict: str = "not_ready"       # after the code's guard
    model_verdict: str = ""          # what the model said, before the guard
    verdict_reasoning: str = ""
    verdict_note: str = ""           # set by code: overrides, unfinished review
    questions_for_supplier: list[str] = []
    issues: list[Issue] = []
    received: list[str] = []         # "file (doc type)"
    missing: list[MissingDoc] = []
    reviewed_files: list[ReviewedFile] = []
    batches: list[str] = []          # one line per batch: what was read, what changed


# ---- chat ("talk to it") --------------------------------------------------------------------
class Citation(BaseModel):
    file: str = Field(description="Exact file name from the excerpts")
    location: str = Field(description="Location label from the excerpt, e.g. 'page 2' or 'sheet Checklist, R15'")
    quote: str = Field(description="Short text copied character-for-character from that excerpt")


class ChatAnswer(BaseModel):
    answer: str = Field(description="The answer in plain language. Say clearly if the packet doesn't say.")
    citations: list[Citation] = Field(default_factory=list,
                                      description="Where the answer comes from; empty if not in the packet")


# ---- vision: a page with no text layer, read from its image -------------------------------------
class PageTranscription(BaseModel):
    text: str = Field(description="Everything printed or written on the page, transcribed exactly, "
                                  "line by line, using the markers from the instructions")
    legibility: str = Field(description="good, partial or poor")
    notes: str = Field(default="", description="Anything a reviewer should know about reading this page, "
                                               "e.g. 'page is rotated', 'bottom edge cut off'. Empty if nothing")
