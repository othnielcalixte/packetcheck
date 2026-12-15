"""
Step 3: cross-check the packet in plain Python. No AI, no cost, same answer every run.

Each check compares one kind of fact across documents and returns Findings. Every finding
carries file + location + exact quote. The checks read two sources:
  - the extracted text (reader units), for anything a pattern can find reliably:
    part numbers, "Rev X", material grades, checklist rows, step numbers, spreadsheet rows.
    Quotes taken from here are exact by construction.
  - the fact cards, where PDF tables break into one-cell-per-line text and a pattern cannot
    pair a name with its value: drawing specs, dates, Cpk. Only facts whose quote passed
    the quote check are used.

Everything is compared against a reference, the "design record": the drawing, with the
cover letter / change request as fallback.

The checks, in order:
  part_numbers     near-miss part numbers (typo, swapped digits) + documents that never name the part
  revision         "<part number> Rev X" that differs from the drawing's revision
  material         material grades that differ from the drawing's material
  specs            each characteristic's tolerance vs. the drawing; characteristics missing
  measurements     measured values outside the drawing limits (dimensional results)
  capability       Cpk/Ppk below the stated requirement
  calibration      equipment used after its calibration due date
  dates            records dated after the submission (cover letter) date
  deliverables     documents listed (checklist, cover letter) or cited by another document
                   that are not in the packet; uses the reviewer's answers from `requests`
  pfmea_coverage   process-flow steps without a PFMEA row
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import cached_property
from typing import Callable

from .reader import DocText
from .schemas import (
    DOC_TYPES,
    CheckedFact,
    CheckRun,
    CrosscheckReport,
    Evidence,
    Finding,
    StoredCard,
)

SEVERITY_ORDER = {"critical": 0, "major": 1, "minor": 2}
EPS = 1e-6
CARD_BASIS = "fact card (quote verified)"
TEXT_BASIS = "document text"


# =========================================================================== documents
@dataclass
class Line:
    location: str  # "page 1" or "sheet Control Plan, R6"
    text: str  # the line / row, without the "R6: " prefix
    cells: list[str]  # spreadsheet cells; [text] for other files


_ROLE_HINTS = [  # used only when the model's doc_type is missing or "other"
    ("checklist", "ppap_checklist"), ("cover", "cover_letter"), ("drawing", "drawing"),
    ("dwg", "drawing"), ("process_flow", "process_flow"), ("pfmea", "pfmea"),
    ("control_plan", "control_plan"), ("msa", "msa"), ("grr", "msa"),
    ("dimensional", "dimensional_results"), ("capab", "capability_study"),
    ("material_cert", "material_cert"), ("coa", "material_cert"), ("calib", "calibration"),
    ("oq_protocol", "oq_protocol"), ("oq_report", "oq_report"),
    ("pq_protocol", "pq_protocol"), ("pq_report", "pq_report"),
]


def role_of(card: StoredCard) -> str:
    if card.doc_type in DOC_TYPES and card.doc_type != "other":
        return card.doc_type
    name = re.sub(r"[\s-]+", "_", card.file_name.lower())
    return next((role for hint, role in _ROLE_HINTS if hint in name), card.doc_type or "other")


@dataclass
class Doc:
    card: StoredCard
    text: DocText

    @property
    def name(self) -> str:
        return self.card.file_name

    @cached_property
    def role(self) -> str:
        return role_of(self.card)

    @property
    def is_sheet(self) -> bool:
        return self.text.ext in (".xlsx", ".xlsm")

    @cached_property
    def lines(self) -> list[Line]:
        out = []
        for u in self.text.units:
            for raw in u.text.splitlines():
                m = re.match(r"R(\d+):\s?(.*)", raw) if self.is_sheet else None
                if m:
                    out.append(Line(f"{u.label}, R{m[1]}", m[2], m[2].split(" | ")))
                elif raw.strip():
                    out.append(Line(u.label, raw.strip(), [raw.strip()]))
        return out

    @cached_property
    def flat(self) -> str:
        """All text on one line per unit, so PDF table cells split over lines can be searched."""
        return "\n".join(" ".join(u.text.split()) for u in self.text.units)

    def facts(self, *kinds: str) -> list[CheckedFact]:
        return [
            f for f in self.card.facts
            if f.check != "unverified" and (not kinds or f.kind in kinds)
        ]

    def first_line(self) -> Line:
        return next(
            (l for l in self.lines if "SYNTHETIC" not in l.text),
            self.lines[0] if self.lines else Line("whole document", "", [""]),
        )


def ev(doc: Doc, line: Line, quote: str = "") -> Evidence:
    return Evidence(file=doc.name, location=line.location, quote=(quote or line.text)[:240])


def ev_fact(doc: Doc, f: CheckedFact) -> Evidence:
    loc = f.location if f.check == "verified" else (f.found_in or f.location)
    return Evidence(file=doc.name, location=loc, quote=f.quote)


def _finding(check, severity, category, what, why, evidence, basis=TEXT_BASIS) -> Finding:
    where = list(dict.fromkeys(f"{e.file}: {e.location}" for e in evidence))
    return Finding(id="", check=check, severity=severity, category=category, what=what,
                   where=where, why=why, evidence=evidence, basis=basis)


# =========================================================================== small helpers
def bounded(core: str) -> re.Pattern:
    """Match `core` only as a whole token: '7741-0215' must not match inside 'CP-7741-0215'.
    Underscores and dots count as boundaries, so tokens inside file names still match."""
    return re.compile(rf"(?<![A-Za-z0-9-]){core}(?![A-Za-z0-9-])", re.I)


def shape_pattern(token: str, letters_literal: bool) -> re.Pattern:
    """A pattern for tokens with the same shape: '7741-0215' -> any 4 digits, '-', 4 digits.
    letters_literal=True keeps letters fixed ('PC-245' -> 'PC-' + 3 digits)."""
    core = "".join(
        r"\d" if ch.isdigit()
        else (re.escape(ch) if letters_literal else "[A-Za-z]") if ch.isalpha()
        else re.escape(ch)
        for ch in token
    )
    return bounded(core)


def edit_distance(a: str, b: str) -> int:
    """Typo distance: insert, delete, replace, or swap two neighbours each count as 1."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


