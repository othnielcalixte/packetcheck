"""Chat tests: retrieval finds the right page; citations are quote-checked."""

from pathlib import Path

from packetcheck.ask import ask, chunk_docs, retrieve
from packetcheck.llm import ModelClient
from packetcheck.reader import read_packet
from packetcheck.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "samples" / "RC-DEMO-7741"


def test_retrieval_finds_the_right_document(tmp_path):
    chunks = chunk_docs(read_packet(PACKET, tmp_path)[0])
    top = lambda q: retrieve(q, chunks, k=3)[0].file
    assert top("When is CMM-02 calibration due?").startswith("13_")
    assert top("Who approved the OQ report?").startswith("12_")
    assert top("What resin grade is on the material certificate?").startswith("10_")
    assert top("Is there a PFMEA row for ultrasonic insert installation?")[:3] in ("04_", "05_")
    assert retrieve("zebra giraffe", chunks) == []


def test_ask_offline_verifies_citations(tmp_path):
    s = Settings.load()
    s.provider, s.model, s.output_dir = "fake", "fake", tmp_path
    docs, _ = read_packet(PACKET, tmp_path)
    turn = ask("When is CMM-02 calibration due?", docs, None, ModelClient(s), packet="RC-DEMO-7741")
    assert turn["answer"] and turn["sources"][0].startswith("13_")
    checks = [c["check"] for c in turn["citations"]]
    assert checks[0] == "verified" and checks[1] == "unverified"
