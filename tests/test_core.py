"""Run with:  python -m pytest -q     (no model or internet needed)"""

import json
from pathlib import Path

from packetcheck.cards import build_cards, windows
from packetcheck.llm import ModelClient, extract_json
from packetcheck.reader import Unit, read_packet
from packetcheck.settings import Settings
from packetcheck.verify import check_quote, norm

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "samples" / "RC-DEMO-7741"


def _settings(tmp_path, **kw):
    s = Settings.load()
    s.provider, s.model, s.output_dir, s.max_rpm = "fake", "fake", tmp_path, 0
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def test_reader_gets_every_file_with_locations(tmp_path):
    docs, inv = read_packet(PACKET, tmp_path)
    assert len(docs) == 13 and not inv.skipped
    oq = next(d for d in docs if d.file_name.startswith("12_"))
    assert [u.label for u in oq.units] == ["page 1", "page 2"]
    cp = next(d for d in docs if d.file_name.startswith("06_"))
    assert (
        "R2: Control Plan No. | CP-7741-0215 | Part Number | 7741-0251"
        in cp.units[0].text
    )
    letter = next(d for d in docs if d.ext == ".docx")
    assert any(u.label == "section: Summary of change" for u in letter.units)


def test_every_planted_value_is_in_the_extracted_text(tmp_path):
    docs = {d.file_name: d for d in read_packet(PACKET, tmp_path)[0]}
    key = json.loads((ROOT / "samples" / "answer_key.json").read_text(encoding="utf-8"))
    for err in key["planted_errors"]:
        if err["id"] == "E09":  # the missing PQ report
            assert "14_PQ_Report_PQR-7741-01.pdf" not in docs
            continue
        text = norm(docs[err["file"]].as_prompt_text())
        probe = {
            "E05": "3.27",
            "E07": "approved by (quality assurance)",
            "E08": "2026-09-03",
            "E10": "40 degate",
            "E04": "rev c",
            "E06": "1.21",
        }.get(err["id"], err["found_value"])
        assert norm(probe) in text, err["id"]


def test_quote_check_statuses():
    units = [
        Unit("page 1", "Run on 2026-09-03 using CMM-02."),
        Unit("page 12", "Approved by QA: blank"),
        Unit("sheet Control Plan", "R6: 3. Wall thickness | 1.20 ±0.10 | CMM-02"),
    ]
    assert check_quote("using CMM-02", "page 1", units) == ("verified", "page 1")
    assert check_quote("Approved by QA", "page 1", units) == ("relocated", "page 12")
    assert (
        check_quote("Wall thickness 1.20 ±0.10", "sheet Control Plan, R6", units)[0]
        == "verified"
    )
    assert (
        check_quote("Run 2026-09-03 using CMM-02", "page 1", units)[0] == "approximate"
    )
    assert check_quote("Cpk is 1.45", "page 1", units)[0] == "unverified"
    # "page 1" must not match a claim of "page 12"
    assert check_quote("Approved by QA", "page 12", units) == ("verified", "page 12")
    # a quote that is the sheet tab name itself is real text, just in the label
    assert check_quote("Control Plan", "sheet Control Plan", units) == (
        "verified",
        "sheet Control Plan",
    )
    assert check_quote("Control Plan Rev E", "sheet Control Plan", units)[0] == "unverified"


def test_windows_split_long_units():
    units = [Unit("page 1", "a" * 50), Unit("page 2", "\n".join(["line"] * 100))]
    wins = windows(units, 120)
    assert all(sum(len(u.text) for u in w) <= 200 for w in wins)
    assert {u.label for w in wins for u in w} == {"page 1", "page 2"}


def test_extract_json_handles_fences():
    assert json.loads(extract_json('```json\n{"a": 1}\n```')) == {"a": 1}


def test_cards_pipeline_offline(tmp_path):
    s = _settings(tmp_path)
    docs, _ = read_packet(PACKET, tmp_path)
    cards = build_cards(docs, ModelClient(s), tmp_path, on_progress=lambda m: None)
    assert len(cards) == 13
    for c in cards:
        selftest = {
            f.subject: f.check for f in c.facts if f.subject.startswith("Self-test")
        }
        assert (
            selftest["Self-test: invented quote (should be UNVERIFIED)"] == "unverified"
        )
        if "Self-test: right quote, wrong location (should be moved)" in selftest:
            assert (
                selftest["Self-test: right quote, wrong location (should be moved)"]
                == "relocated"
            )
        assert all(
            f.check == "verified"
            for f in c.facts
            if f.subject.startswith("Line copied")
        )
    # second run is fully cached
    client = ModelClient(s)
    build_cards(docs, client, tmp_path, on_progress=lambda m: None)
    assert client.calls == 0
