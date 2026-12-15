"""Cross-check tests. Offline: hand-written fact cards + the real sample text.

The hand-written cards hold only what a model would plausibly extract (doc type, part number,
a few facts with real quotes), so these tests check the cross-check rules, not the model.
"""

from datetime import date
from pathlib import Path

from packetcheck.cards import recheck_quotes
from packetcheck.crosscheck import (
    build_context,
    char_key,
    find_missing,
    edit_distance,
    find_dates,
    is_swap,
    parse_spec,
    run_crosscheck,
)
from packetcheck.reader import read_packet
from packetcheck.schemas import CheckedFact, StoredCard
from packetcheck.verify import check_quote

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "samples" / "RC-DEMO-7741"


def F(kind, subject, value, location, quote):
    return CheckedFact(kind=kind, subject=subject, value=value, location=location, quote=quote)


# file prefix -> (doc_type, part numbers, revision, facts)
CARDS = {
    "01_": ("cover_letter", ["7741-0215"], "", [
        F("date", "Cover letter date", "2026-10-06", "section: PPAP Submission Cover Letter - CR-2026-0418",
          "Date: 2026-10-06"),
    ]),
    "02_": ("ppap_checklist", ["7741-0215"], "", []),
    "03_": ("drawing", ["7741-0215"], "D", [
        F("specification", "Overall length (balloon 1)", "42.50 ±0.10", "page 1", "Overall length 42.50 ±0.10"),
        F("specification", "Overall width (balloon 2)", "18.00 ±0.10", "page 1", "Overall width 18.00 ±0.10"),
        F("specification", "Wall thickness (balloon 3), CTQ", "1.20 ±0.05, CTQ Yes", "page 1",
          "Wall thickness 1.20 ±0.05 Yes"),
        F("specification", "Hole diameter (balloon 4), CTQ", "3.20 +0.05 / 0.00, CTQ Yes", "page 1",
          "Hole diameter 3.20 +0.05 / 0.00 Yes"),
        F("specification", "Boss height (balloon 5)", "6.40 ±0.08", "page 1", "Boss height 6.40 ±0.08"),
        F("material", "Material", "PC-245 POLYCARBONATE", "page 1", "MATERIAL: PC-245 POLYCARBONATE"),
    ]),
    "04_": ("process_flow", ["7741-0215"], "D", [
        F("document_reference", "Reference to Control Plan for sampling", "Control Plan", "page 1",
          "sampling per Control Plan"),
    ]),
    "05_": ("pfmea", [], "D", []),
    "06_": ("control_plan", ["7741-0251"], "D", []),
    "07_": ("msa", ["7741-0215"], "A", [
        F("date", "Study date", "2026-08-04", "page 1", "Study date: 2026-08-04"),
    ]),
    "08_": ("dimensional_results", ["7741-0215"], "", [
        F("date", "Inspection date", "2026-09-22", "sheet Dimensional Results, R2",
          "Inspection Date | 2026-09-22"),
    ]),
    "09_": ("capability_study", ["7741-0215"], "A", [
        F("result", "Overall length", "Cpk 1.81", "page 1", "Overall length 125 42.502 0.0180 1.81"),
        F("result", "Wall thickness", "Cpk 1.21", "page 1", "Wall thickness 125 1.204 0.0127 1.21"),
        F("result", "Hole diameter", "Cpk 1.52", "page 1", "Hole diameter 125 3.225 0.0055 1.52"),
    ]),
    "10_": ("material_cert", [], "", []),
    "11_": ("oq_protocol", ["7741-0215"], "A", []),
    "12_": ("oq_report", ["7741-0215"], "A", [
        F("date", "OQ execution date", "2026-09-03", "page 1", "Executed per protocol OQ-7741-01 on 2026-09-03"),
    ]),
    "13_": ("calibration", [], "", [
        F("equipment", "Asset ID", "CMM-02", "page 1", "CMM-02"),
        F("date", "Calibration Date", "2025-08-15", "page 1", "2025-08-15"),
        F("date", "Calibration Due", "2026-08-15", "page 1", "2026-08-15"),
    ]),
}


def _cards(tmp_path):
    docs, inv = read_packet(PACKET, tmp_path)
    cards = []
    for d in docs:
        doc_type, pns, rev, facts = CARDS[d.file_name[:3]]
        recheck_quotes(facts, [], d.units)
        assert all(f.check != "unverified" for f in facts), [f.quote for f in facts if f.check == "unverified"]
        cards.append(StoredCard(
            file_name=d.file_name, rel_path=d.rel_path, sha256=d.sha256, model="test",
            prompt_version="test", created="", doc_type=doc_type, title=d.file_name,
            part_numbers=pns, revision=rev, summary="", facts=facts,
        ))
    return cards, docs, [p.name for p in inv.files]


def _run(tmp_path, answers=None):
    cards, docs, names = _cards(tmp_path)
    return run_crosscheck(cards, docs, names, PACKET.name, answers), docs