def is_swap(a: str, b: str) -> bool:
    diff = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
    return len(a) == len(b) and len(diff) == 2 and diff[1] == diff[0] + 1 \
        and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_DATE_RES = [
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), lambda m: (int(m[1]), int(m[2]), int(m[3]))),
    (re.compile(r"\b(\d{1,2})[-\s]([A-Za-z]{3})[A-Za-z]*\.?[-\s,]+(\d{4})\b"),
     lambda m: (int(m[3]), _MONTHS.get(m[2].lower(), 0), int(m[1]))),
    (re.compile(r"\b([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{1,2}),?\s+(\d{4})\b"),
     lambda m: (int(m[3]), _MONTHS.get(m[1].lower(), 0), int(m[2]))),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),  # US style: month/day/year
     lambda m: (int(m[3]), int(m[1]), int(m[2]))),
]


def find_dates(s: str) -> list[date]:
    out = []
    for rx, parts in _DATE_RES:
        for m in rx.finditer(s or ""):
            try:
                out.append(date(*parts(m)))
            except ValueError:
                pass
    return out


# ---- specifications: "1.20 ±0.05", "3.20 +0.05 / 0.00", "1.2 | ±0.05" (spreadsheet cells)
_NUM = r"(?:\d+(?:\.\d+)?|\.\d+)"
_TOL = re.compile(
    rf"(?P<nom>{_NUM})\s*(?:mm|in)?\s*(?:\|\s*)?"
    rf"(?:(?:±|\+/-|\+-)\s*(?P<pm>{_NUM})|\+\s*(?P<up>{_NUM})\s*/\s*[-−]?\s*(?P<dn>{_NUM}))"
)
_RANGE = re.compile(rf"(?P<lo>\d+\.\d+)\s*(?:-|–|to)\s*(?P<hi>\d+\.\d+)")
_TOL_CELL = re.compile(r"±|\+/-|^\s*\+\s*\.?\d")


@dataclass
class Spec:
    key: str  # normalized characteristic name, e.g. "wall thickness"
    label: str  # as written
    lo: float
    hi: float
    text: str  # the spec as written, e.g. "1.20 ±0.05"
    ctq: bool
    evidence: Evidence
    basis: str

    def show(self) -> str:
        return f"{self.text} ({self.lo:g} to {self.hi:g})"


def parse_spec(s: str, allow_range: bool = False) -> tuple[float, float, str] | None:
    m = _TOL.search(s or "")
    if m:
        nom = float(m["nom"])
        if m["pm"]:
            lo, hi = nom - float(m["pm"]), nom + float(m["pm"])
        else:
            lo, hi = nom - float(m["dn"]), nom + float(m["up"])
        return round(lo, 6), round(hi, 6), m[0].replace(" | ", " ")
    m = _RANGE.search(s or "") if allow_range else None
    if m and float(m["lo"]) < float(m["hi"]):
        return float(m["lo"]), float(m["hi"]), m[0]
    return None


def char_key(s: str) -> str:
    """'Wall thickness (balloon 3), CTQ' and '3. Wall thickness' -> 'wall thickness'."""
    s = re.sub(r"\(.*?\)", " ", (s or "").lower())
    s = re.sub(r"\bballoon\s*\d+\b|\bctq\b|\bcharacteristic\b", " ", s)
    s = re.sub(r"^\s*\d+\s*[.)-]?\s*", "", s)
    return " ".join(re.sub(r"[^a-z]+", " ", s).split())


def same_char(drawing_key: str, other_key: str) -> bool:
    if not drawing_key or not other_key:
        return False
    a, b = set(drawing_key.split()), set(other_key.split())
    return drawing_key == other_key or (a <= b and len(b) <= len(a) + 1)


def is_ctq(text: str) -> bool:
    t = text.lower()
    return "ctq" in t and not re.search(r"ctq\W{0,3}(no|n|-)\b", t)


# =========================================================================== reference
_GRADE_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]*")
ID_TOKEN = re.compile(r"(?<![A-Za-z0-9-])[A-Z][A-Z0-9]*-[A-Z0-9-]*\d(?![A-Za-z0-9-])")


def grade_token(value: str) -> str:
    """'PC-245 POLYCARBONATE, NATURAL' -> 'PC-245'; 'Makrolon 2458' -> 'Makrolon 2458'."""
    toks = _GRADE_TOKEN.findall(value or "")
    for i, t in enumerate(toks):
        if any(c.isdigit() for c in t) and not re.fullmatch(r"\d{4,5}-\d+", t):
            if t.isdigit() and i and toks[i - 1].isalpha():
                return f"{toks[i - 1]} {t}"
            return t.rstrip(".")
    return ""


def clean_pn(pn: str) -> str:
    return (pn or "").split("(")[0].strip().split(" ")[0].upper()


@dataclass
class Reference:
    doc: Doc | None = None
    part_number: str = ""
    revision: str = ""
    material: str = ""
    material_evidence: Evidence | None = None
    old_materials: set[str] = field(default_factory=set)


CHANGE_ROLES = {"cover_letter", "change_request", "deviation", "drawing"}


def find_reference(docs: list[Doc]) -> Reference:
    ref = Reference()
    drawings = [d for d in docs if d.role == "drawing"]
    letters = [d for d in docs if d.role in ("cover_letter", "change_request")]
    counts = Counter(clean_pn(p) for d in docs for p in d.card.part_numbers if clean_pn(p))
    ref.doc = drawings[0] if drawings else (letters[0] if letters else None)
    if ref.doc:
        pns = [clean_pn(p) for p in ref.doc.card.part_numbers if clean_pn(p)]
        ref.part_number = max(pns, key=lambda p: counts[p]) if pns else ""
    if not ref.part_number and counts:
        ref.part_number = counts.most_common(1)[0][0]

    if drawings and drawings[0].card.revision:
        ref.revision = re.sub(r"(?i)^rev(ision)?\.?\s*", "", drawings[0].card.revision).strip()
    else:
        for d in letters:
            m = re.search(r"\bto\s+(?i:rev(?:ision)?)\.?\s*([A-Z0-9]{1,2})\b", d.flat)
            if m:
                ref.revision = m[1]
                break

    sources = [(d, f) for d in drawings for f in d.facts("material")]
    sources += [(d, f) for d in letters for f in d.facts("material")
                if re.search(r"new|replacement|rev\s*[a-z0-9]\)?$|required", f.subject, re.I)]
    for d, f in sources:
        tok = grade_token(f.value)
        if tok and re.search(re.escape(tok), d.flat, re.I):
            ref.material, ref.material_evidence = tok, ev_fact(d, f)
            break
    if ref.material:  # grades mentioned next to "from ... to" / "discontinued" are the old ones
        pat = shape_pattern(ref.material, letters_literal=True)
        for d in drawings + letters:
            for line in d.flat.split(". "):
                grades = {g.upper() for g in pat.findall(line)}
                if ref.material.upper() in grades or re.search(r"discontinu|replac|old", line, re.I):
                    if re.search(r"\bfrom\b|discontinu|replac|previous|old|currently", line, re.I):
                        ref.old_materials |= grades - {ref.material.upper()}
    return ref


