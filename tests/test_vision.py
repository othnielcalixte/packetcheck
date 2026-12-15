"""Scanned pages (vision.py). Offline: PROVIDER=fake plays the transcriber.

A blank PDF page made with pypdf stands in for a scan: like a scan, it has no text layer."""

from pathlib import Path

from pypdf import PdfWriter

from packetcheck.cards import build_cards
from packetcheck.llm import ModelClient
from packetcheck.reader import read_packet
from packetcheck.settings import Settings
from packetcheck.story import run_review
from packetcheck.vision import pages_needing_vision, transcribe_scanned_pages

ROOT = Path(__file__).resolve().parents[1]
quiet = lambda m: None


def _client(tmp_path):
    s = Settings.load()
    s.provider, s.model, s.output_dir, s.max_rpm = "fake", "fake", tmp_path, 0
    return ModelClient(s)


def _packet(tmp_path) -> Path:
    folder = tmp_path / "packet"
    folder.mkdir()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with open(folder / "cert_scan.pdf", "wb") as f:
        writer.write(f)
    (folder / "notes.txt").write_text("Material grade PC-245 per drawing Rev D.\n", encoding="utf-8")
    return folder


def _cert(docs):
    return next(d for d in docs if d.file_name == "cert_scan.pdf")


def test_a_scanned_page_is_found_transcribed_and_kept(tmp_path):
    folder, out, client = _packet(tmp_path), tmp_path / "out", _client(tmp_path)
    docs, _ = read_packet(folder, out)
    cert = _cert(docs)
    assert pages_needing_vision(cert, folder / cert.rel_path) == [1]
    assert pages_needing_vision(next(d for d in docs if d.ext == ".txt"), folder / "notes.txt") == []

    assert transcribe_scanned_pages(docs, folder, out, client, on_progress=quiet) == 1
    assert "PC-210" in cert.units[0].text and cert.units[0].label == "page 1"
    assert cert.method.endswith("+vision") and cert.vision and cert.vision_pages == [1]
    assert any("transcribed from the page image" in w for w in cert.warnings)
    assert not any("little or no text" in w for w in cert.warnings)

    # read again (chat, reopening a review): applied from disk, no model call, not asked twice
    calls = client.calls
    again = _cert(read_packet(folder, out)[0])
    assert again.units[0].text == cert.units[0].text and again.vision == cert.vision
    assert transcribe_scanned_pages(read_packet(folder, out)[0], folder, out, client, on_progress=quiet) == 0
    assert client.calls == calls


def test_vision_off_leaves_the_page_unread_and_says_so(tmp_path):
    folder, out, client = _packet(tmp_path), tmp_path / "out", _client(tmp_path)
    docs, _ = read_packet(folder, out)
    said = []
    assert transcribe_scanned_pages(docs, folder, out, client, enabled=False, on_progress=said.append) == 0
    assert _cert(docs).units[0].text == "" and client.calls == 0
    assert "VISION=off" in said[0]


def test_cards_and_story_are_redone_after_a_transcription(tmp_path):
    folder, out, client = _packet(tmp_path), tmp_path / "out", _client(tmp_path)

    docs, _ = read_packet(folder, out)                         # first run: page still blank
    cards = build_cards(docs, client, out, on_progress=quiet)
    story = run_review(folder.name, cards, docs, _empty_report(), [], client, None, on_progress=quiet)
    assert _cert(cards).vision == ""

    transcribe_scanned_pages(docs, folder, out, client, on_progress=quiet)
    said = []
    cards = build_cards(docs, client, out, on_progress=said.append)
    assert not any("cert_scan.pdf: cached" in m for m in said)   # rebuilt from the new text
    assert any("notes.txt: cached" in m for m in said)           # the other file was not
    cert_card = _cert(cards)
    assert cert_card.vision == _cert(docs).vision
    assert any("PC-210" in f.quote and f.check == "verified" for f in cert_card.facts)

    story = run_review(folder.name, cards, docs, _empty_report(), [], client, story, on_progress=quiet)
    read = {r.file_name: r.vision for r in story.reviewed_files}
    assert read == {"cert_scan.pdf": cert_card.vision, "notes.txt": ""}   # re-read once, no duplicate


def _empty_report():
    from packetcheck.schemas import CrosscheckReport

    return CrosscheckReport(packet="packet", created="", cards_model="fake", ref_document="",
                            ref_part_number="", ref_revision="", ref_material="", findings=[],
                            checks=[], files_without_cards=[])
