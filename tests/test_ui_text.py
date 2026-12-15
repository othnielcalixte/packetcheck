"""The UI's text layout (packetcheck/ui/richtext.py) is cosmetic: it must never change the words,
and it must never let HTML from a document or the model through."""

import html
import re

from packetcheck.ui.richtext import (
    Context,
    doc_style,
    history,
    inline,
    sentences,
    structured,
    timeline,
)

# text shaped like the sample story (synthetic packet RC-DEMO-7741)
PARTS = (
    "Housing 7741-0215 changes from Rev C to Rev D. The resin changes from polycarbonate PC-210 to "
    "PC-245, a biocompatible grade per ISO 10993. The drawing Rev D history records only the material "
    "change. The cover letter says there are no dimensional, tooling or process changes (Press 7, tool "
    "T-7741-02)."
)
DRIVER = (
    "The resin supplier issued a discontinuation notice for PC-210 on 2026-05-02. Drawing Rev D was "
    "approved by R. Patel on 2026-06-20. The supplier is qualifying PC-245 as the replacement."
)
REASONING = (
    "Four critical issues remain open: the 3.27 hole diameter is marked ACCEPT (I02), e.g. against "
    "3.20 to 3.25, and the PQ Report (14_PQ_Report_PQR-7741-01.pdf) is missing (I04). The calibration "
    "cert closes nothing. It confirms the 2026-08-15 due date."
)


def visible_text(fragment: str) -> str:
    """What a reader sees: tags removed, entities decoded, whitespace ignored."""
    return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", fragment)))


def test_sentences_split_only_at_real_sentence_ends():
    assert sentences(PARTS)[:2] == [
        "Housing 7741-0215 changes from Rev C to Rev D.",
        "The resin changes from polycarbonate PC-210 to PC-245, a biocompatible grade per ISO 10993.",
    ]
    assert len(sentences(PARTS)) == 4
    # "R. Patel" is an initial, "3.27" a decimal, "e.g." an abbreviation: none of them end a sentence
    assert sentences(DRIVER)[1] == "Drawing Rev D was approved by R. Patel on 2026-06-20."
    assert len(sentences(DRIVER)) == 3
    assert len(sentences(REASONING)) == 3
    for text in (PARTS, DRIVER, REASONING):
        assert " ".join(sentences(text)) == text  # nothing lost or added


def test_structured_keeps_every_word():
    ctx = Context(files=["14_PQ_Report_PQR-7741-01.pdf"], issues={"I02": ("red", "I02 · critical")})
    for text in (PARTS, DRIVER, REASONING, "One short sentence.", ""):
        out = structured(text, ctx)
        assert visible_text(out) == (re.sub(r"\s+", "", text) or "-")


def test_lead_and_bullets():
    out = structured(PARTS)
    assert out.startswith('<p class="pc-lead">Housing')
    assert out.count("<li>") == 3
    assert "<li>" not in structured("Two sentences. Stay one paragraph.")


def test_document_and_model_text_is_escaped():
    evil = 'Note <script>alert(1)</script> and <img src=x onerror=alert(1)> "quoted"'
    for out in (inline(evil), structured(evil), timeline([evil]), history([evil])):
        assert "<script" not in out and "<img" not in out
        assert "&lt;script&gt;" in out


def test_chips():
    ctx = Context(
        files=["06 Control Plan Rev D.xlsx"],
        issues={"I01": ("red", "I01 · critical · open · Wrong material")},
    )
    out = inline("See I01 in 06 Control Plan Rev D.xlsx, dated 2026-09-03, Cpk 1.21, lot R-55821.", ctx)
    assert '<span class="pc-ref t-red" title="I01 · critical · open · Wrong material">I01</span>' in out
    assert '<span class="pc-file">06 Control Plan Rev D.xlsx</span>' in out  # whole name, spaces too
    assert '<span class="pc-date">2026-09-03</span>' in out
    assert '<b class="pc-num">1.21</b>' in out
    assert '<span class="pc-val">R-55821</span>' in out


def test_timeline_and_history():
    line = "2026-11-18T14:22 batch 2 (05_PFMEA.xlsx, 06_Control_Plan.xlsx): opened I15, closed I03"
    out = timeline([line, "an older line in another shape"])
    assert "<b>batch 2</b>" in out and "2026-11-18 14:22" in out
    assert '<span class="pc-change t-green">closed' in out
    assert "an older line in another shape" in out
    out = history(["2026-11-18: found by the cross-check (X01)"])
    assert '<span class="pc-tl-when">2026-11-18</span>' in out


def test_doc_style():
    assert doc_style("drawing") == ("blue", "design", "DWG")
    assert doc_style("something_new") == ("slate", "admin", "DOC")