@dataclass
class Ctx:
    docs: list[Doc]
    ref: Reference
    file_names: list[str]  # every file in the packet folder (readable or not)
    answers: dict = field(default_factory=dict)  # reviewer answers to missing-document requests

    def by_role(self, *roles: str) -> list[Doc]:
        return [d for d in self.docs if d.role in roles]


CheckResult = tuple[list[Finding], str]


# =========================================================================== checks
PN_EXPECTED = {"process_flow", "pfmea", "control_plan", "dimensional_results", "capability_study",
               "oq_protocol", "oq_report", "pq_protocol", "pq_report", "psw"}


def check_part_numbers(ctx: Ctx) -> CheckResult:
    """Near-miss part numbers (1-2 characters off, or two digits swapped) and documents that
    should name the part but never do."""
    ref = ctx.ref.part_number
    if not ref:
        return [], "skipped: no reference part number (no drawing or cover letter card)"
    pat = shape_pattern(ref, letters_literal=False)
    variants: dict[str, list[tuple[Doc, Line]]] = {}
    ref_hit: tuple[Doc, Line] | None = None
    for d in ctx.docs:
        for ln in d.lines:
            for m in pat.finditer(ln.text):
                tok = m[0].upper()
                if tok != ref:
                    variants.setdefault(tok, []).append((d, ln))
                elif ref_hit is None or (d is ctx.ref.doc and ref_hit[0] is not ctx.ref.doc):
                    ref_hit = (d, ln)  # prefer quoting the drawing for the correct number
    out = []
    for tok, hits in sorted(variants.items()):
        dist = edit_distance(tok, ref)
        if dist > 2:
            continue  # a genuinely different number (another part, a document number ...)
        docs_with = sorted({d.name for d, _ in hits})
        how = "two characters swapped" if is_swap(tok, ref) else f"{dist} character(s) different"
        single = len(docs_with) == 1
        evidence = list({(d.name, l.location): ev(d, l) for d, l in hits}.values())
        if ref_hit:
            evidence.append(ev(*ref_hit))
        out.append(_finding(
            "part_numbers", "major" if single else "minor", "data_mismatch",
            f"{', '.join(docs_with)} {'gives' if single else 'give'} part number {tok}; "
            f"the design record uses {ref} ({how}).",
            "A one-off variant of the part number looks like a typo: the document may not be tied "
            "to the part under review, which breaks traceability." if single else
            f"{tok} appears in {len(docs_with)} documents, so it may be a real, different part "
            "(e.g. a component). Confirm with the supplier.",
            evidence,
        ))
    ref_rx = bounded(re.escape(ref))
    variant_docs = {d.name for hits in variants.values() for d, _ in hits}
    for d in ctx.docs:
        if d.role in PN_EXPECTED and d.name not in variant_docs and not ref_rx.search(d.flat):
            out.append(_finding(
                "part_numbers", "minor", "incomplete_traceability",
                f"{d.name} never states the part number {ref} (only its file name does).",
                "A record that doesn't name its part can't be shown to apply to the part under "
                "approval (the file name alone is not part of the controlled record).",
                [ev(d, d.first_line())],  # its header, to show what the document does say
            ))
    return out, f"reference part number {ref}; looked for same-shaped numbers in {len(ctx.docs)} files"


_REV_AFTER_PN = r"[\s,;:()_-]*(?i:rev(?:ision)?)\.?\s*:?\s*([A-Z0-9]{1,2})(?![A-Za-z0-9])"


def check_revision(ctx: Ctx) -> CheckResult:
    """'<part number> Rev X' in a record must match the drawing revision. Documents that describe
    the change itself (cover letter, change request, the drawing) are skipped: they mention the
    old revision on purpose."""
    ref, rev = ctx.ref.part_number, ctx.ref.revision
    if not (ref and rev):
        return [], "skipped: need both a reference part number and a drawing revision"
    rx = re.compile(re.escape(ref) + _REV_AFTER_PN, re.I)
    out = []
    for d in ctx.docs:
        if d.role in CHANGE_ROLES:
            continue
        bad: dict[str, tuple[Evidence, str]] = {}  # wrong revision -> (evidence, basis)
        # search line by line, then each unit as one line (PDF text can wrap mid-sentence)
        for ln in d.lines + [Line(u.label, " ".join(u.text.split()), []) for u in d.text.units]:
            for m in rx.finditer(ln.text):
                after, before = ln.text[m.end():m.end() + 8], ln.text[max(0, m.start() - 25):m.start()]
                if re.match(r"\s*(to|->|→)\s", after) or re.search(r"\bfrom\b", before, re.I):
                    continue  # "Rev C to Rev D": a description of the change
                if m[1].upper() != rev.upper() and m[1].upper() not in bad:
                    s, e = max(0, m.start() - 40), min(len(ln.text), m.end() + 40)
                    bad[m[1].upper()] = (ev(d, ln, ln.text[s:e].strip()), TEXT_BASIS)
        if not bad:  # the text never says "<part number> Rev X" together: try the card facts
            for f in d.facts("revision"):
                m = re.fullmatch(r"\s*(?i:rev(?:ision)?)?\.?\s*([A-Z0-9]{1,2})\s*", f.value)
                if m and re.search(r"part|drawing|design", f.subject, re.I) \
                        and m[1].upper() != rev.upper():
                    bad[m[1].upper()] = (ev_fact(d, f), CARD_BASIS)
        for found, (e, basis) in bad.items():
            out.append(_finding(
                "revision", "major", "revision_mismatch",
                f"{d.name} refers to {ref} Rev {found}; the design record is Rev {rev}.",
                "The record is tied to a different revision than the one submitted, so it's unclear "
                "whether it covers the changed design.",
                [e], basis,
            ))
    return out, f"design record {ref} Rev {rev}; change-describing documents skipped"


