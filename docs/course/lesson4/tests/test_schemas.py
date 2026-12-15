"""Tests for schemas.py. No AI here: we play the AI by writing its answers by hand."""

import json

import pytest
from pydantic import ValidationError

from packetcheck.schemas import CheckedFact, Fact, FactCard, StoredCard

# A small, correct answer, the way an AI would send it (plain dicts and lists).
GOOD_ANSWER = {
    "doc_type": "oq_report",
    "title": "Operational Qualification Report",
    "summary": "OQ report for the housing.",
    "facts": [{"kind": "signature", "subject": "QA approval", "value": "blank",
               "location": "page 2", "quote": "Approved by (Quality Assurance)"}],
}


def test_a_good_answer_becomes_a_fact_card():
    card = FactCard.model_validate(GOOD_ANSWER)
    assert card.title == "Operational Qualification Report"
    assert card.facts[0].value == "blank"
    assert isinstance(card.facts[0], Fact)          # the inner dict became a real Fact


def test_fields_left_out_become_empty():
    card = FactCard.model_validate(GOOD_ANSWER)
    assert card.doc_number == ""                    # empty string = unknown
    assert card.concerns == []


def test_a_missing_summary_is_refused():
    answer = dict(GOOD_ANSWER)                      # a copy, so GOOD_ANSWER stays good
    del answer["summary"]
    with pytest.raises(ValidationError, match="summary"):
        FactCard.model_validate(answer)


def test_a_number_is_not_accepted_as_text():
    answer = {"kind": "part_number", "subject": "Part", "value": 7741, "location": "R2", "quote": "x"}
    with pytest.raises(ValidationError):
        Fact.model_validate(answer)


def test_each_card_gets_its_own_lists():
    first = FactCard.model_validate(GOOD_ANSWER)
    second = FactCard(doc_type="other", title="B", summary="b")
    second.part_numbers.append("1234")
    assert first.part_numbers == []                 # default_factory: not one shared list


def test_checked_fact_has_the_fact_fields_plus_two():
    fact = FactCard.model_validate(GOOD_ANSWER).facts[0]
    checked = CheckedFact(**fact.model_dump())
    assert checked.quote == fact.quote              # inherited from Fact
    assert checked.check == "unverified"            # new field, safe default until checked
    assert checked.found_in == ""


def test_a_stored_card_survives_saving_and_loading():
    fact = CheckedFact(kind="signature", subject="QA approval", value="blank", location="page 2",
                       quote="Approved by (Quality Assurance)", check="verified", found_in="page 2")
    card = StoredCard(file_name="12_OQ_Report.pdf", rel_path="12_OQ_Report.pdf", sha256="abc",
                      model="test", prompt_version="test", created="2026-12-01T09:00:00",
                      doc_type="oq_report", title="OQ Report", summary="s", facts=[fact])
    text = card.model_dump_json()
    assert StoredCard.model_validate_json(text) == card
    assert card.check_counts() == {"verified": 1}


def test_the_shape_the_ai_sees_is_flat_and_described():
    schema = FactCard.model_json_schema()
    assert "control_plan" in schema["properties"]["doc_type"]["description"]
    text = json.dumps(schema)
    assert "null" not in text                       # no "maybe missing" fields anywhere
    assert "anyOf" not in text