def test_crosscheck_catches_every_cross_document_error(tmp_path):
    report, _ = _run(tmp_path)
    assert report.ref_part_number == "7741-0215"
    assert report.ref_revision == "D" and report.ref_material == "PC-245"

    def hit(check, file_prefix, text="", severity=None):
        return any(
            f.check == check and f.evidence[0].file.startswith(file_prefix) and text in f.what
            and (severity is None or f.severity == severity)
            for f in report.findings
        )

    assert hit("part_numbers", "06_", "7741-0251", "major")                 # E01
    assert hit("specs", "06_", "Wall thickness", "major")                   # E02
    assert hit("material", "10_", "PC-210", "critical")                     # E03
    assert hit("revision", "11_", "Rev C", "major")                         # E04
    assert hit("measurements", "08_", "S4 = 3.27", "critical")              # E05
    assert hit("capability", "09_", "Wall thickness", "critical")           # E06
    assert hit("calibration", "12_", "2026-09-03", "major")                 # E08
    assert hit("deliverables", "02_", "PQ Report", "critical")              # E09
    assert hit("pfmea_coverage", "04_", "step 50", "major")                 # E10
    assert all(c.status == "ran" for c in report.checks), report.checks


def test_crosscheck_does_not_flag_correct_things(tmp_path):
    report, _ = _run(tmp_path)
    flagged = [f.evidence[0].file[:3] + f.check for f in report.findings]
    assert not any(x.startswith("07_") for x in flagged)                   # MSA passes
    caps = [f for f in report.findings if f.check == "capability"]
    assert len(caps) == 1                                                   # only wall thickness
    assert not any("Appearance" in f.what for f in report.findings)         # marked not required
    assert not any(f.check == "material" and not f.what.startswith("10_") for f in report.findings)
    assert not any(f.check == "revision" and f.what.startswith(("01_", "08_", "12_"))
                   for f in report.findings)                                # Rev C->D story, Rev D refs
    specs = [f for f in report.findings if f.check == "specs"]
    assert len(specs) == 1                                                  # only the CP wall tolerance


def test_every_evidence_quote_is_real(tmp_path):
    report, docs = _run(tmp_path)
    units = {d.file_name: d.units for d in docs}
    for f in report.findings:
        assert f.evidence and f.where, f.id
        for e in f.evidence:
            status, _ = check_quote(e.quote, e.location, units[e.file])
            assert status == "verified", (f.id, e)


def test_helpers():
    assert parse_spec("1.20 ±0.05 mm, CTQ Yes")[:2] == (1.15, 1.25)
    assert parse_spec("3.2 | +0.05 / 0.00")[:2] == (3.2, 3.25)
    assert parse_spec("5.00 +0.10/-0.20")[:2] == (4.8, 5.1)
    assert parse_spec("PC-245") is None
    assert char_key("Wall thickness (balloon 3), CTQ") == char_key("3. Wall thickness") == "wall thickness"
    assert edit_distance("7741-0251", "7741-0215") == 1 and is_swap("7741-0251", "7741-0215")
    assert edit_distance("7741-0216", "7741-0215") == 1 and not is_swap("7741-0216", "7741-0215")
    assert find_dates("Run: 2026-09-15 to 2026-09-17") == [date(2026, 9, 15), date(2026, 9, 17)]
    assert find_dates("3 Sep 2026") == [date(2026, 9, 3)] and find_dates("Sept 3, 2026") == [date(2026, 9, 3)]


def test_missing_documents_are_found_once_and_answers_apply(tmp_path):
    cards, docs, names = _cards(tmp_path)
    missing, checked, _ = find_missing(build_context(cards, docs, names))
    assert [m.key for m in missing] == ["PQR-7741-01"] and missing[0].level == "required"
    assert len({e.file for e in missing[0].evidence}) == 2          # checklist + cover letter

    # reviewer: not available -> finding stays, with the note
    report, _ = _run(tmp_path, {"PQR-7741-01": {"status": "not_available", "note": "PQ in December"}})
    pq = [f for f in report.findings if f.check == "deliverables"]
    assert len(pq) == 1 and "PQ in December" in pq[0].what and pq[0].severity == "critical"
    # reviewer: not needed -> finding removed, and the report says so
    report, _ = _run(tmp_path, {"PQR-7741-01": {"status": "not_needed", "note": ""}})
    assert not [f for f in report.findings if f.check == "deliverables"]
    assert "not needed" in next(c.note for c in report.checks if c.check == "deliverables")


def test_one_missing_document_cited_in_three_places_is_one_request(tmp_path):
    cards, docs, names = _cards(tmp_path)
    keep = lambda name: not name.startswith("06_")                   # take the Control Plan out
    missing, _, _ = find_missing(build_context(
        [c for c in cards if keep(c.file_name)], [d for d in docs if keep(d.file_name)],
        [n for n in names if keep(n)]))
    cp = [m for m in missing if "control_plan" in m.roles]
    assert len(cp) == 1, [m.label for m in missing]
    assert cp[0].level == "required"
    assert {e.file[:3] for e in cp[0].evidence} == {"01_", "02_", "04_"}