def check_material(ctx: Ctx) -> CheckResult:
    """Material grades with the same shape as the drawing's (e.g. PC-210 vs PC-245). A document
    that names some grade but never the required one is flagged; critical for a material cert."""
    mat = ctx.ref.material
    if not mat:
        return [], "skipped: no material found on the drawing's card"
    pat = shape_pattern(mat, letters_literal=True)
    out = []
    for d in ctx.docs:
        if d is ctx.ref.doc:
            continue
        found: dict[str, Line] = {}
        for ln in d.lines:
            for m in pat.finditer(ln.text):
                found.setdefault(m[0].upper(), ln)
        if not found or mat.upper() in found:
            continue
        other = ", ".join(sorted(found))
        old = sorted(set(found) & ctx.ref.old_materials)
        cert = d.role == "material_cert"
        why = ("The material certificate is the proof that the required material was used. "
               if cert else "") + (f"{', '.join(old)} is the material being replaced by this change. "
                                   if old else "")
        out.append(_finding(
            "material", "critical" if cert else "major", "data_mismatch",
            f"{d.name} names material {other}; the design record requires {mat}.",
            why + "This record does not support the material that was approved.",
            [ev(d, ln) for ln in found.values()]
            + ([ctx.ref.material_evidence] if ctx.ref.material_evidence else []),
        ))
    old = f" (old: {', '.join(sorted(ctx.ref.old_materials))})" if ctx.ref.old_materials else ""
    return out, f"required material {mat}{old}"


def drawing_specs(ctx: Ctx) -> list[Spec]:
    specs: dict[str, Spec] = {}
    d = ctx.ref.doc if ctx.ref.doc and ctx.ref.doc.role == "drawing" else None
    if not d:
        return []
    if d.is_sheet:
        for s in sheet_specs(d, None):
            specs.setdefault(s.key, s)
    for f in d.facts("specification"):
        key, p = char_key(f.subject), parse_spec(f.value, allow_range=True)
        if key and p and key not in specs:
            specs[key] = Spec(key, f.subject, p[0], p[1], p[2], is_ctq(f.subject + " " + f.value),
                              ev_fact(d, f), CARD_BASIS)
    return list(specs.values())


def sheet_specs(d: Doc, keys: list[str] | None) -> list[Spec]:
    """Spreadsheet rows like '3. Wall thickness | 1.20 ±0.10 | CMM-02' -> Spec.
    keys=None accepts any characteristic name (used for a drawing kept in Excel)."""
    out = []
    for ln in d.lines:
        for i, cell in enumerate(ln.cells):
            k = char_key(cell)
            if not k or (keys is not None and not any(same_char(dk, k) for dk in keys)):
                continue
            rest = " | ".join(ln.cells[i + 1:])
            p = parse_spec(rest)
            if p:
                k = next((dk for dk in keys or [] if same_char(dk, k)), k)
                quote = " | ".join(ln.cells[i:])[: len(cell) + 3 + _TOL.search(rest).end()]
                out.append(Spec(k, cell, p[0], p[1], p[2], is_ctq(ln.text), ev(d, ln, quote),
                                TEXT_BASIS))
            break
    return out


def doc_specs(d: Doc, keys: list[str]) -> list[Spec]:
    if d.is_sheet:
        found = sheet_specs(d, keys)
        if found:
            return found
    out = []
    for f in d.facts("specification"):
        k = char_key(f.subject)
        dk = next((x for x in keys if same_char(x, k)), "")
        p = parse_spec(f.value, allow_range=True)
        if dk and p:
            out.append(Spec(dk, f.subject, p[0], p[1], p[2], False, ev_fact(d, f), CARD_BASIS))
    return out


COVERAGE_ROLES = {"control_plan", "dimensional_results"}


def check_specs(ctx: Ctx) -> CheckResult:
    """Every characteristic's limits must match the drawing. Looser than the drawing = major
    (bad parts could pass). Tighter = minor (inconsistent but safe). Control plans and dimensional
    results must also cover every drawing characteristic."""
    ref_specs = drawing_specs(ctx)
    if not ref_specs:
        return [], "skipped: no characteristics with tolerances found on the drawing"
    by_key = {s.key: s for s in ref_specs}
    keys = list(by_key)
    out, notes = [], []
    for d in ctx.docs:
        if d is ctx.ref.doc:
            continue
        specs = doc_specs(d, keys)
        if d.role in COVERAGE_ROLES:
            seen = {s.key for s in specs} | {
                k for k in keys if re.search(r"\b" + re.escape(k) + r"\b", char_key(d.flat))}
            missing = [by_key[k] for k in keys if k not in seen]
            notes.append(f"{d.name}: {len(keys) - len(missing)}/{len(keys)} characteristics")
            for s in missing:
                out.append(_finding(
                    "specs", "major" if s.ctq else "minor", "incomplete_traceability",
                    f"{d.name} has no entry for drawing characteristic '{s.label}' {s.show()}.",
                    ("It is a CTQ characteristic. " if s.ctq else "")
                    + "Every drawing characteristic should be controlled and measured.",
                    [ev(d, d.first_line()), s.evidence],
                    s.basis,
                ))
        for s in specs:
            r = by_key[s.key]
            if abs(s.lo - r.lo) < EPS and abs(s.hi - r.hi) < EPS:
                continue
            looser = s.lo < r.lo - EPS or s.hi > r.hi + EPS
            out.append(_finding(
                "specs", "major" if looser else "minor", "data_mismatch",
                f"{d.name} gives {r.label.split('(')[0].strip()} as {s.show()}; "
                f"the drawing says {r.show()}.",
                (f"Parts up to {max(r.lo - s.lo, s.hi - r.hi):g} outside the drawing limit would "
                 "be accepted. " if looser else
                 "Tighter than the drawing: not a risk to the part, but the documents disagree. ")
                + ("This is a CTQ characteristic." if r.ctq else ""),
                [s.evidence, r.evidence],
                CARD_BASIS if CARD_BASIS in (s.basis, r.basis) else TEXT_BASIS,
            ))
    return out, f"{len(keys)} drawing characteristics. " + "; ".join(notes)


_RESULT_WORD = re.compile(r"\b(accept(?:ed)?|pass(?:ed)?|ok|conform(?:s|ing)?|reject(?:ed)?|fail(?:ed)?|nok|nc)\b", re.I)


