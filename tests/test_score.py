"""Scoring tests: the scorer must give credit for real catches AND refuse credit for near misses."""

import json
import shutil
from pathlib import Path

import pytest

from packetcheck.crosscheck import run_crosscheck
from packetcheck.schemas import Evidence, Issue, Story
from packetcheck.score import find_key, score_story
from packetcheck.story import sync_crosscheck
from tests.test_crosscheck import _cards

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "samples" / "RC-DEMO-7741"
KEY = json.loads((ROOT / "samples" / "answer_key.json").read_text(encoding="utf-8"))


def _story(*issues):
    return Story(packet="p", model="test", prompt_version="v", created="", updated="",
                 verdict="not_ready", issues=list(issues))


def _issue(id, file, what, severity="major", status="open", quote=""):
    return Issue(id=id, source="review", status=status, severity=severity, title=what[:40],
                 what=what, why="", where=[f"{file}: page 1"],
                 evidence=[Evidence(file=file, location="page 1", quote=quote or what)])


def _qa_issue(**kw):
    return _issue("I99", "12_OQ_Report_OQR-7741-01.pdf",
                  "QA approval line on page 2 is blank: no name, signature or date.", **kw)


def test_crosscheck_plus_qa_issue_scores_ten_of_ten(tmp_path):
    cards, docs, names = _cards(tmp_path)
    story = _story()
    sync_crosscheck(story, run_crosscheck(cards, docs, names, "RC-DEMO-7741"))
    story.issues.append(_qa_issue())
    s = score_story(story, KEY)
    assert s.caught == 10 and s.total == 10, [(e.id, e.status) for e in s.errors]
    assert s.severity_right == 10 and s.verdict_right
    by_id = {e.id: e for e in s.errors}
    assert by_id["E07"].issue_id == "I99" and by_id["E07"].issue_source == "review"
    assert "STEP 50" in by_id["E10"].match_reason
    assert {x.title.split(":")[0] for x in s.extras} >= {"Equipment used past calibration due"}


def test_near_misses_get_no_credit():
    step80 = _issue("I01", "05_PFMEA_7741-0215.xlsx",
                    "Process flow step 80 'Ship to customer' has no PFMEA row.")
    wrong_file = _issue("I02", "08_Dimensional_Results.xlsx", "Material PC-210 used instead of PC-245.")
    other_rev = _issue("I03", "11_OQ_Protocol_OQ-7741-01.pdf", "Protocol is unsigned; no approval dates.")
    s = score_story(_story(step80, wrong_file, other_rev), KEY)
    by_id = {e.id: e for e in s.errors}
    assert by_id["E10"].status == "missed"       # step 80 is not step 50
    assert by_id["E03"].status == "missed"       # right values, wrong document
    assert by_id["E04"].status == "missed"       # right document, wrong problem
    assert s.caught == 0 and len(s.extras) == 3


def test_closed_issue_counts_as_missed_and_severity_is_compared():
    s = score_story(_story(_qa_issue(status="closed")), KEY)
    assert next(e for e in s.errors if e.id == "E07").status == "caught_then_closed"
    assert s.caught == 0
    s = score_story(_story(_qa_issue(severity="minor")), KEY)
    e07 = next(e for e in s.errors if e.id == "E07")
    assert e07.status == "caught" and not e07.severity_match and s.severity_right == 0


def test_answer_key_must_stay_outside_the_packet(tmp_path):
    packet = tmp_path / "PKT"
    packet.mkdir()
    shutil.copy(ROOT / "samples" / "answer_key.json", packet / "answer_key.json")
    with pytest.raises(ValueError):
        find_key(packet, str(packet / "answer_key.json"))
    assert find_key(PACKET, None).name == "answer_key.json"


CERT = "10_Material_Certification_Lot_R-55821.pdf"


def test_unreadable_issue_gets_no_credit():
    # Names the right resins while describing the change, but only says "I couldn't read it".
    blind = _issue("I17", CERT, "Material cert for lot R-55821 is a scanned image with no extractable text. "
                   "Cannot confirm PC-245 instead of PC-210.", severity="critical")
    s = score_story(_story(blind), KEY)
    e03 = next(e for e in s.errors if e.id == "E03")
    assert e03.status == "unreadable_only" and e03.issue_id == "I17" and s.caught == 0
    assert not s.extras                       # it is reported on E03, not as an extra
    # once a real finding exists, the real one wins
    real = _issue("I22", CERT, "Material cert names PC-210; the design record requires PC-245.",
                  severity="critical")
    e03 = next(e for e in score_story(_story(blind, real), KEY).errors if e.id == "E03")
    assert e03.status == "caught" and e03.issue_id == "I22" and e03.also_matched == []


def test_tie_on_values_prefers_right_severity():
    # Both share the same values with E03; the unsigned-cert one shares more words.
    unsigned = _issue("I23", CERT, "The material cert for lot R-55821 shows grade PC-210, and the Quality "
                      "Manager signature line is blank, so a signed PC-245 cert is still needed.")
    wrong = _issue("I22", CERT, "Wrong material: cert names PC-210; required PC-245 (lot R-55821).",
                   severity="critical")
    e03 = next(e for e in score_story(_story(unsigned, wrong), KEY).errors if e.id == "E03")
    assert e03.issue_id == "I22" and e03.severity_match and e03.also_matched == ["I23"]


def test_own_answer_key_is_found_first():
    mixed = ROOT / "samples" / "RC-DEMO-7741-MIXED"
    if (ROOT / "samples" / "answer_key_RC-DEMO-7741-MIXED.json").exists():
        assert find_key(mixed, None).name == "answer_key_RC-DEMO-7741-MIXED.json"


def test_must_name_the_wrong_value():
    # Mentions the spec limits from the key's description, but never the failing value itself.
    blind = _issue("I20", "12_OQ_Report_OQR-7741-01.pdf",
                   "OQ report gives no measured data; spec 1.20, limits 1.15 to 1.25; the run chart is "
                   "only a photograph.", severity="minor")
    sees = _issue("I30", "12_OQ_Report_OQR-7741-01.pdf",
                  "Run chart shows part 87 at 1.263 mm, above USL 1.25; Cpk 0.94.", severity="critical")
    key = json.loads((ROOT / "samples" / "answer_key_RC-DEMO-7741-MIXED.json").read_text(encoding="utf-8"))
    e11 = next(e for e in score_story(_story(blind), key).errors if e.id == "E11")
    assert e11.status == "missed"
    e11 = next(e for e in score_story(_story(blind, sees), key).errors if e.id == "E11")
    assert e11.status == "caught" and e11.issue_id == "I30" and e11.severity_match
