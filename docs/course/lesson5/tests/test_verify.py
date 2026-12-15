"""Tests for verify.py. Run them with:   python -m pytest -q

pytest finds every file named test_*.py, runs every function named test_*,
and reports any `assert` that turns out False. No files or AI needed here:
we build the units by hand."""

from packetcheck.reader import Unit
from packetcheck.verify import check_quote, norm

# A tiny pretend document: two pages and one spreadsheet sheet.
UNITS = [
    Unit(label="page 1", text="Executed per protocol OQ-7741-01 on 2026-09-03.\n"
                              "Conclusion: The OQ acceptance criteria were met at all process settings."),
    Unit(label="page 2", text="Approved by (Quality Assurance)\nSignature: ____"),
    Unit(label="sheet Control Plan", text="R2: Part Number | 7741-0251 | Rev | D"),
]


def test_norm_ignores_case_dashes_and_pipes():
    assert norm("Rev C\u2013D") == "rev c-d"                    # long dash -> plain dash
    assert norm("R2: Part Number | 7741-0251") == "part number 7741-0251"


def test_verified_when_quote_is_where_the_ai_said():
    assert check_quote("approved by (quality assurance)", "page 2", UNITS) == ("verified", "page 2")


def test_relocated_when_quote_is_on_another_page():
    assert check_quote("Approved by (Quality Assurance)", "page 1", UNITS) == ("relocated", "page 2")


def test_page_1_is_not_page_12():
    # "page 12" mentions "page 1" as text, but must NOT count as pointing at page 1
    status, found_in = check_quote("protocol OQ-7741-01", "page 12", UNITS)
    assert status == "relocated"
    assert found_in == "page 1"


def test_pipes_and_row_numbers_do_not_matter():
    assert check_quote("Part Number 7741-0251", "sheet Control Plan", UNITS) == ("verified", "sheet Control Plan")


def test_sheet_name_counts_as_a_real_quote():
    assert check_quote("Control Plan", "the spreadsheet", UNITS) == ("verified", "sheet Control Plan")


def test_one_word_changed_is_approximate():
    # 10 words, 9 of them on page 1 ("every" is not) -> 90% -> approximate
    quote = "The OQ acceptance criteria were met at every process setting"
    assert check_quote(quote, "page 1", UNITS) == ("approximate", "page 1")


def test_two_words_changed_is_unverified():
    # 10 words, only 8 on page 1 -> 80% -> not close enough
    quote = "The OQ acceptance criteria were met at every single setting"
    assert check_quote(quote, "page 1", UNITS) == ("unverified", "")


def test_invented_quote_is_unverified():
    assert check_quote("Approved by S. Patel", "page 2", UNITS) == ("unverified", "")