def check_measurements(ctx: Ctx) -> CheckResult:
    """Dimensional-results spreadsheets: every measured value must be inside the drawing limits.
    Out of tolerance but marked ACCEPT/PASS = critical."""
    ref_specs = {s.key: s for s in drawing_specs(ctx)}
    sheets = [d for d in ctx.by_role("dimensional_results") if d.is_sheet]
    if not sheets:
        return [], "skipped: no dimensional results spreadsheet (PDF results are left to the fact cards)"
    out, rows = [], 0
    for d in sheets:
        header: list[str] = []
        for ln in d.lines:
            low = [c.lower() for c in ln.cells]
            if any("characteristic" in c or c in ("feature", "dimension") for c in low):
                header = ln.cells
                continue
            for i, cell in enumerate(ln.cells):
                k = char_key(cell)
                key = next((rk for rk in ref_specs if same_char(rk, k)), "")
                own = parse_spec(" | ".join(ln.cells[i + 1:])) if k else None
                if not (key or own):
                    continue
                j = next((x for x in range(i + 1, len(ln.cells)) if _TOL_CELL.search(ln.cells[x])), None)
                if j is None:
                    break
                lo, hi = (ref_specs[key].lo, ref_specs[key].hi) if key else own[:2]
                result = next((m[0] for c in reversed(ln.cells) if (m := _RESULT_WORD.search(c))), "")
                bad = []
                for x in range(j + 1, len(ln.cells)):
                    if re.fullmatch(r"-?\d+(?:\.\d+)?", ln.cells[x].strip()):
                        v = float(ln.cells[x])
                        if v < lo - EPS or v > hi + EPS:
                            name = header[x] if x < len(header) and header[x] else f"column {x + 1}"
                            bad.append(f"{name} = {ln.cells[x]}")
                rows += 1
                if bad:
                    accepted = result.lower().startswith(("accept", "pass", "ok", "conform"))
                    out.append(_finding(
                        "measurements", "critical" if accepted else "major",
                        "failed_acceptance_criterion",
                        f"{d.name}: {cell} {', '.join(bad)} is outside {lo:g} to {hi:g}"
                        + (f", yet the row is marked {result}." if accepted else "."),
                        ("A nonconforming measurement was dispositioned as acceptable. " if accepted
                         else "A sample is out of tolerance. ")
                        + ("This is a CTQ characteristic." if key and ref_specs[key].ctq else ""),
                        [ev(d, ln)] + ([ref_specs[key].evidence] if key else []),
                    ))
                break
    return out, f"{rows} measured rows checked against drawing limits"


def _sentence(text: str, rx: re.Pattern) -> str:
    """The sentence of `text` that matches rx (so quotes don't stop mid-sentence)."""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if rx.search(s):
            return s.strip()
    return text[:120]


def check_capability(ctx: Ctx) -> CheckResult:
    """Cpk/Ppk per characteristic vs. the stated requirement (default 1.33). Also points out a
    conclusion that claims everything passes."""
    caps = ctx.by_role("capability_study")
    if not caps:
        return [], "skipped: no capability study in the packet"
    req_rx = re.compile(r"\b[cp]pk\s*(?:>=|≥|>|of at least|min(?:imum)?\.?)\s*(\d+(?:\.\d+)?)", re.I)
    reqs = [float(m[1]) for d in ctx.docs for m in req_rx.finditer(d.flat)]
    req = max(reqs) if reqs else 1.33
    ref_specs = {s.key: s for s in drawing_specs(ctx)}
    val_rx = re.compile(r"\b([cp]pk)\b\D{0,10}?(\d+(?:\.\d+)?)", re.I)
    claim_rx = re.compile(r"all characteristics (meet|pass|are capable)|process is capable", re.I)
    out, checked = [], 0
    for d in caps:
        claim = next((ln for ln in d.lines if claim_rx.search(ln.text)), None)
        req_line = next((ln for ln in d.lines if req_rx.search(ln.text)), None)
        seen = set()
        for f in d.facts("result", "measurement", "specification"):
            m = val_rx.search(f"{f.subject} {f.value}")
            k = char_key(re.sub(r"(?i)\b[cp]pk\b", "", f.subject))
            key = next((rk for rk in ref_specs if same_char(rk, k)), "" if ref_specs else k)
            if not (m and key) or key in seen:
                continue
            seen.add(key)
            checked += 1
            if float(m[2]) < req - EPS:
                ctq = key in ref_specs and ref_specs[key].ctq
                out.append(_finding(
                    "capability", "critical" if ctq else "major", "failed_acceptance_criterion",
                    f"{d.name}: {f.subject} {m[1]} = {m[2]}, below the required {req:g}"
                    + (f", but the conclusion says \"{_sentence(claim.text, claim_rx)}\"" if claim else "."),
                    ("This is a CTQ characteristic: the process is not shown capable. " if ctq
                     else "The process is not shown capable for this characteristic. ")
                    + ("The report's conclusion contradicts its own data." if claim else ""),
                    [ev_fact(d, f)] + [ev(d, x) for x in (claim, req_line) if x],
                    CARD_BASIS,
                ))
    return out, f"{checked} Cpk/Ppk values vs. requirement {req:g}"


_USE_DATE = re.compile(r"execut|inspect|measur|\brun|study|test|perform|sampl|conduct", re.I)
_NOT_USE = re.compile(r"due|expir|calibrat|approv|sign|prepar|review|issue|effective|manufact|"
                      r"letter|ship|notice|revision|\brev\b|print", re.I)


def check_calibration(ctx: Ctx) -> CheckResult:
    """Equipment with a calibration certificate in the packet: any record that mentions that
    equipment and was executed/inspected/run after the calibration due date is flagged."""
    certs = ctx.by_role("calibration")
    if not certs:
        return [], "skipped: no calibration certificate in the packet"
    out, notes = [], []
    for c in certs:
        due_facts = [(f, max(find_dates(f.value))) for f in c.facts("date")
                     if re.search(r"due|expir|next|valid", f.subject, re.I) and find_dates(f.value)]
        assets = {t for f in c.facts("equipment") for t in ID_TOKEN.findall(f.value.upper())}
        assets |= set(ID_TOKEN.findall(c.card.doc_number.upper()))
        assets = {a for a in assets if bounded(re.escape(a)).search(c.flat)}
        if not (due_facts and assets):
            notes.append(f"{c.name}: no equipment ID or due date on its card")
            continue
        due_fact, due = due_facts[0]
        for asset in sorted(assets):
            notes.append(f"{asset} due {due}")
            arx = bounded(re.escape(asset))
            for d in ctx.docs:
                if d is c or not arx.search(d.flat):
                    continue
                late = [(f, dt) for f in d.facts("date")
                        if _USE_DATE.search(f.subject) and not _NOT_USE.search(f.subject)
                        for dt in [max(find_dates(f.value), default=None)] if dt and dt > due]
                if not late:
                    continue
                f, used = max(late, key=lambda x: x[1])
                use_line = next(ln for ln in d.lines if arx.search(ln.text)) if any(
                    arx.search(ln.text) for ln in d.lines) else None
                out.append(_finding(
                    "calibration", "major", "data_mismatch",
                    f"{d.name}: {f.subject} {used} with {asset}, but {asset}'s calibration "
                    f"was due {due} ({(used - due).days} days overdue).",
                    "Measurements from equipment past its calibration due date are not valid "
                    "evidence; the data may need to be re-measured or justified.",
                    [ev_fact(d, f)] + ([ev(d, use_line)] if use_line else []) + [ev_fact(c, due_fact)],
                    CARD_BASIS,
                ))
    return out, "; ".join(notes)


def check_dates(ctx: Ctx) -> CheckResult:
    """No record should be executed, signed or approved after the submission date."""
    sub = None
    for d in ctx.by_role("cover_letter", "psw"):
        for f in d.facts("date"):
            if re.search(r"letter|submi|^date$|warrant", f.subject, re.I) and find_dates(f.value):
                sub, sub_ev = max(find_dates(f.value)), ev_fact(d, f)
                break
        if sub:
            break
    if not sub:
        return [], "skipped: no submission date found on the cover letter / PSW card"
    out = []
    for d in ctx.docs:
        if d.role in ("cover_letter", "psw"):
            continue
        for f in d.facts("date"):
            if re.search(r"due|expir|valid|next|effective|discontinu", f.subject, re.I):
                continue
            late = [x for x in find_dates(f.value) if x > sub]
            if late:
                out.append(_finding(
                    "dates", "major", "data_mismatch",
                    f"{d.name}: {f.subject} {max(late)} is after the submission date {sub}.",
                    "A record dated after the packet was submitted wasn't part of the evidence at "
                    "submission, or the date is wrong.",
                    [ev_fact(d, f), sub_ev], CARD_BASIS,
                ))
    return out, f"submission date {sub}"


_DELIVERABLE_ROLES = [
    (r"pq\s*report|performance qualification report", "pq_report"),
    (r"pq\s*protocol|performance qualification protocol", "pq_protocol"),
    (r"oq\s*report|operational qualification report", "oq_report"),
    (r"oq\s*protocol|operational qualification protocol", "oq_protocol"),
    (r"\biq\b|installation qualification", "iq"),
    (r"warrant|\bpsw\b", "psw"), (r"cover letter", "cover_letter"),
    (r"checklist", "ppap_checklist"), (r"drawing|design record", "drawing"),
    (r"process flow", "process_flow"), (r"pfmea|process fmea", "pfmea"),
    (r"control plan", "control_plan"), (r"\bmsa\b|gage r&?r|measurement system", "msa"),
    (r"dimensional", "dimensional_results"), (r"capabilit|process stud", "capability_study"),
    (r"material cert|certificate of analysis|\bcoa\b", "material_cert"),
    (r"calibration", "calibration"),
]
_FILE_REF = re.compile(r"[\w\-.()]+\.(?:pdf|docx?|xlsx?|xlsm|csv|txt)\b", re.I)
# references to standards are not documents the supplier should send
_STANDARD = re.compile(r"\b(ISO|IEC|ASTM|ASME|AIAG|ANSI|USP|EN|DIN|JIS|SAE|IPC|MIL|CFR|FDA|ICH|UL)\b")
_SELF_REF = re.compile(r"document (no|number)|doc\.? no|record number|report number|protocol "
                       r"document number|^(control plan|process flow) (no|number)", re.I)
LEVEL_SEVERITY = {"required": "critical", "enclosed": "major", "referenced": "minor"}
_LEVEL_RANK = {"required": 0, "enclosed": 1, "referenced": 2}


@dataclass
class Missing:
    """A document the packet points to that is not in the folder."""
    label: str
    tokens: set[str]  # document numbers, e.g. {"PQR-7741-01"}
    roles: set[str]  # document types, e.g. {"pq_report"}
    level: str  # required (checklist says Y) | enclosed (cover letter) | referenced (cited)
    evidence: list[Evidence]
    sources: list[str]

    @property
    def key(self) -> str:
        """Stable name used to remember the reviewer's answer between runs."""
        if self.tokens:
            return " + ".join(sorted(self.tokens))
        if self.roles:
            return "type: " + " + ".join(sorted(self.roles))
        return " ".join(re.findall(r"[a-z0-9]+", self.label.lower()))


def first_per_place(evidence: list[Evidence]) -> list[Evidence]:
    """One evidence item per file + location, keeping the first (fullest) quote."""
    seen: dict[tuple[str, str], Evidence] = {}
    for e in evidence:
        seen.setdefault((e.file, e.location), e)
    return list(seen.values())


def roles_for(text: str) -> set[str]:
    return {r for rx, r in _DELIVERABLE_ROLES if re.search(rx, text, re.I)}


def find_missing(ctx: Ctx) -> tuple[list[Missing], int, int]:
    """Every document the packet points to (checklist rows, cover-letter enclosures, and
    references inside documents, from the cards) that is not in the folder.
    Matched by file name, then by document number (e.g. PQR-7741-01), then by document type.
    Returns (missing, how many references were checked, how many were too vague to resolve)."""
    names_up = [n.upper() for n in ctx.file_names]
    stems_up = {n.rsplit(".", 1)[0] for n in names_up}
    doc_numbers = {d.card.doc_number.upper() for d in ctx.docs if d.card.doc_number}
    roles_present = {d.role for d in ctx.docs}

    def id_present(tok: str) -> bool:
        rx = bounded(re.escape(tok))
        return tok in doc_numbers or any(rx.search(n.replace("_", " ")) for n in names_up)

    def file_present(ref: str) -> bool:
        up = ref.upper()
        return up in names_up or up.rsplit(".", 1)[0] in stems_up

    missing: list[Missing] = []

    def add(label, tokens, roles, level, evidence, source):
        for m in missing:  # the same document cited in several places -> one entry
            if (tokens and m.tokens & tokens) or (roles and roles == m.roles and not (tokens and m.tokens)):
                m.tokens |= tokens
                if _LEVEL_RANK[level] < _LEVEL_RANK[m.level]:
                    m.level = level
                m.evidence.append(evidence)
                m.sources.append(source)
                return
        missing.append(Missing(label, set(tokens), set(roles), level, [evidence], [source]))

    checked = vague = 0
    # 1. checklist rows: Required / Submitted / File reference
    for d in ctx.by_role("ppap_checklist"):
        hdr = None
        for ln in d.lines:
            low = [c.lower() for c in ln.cells]
            if hdr is None:
                if any("required" in c or "submitted" in c for c in low):
                    hdr = {
                        "req": next((i for i, c in enumerate(low) if "required" in c), None),
                        "sub": next((i for i, c in enumerate(low) if "submit" in c), None),
                        "ref": next((i for i, c in enumerate(low) if "file" in c or "reference" in c), None),
                    }
                continue
            cell = lambda k: ln.cells[hdr[k]].strip() if hdr[k] is not None and hdr[k] < len(ln.cells) else ""
            element, req, sub, ref = ln.cells[0], cell("req").upper(), cell("sub").upper(), cell("ref")
            if req in ("N", "NO", "N/A", "NA") or not element:
                continue
            checked += 1
            level = "required" if req in ("Y", "YES", "X") else "enclosed"
            source = f"checklist (Required {req or '?'}, Submitted {sub or '?'})"
            if ref:
                toks = set(ID_TOKEN.findall(ref.upper().replace("_", " ")))
                if file_present(ref) or (toks and any(id_present(t) for t in toks)):
                    continue  # there (possibly renamed)
                add(f"{element} ({ref})", toks, roles_for(element), level, ev(d, ln), source)
            elif sub in ("Y", "YES", "X") and roles_for(element) and not roles_for(element) & roles_present:
                add(element, set(), roles_for(element), level, ev(d, ln), source)

    # 2. cover letter: the list of enclosures
    for d in ctx.by_role("cover_letter"):
        for u in d.text.units:
            if not re.search(r"enclos|attach|deliverable", u.label + u.text[:200], re.I):
                continue
            for raw in u.text.splitlines():
                if not raw.startswith("- "):
                    continue
                item = raw[2:].strip()
                checked += 1
                toks, roles = set(ID_TOKEN.findall(item.upper())), roles_for(item)
                if toks:
                    if any(id_present(t) for t in toks):
                        continue
                elif roles:
                    if roles & roles_present:
                        continue
                else:
                    words = re.findall(r"[a-z]{3,}", item.lower())
                    hay = " ".join(names_up).lower().replace("_", " ") + " " + " ".join(
                        x.card.title.lower() for x in ctx.docs)
                    if not words or sum(w in hay for w in words) / len(words) >= 0.66:
                        continue
                add(item, toks, roles, "enclosed",
                    Evidence(file=d.name, location=u.label, quote=raw.strip()), "cover letter enclosures")

    # 3. documents citing other documents (from the fact cards) and file names written in text
    for d in ctx.docs:
        own = d.card.doc_number.upper()
        for f in d.facts("document_reference"):
            if _STANDARD.search(f.value) or _SELF_REF.search(f.subject):
                continue
            toks = set(ID_TOKEN.findall(f.value.upper())) - {own}
            files = _FILE_REF.findall(f.value)
            roles = roles_for(f"{f.subject} {f.value}")
            checked += 1
            if toks:
                if any(id_present(t) for t in toks):
                    continue
            elif files:
                if all(file_present(x) for x in files):
                    continue
            elif roles:
                if roles & roles_present:
                    continue
            else:
                vague += 1  # e.g. "see applicable procedure": too vague to ask about
                continue
            label = f.value if f.value.lower() in f.subject.lower() or len(f.value) > 25 \
                else f"{f.subject} {f.value}" if not toks else f.value
            add(label, toks, roles, "referenced", ev_fact(d, f), f"cited in {d.name}")
        if d.role != "ppap_checklist":
            for ln in d.lines:
                for ref in _FILE_REF.findall(ln.text):
                    checked += 1
                    if not file_present(ref):
                        add(ref, set(ID_TOKEN.findall(ref.upper().replace("_", " "))),
                            roles_for(ref.replace("_", " ")), "referenced", ev(d, ln), f"cited in {d.name}")
    return missing, checked, vague


def check_deliverables(ctx: Ctx) -> CheckResult:
    """Documents the packet says are there (checklist, cover letter) or cites (any document)
    must be in the folder. The reviewer's answers from the `requests` command are applied:
    'not needed' removes the finding, 'not available' keeps it with the reviewer's note."""
    missing, checked, vague = find_missing(ctx)
    out, waived = [], []
    for m in missing:
        answer = ctx.answers.get(m.key, {})
        status, note = answer.get("status", "open"), answer.get("note", "")
        if status == "not_needed":
            waived.append(m.label)
            continue
        if status == "provided" and any(n.upper() == answer.get("file", "").upper() for n in ctx.file_names):
            continue  # added through `requests`; its card may not exist yet
        said = " and the ".join(dict.fromkeys(s for s in m.sources if not s.startswith("cited")))
        listed_in = {e.file for e, s in zip(m.evidence, m.sources) if not s.startswith("cited")}
        cited = sorted({s[9:] for s in m.sources if s.startswith("cited in ")} - listed_in)
        evidence = first_per_place(m.evidence)
        where = (f"listed in the {said}" if said else "") + (" and " if said and cited else "") + \
                (f"cited by {', '.join(cited)}" if cited else "")
        what = f"{m.label} is {where}, but it is not in the packet."
        what += {"open": " Waiting for the reviewer's answer (run `requests`).",
                 "not_available": " Reviewer: not available" + (f" ({note})." if note else "."),
                 }.get(status, "")
        why = {
            "required": "A required deliverable is missing, so the evidence it should provide can't be reviewed.",
            "enclosed": "The submission says it includes this document, but it isn't there.",
            "referenced": "Another document relies on it, so that part of the packet can't be confirmed without it.",
        }[m.level]
        out.append(_finding("deliverables", LEVEL_SEVERITY[m.level], "missing_document",
                            what, why, evidence))
    note = f"{checked} references checked against {len(ctx.file_names)} files"
    if vague:
        note += f"; {vague} too vague to resolve"
    if waived:
        note += f"; reviewer marked not needed: {', '.join(waived)}"
    return out, note


_LOGISTICS = re.compile(r"\b(ship|shipping|store|storage|transport|warehouse|deliver)", re.I)


def _steps(d: Doc) -> dict[int, tuple[str, Line]]:
    steps: dict[int, tuple[str, Line]] = {}
    if d.is_sheet:
        started = False
        for ln in d.lines:
            first = ln.cells[0].strip()
            if not started:
                started = bool(re.search(r"step|operation|process", ln.text, re.I)) and \
                    not re.match(r"\d", first)
                continue
            m = re.match(r"(?i)(?:step|op(?:eration)?\.?)?\s*(\d{1,4})\b\s*(.*)", first)
            if m:
                name = m[2] or (ln.cells[1] if len(ln.cells) > 1 else "")
                steps.setdefault(int(m[1]), (name.strip(), ln))
        return steps
    for u in d.text.units:
        for m in re.finditer(r"(?m)^\s*(?:(?i:step|op)\.?\s*)?(\d{1,4})\s*$\n^\s*([A-Za-z][^\n]{2,})", u.text):
            steps.setdefault(int(m[1]), (m[2].strip(), Line(u.label, f"{m[1]} {m[2].strip()}", [])))
        for m in re.finditer(r"(?m)^\s*(?i:step|op(?:eration)?)\.?\s*(\d{1,4})[\s:.-]+([A-Za-z][^\n|]{2,})", u.text):
            steps.setdefault(int(m[1]), (m[2].strip(), Line(u.label, m[0].strip(), [])))
    return steps


def check_pfmea_coverage(ctx: Ctx) -> CheckResult:
    """Every process-flow step needs at least one PFMEA row. Missing shipping/storage steps are
    minor; any other missing step is major."""
    flows, fmeas = ctx.by_role("process_flow"), ctx.by_role("pfmea")
    if not (flows and fmeas):
        return [], "skipped: need both a process flow and a PFMEA"
    flow, fmea = _steps(flows[0]), _steps(fmeas[0])
    if len(flow) < 2 or len(fmea) < 2:
        return [], f"skipped: could not read step numbers (flow {len(flow)}, PFMEA {len(fmea)})"
    out = []
    for n in sorted(set(flow) - set(fmea)):
        name, ln = flow[n]
        below = max((s for s in fmea if s < n), default=None)
        above = min((s for s in fmea if s > n), default=None)
        neighbours = [fmea[s][1] for s in (below, above) if s is not None]
        out.append(_finding(
            "pfmea_coverage", "minor" if _LOGISTICS.search(name) else "major",
            "incomplete_traceability",
            f"Process flow step {n} '{name}' has no PFMEA row"
            + (f" (the PFMEA goes from step {below} to {above})." if below and above else "."),
            "Every process step must be risk-assessed; failure modes of this step are unanalyzed.",
            [ev(flows[0], ln)] + [ev(fmeas[0], x) for x in neighbours],
        ))
    for n in sorted(set(fmea) - set(flow)):
        name, ln = fmea[n]
        out.append(_finding(
            "pfmea_coverage", "minor", "incomplete_traceability",
            f"PFMEA step {n} '{name}' is not in the process flow.",
            "The PFMEA and the process flow should describe the same process.",
            [ev(fmeas[0], ln)],
        ))
    return out, f"flow steps {sorted(flow)}; PFMEA steps {sorted(fmea)}"


CHECKS: list[tuple[str, Callable[[Ctx], CheckResult]]] = [
    ("part_numbers", check_part_numbers),
    ("revision", check_revision),
    ("material", check_material),
    ("specs", check_specs),
    ("measurements", check_measurements),
    ("capability", check_capability),
    ("calibration", check_calibration),
    ("dates", check_dates),
    ("deliverables", check_deliverables),
    ("pfmea_coverage", check_pfmea_coverage),
]


# =========================================================================== run + report
def build_context(cards: list[StoredCard], docs: list[DocText], file_names: list[str],
                  answers: dict | None = None) -> Ctx:
    by_sha = {c.sha256: c for c in cards}
    pairs = [Doc(by_sha[t.sha256], t) for t in docs if t.sha256 in by_sha]
    return Ctx(pairs, find_reference(pairs), file_names, answers or {})


def run_crosscheck(cards: list[StoredCard], docs: list[DocText], file_names: list[str],
                   packet: str, answers: dict | None = None) -> CrosscheckReport:
    ctx = build_context(cards, docs, file_names, answers)
    without = [t.file_name for t in docs if t.sha256 not in {c.sha256 for c in cards}]
    findings, runs = [], []
    order = {name: i for i, (name, _) in enumerate(CHECKS)}
    for name, fn in CHECKS:
        try:
            found, note = fn(ctx)
        except Exception as exc:  # noqa: BLE001 - one broken check must not hide the others
            found, note = [], f"error: {type(exc).__name__}: {exc}"
        runs.append(CheckRun(check=name, status="skipped" if note.startswith("skipped") else
                             "error" if note.startswith("error") else "ran",
                             findings=len(found), note=note))
        findings += found
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), order[f.check]))
    for i, f in enumerate(findings, 1):
        f.id = f"X{i:02d}"
    models = sorted({c.model for c in cards})
    return CrosscheckReport(
        packet=packet, created=datetime.now().isoformat(timespec="seconds"),
        cards_model=", ".join(models),
        ref_document=ctx.ref.doc.name if ctx.ref.doc else "",
        ref_part_number=ctx.ref.part_number, ref_revision=ctx.ref.revision,
        ref_material=ctx.ref.material, findings=findings, checks=runs,
        files_without_cards=without,
    )


def crosscheck_markdown(r: CrosscheckReport) -> str:
    count = Counter(f.severity for f in r.findings)
    out = [
        f"# Cross-check: {r.packet}",
        "",
        f"Plain-Python comparisons across documents (no AI). Fact cards from {r.cards_model}. "
        f"Created {r.created}.",
        "",
        f"**Design record used as reference:** {r.ref_document or '(none found)'}: part number "
        f"{r.ref_part_number or '?'}, Rev {r.ref_revision or '?'}, material {r.ref_material or '?'}",
        "",
        "**Findings:** " + (", ".join(f"{count[s]} {s}" for s in SEVERITY_ORDER if count[s]) or "none"),
        "",
    ]
    if r.files_without_cards:
        out += [f"**Not cross-checked (no fact card yet):** {', '.join(r.files_without_cards)}. "
                "Run `cards` first.", ""]
    cell = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
    out += ["| ID | Severity | Check | What |", "|---|---|---|---|"]
    out += [f"| {f.id} | {f.severity.upper()} | {f.check} | {cell(f.what)} |" for f in r.findings]
    out += ["", "## Details", ""]
    for f in r.findings:
        out += [
            f"### {f.id} · {f.severity.upper()} · {f.check} ({f.category})",
            f"- **What:** {f.what}",
            f"- **Why:** {f.why}",
            f"- **Basis:** {f.basis}",
            "- **Evidence:**",
        ]
        out += [f'  - `{e.file}`, {e.location}: "{cell(e.quote)}"' for e in f.evidence]
        out.append("")
    out += ["## Checks run", "", "| Check | Status | Findings | Notes |", "|---|---|---|---|"]
    out += [f"| {c.check} | {c.status} | {c.findings} | {cell(c.note)} |" for c in r.checks]
    return "\n".join(out) + "\n"


# =========================================================================== reviewer answers
ANSWERS_FILE = "requests.json"
ANSWER_STATUSES = ("provided", "not_available", "not_needed")


def load_answers(out_dir) -> dict:
    """{key: {"status", "note", "label", "file", "answered"}} saved by the `requests` command."""
    import json

    p = out_dir / ANSWERS_FILE
    return json.loads(p.read_text(encoding="utf-8")).get("answers", {}) if p.exists() else {}


def save_answers(out_dir, answers: dict) -> None:
    import json

    (out_dir / ANSWERS_FILE).write_text(
        json.dumps({"answers": answers}, indent=1, ensure_ascii=False), encoding="utf-8")
