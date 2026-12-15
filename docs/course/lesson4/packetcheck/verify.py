"""
verify.py - Lesson 2 of PacketCheck

Job: prove that a quote is REALLY in a document. Later lessons ask the AI to
quote the documents, and an AI can invent a quote that sounds right. So every
quote gets checked against the units from reader.py, and gets one of four answers:

    verified     found in the unit the AI pointed at ("page 2")
    relocated    found, but in a DIFFERENT unit, so the location gets corrected
    approximate  90% or more of its words are in one unit (a small paraphrase)
    unverified   not found: treat it as possibly made up, a human must look

The one function the rest of PacketCheck calls is check_quote().
No AI in this file. Just Python.

Run it:   python -m packetcheck.verify samples/RC-DEMO-7741
"""

# ============================================================================
# PART 1 - Imports and the character fixes
# ============================================================================

import re                               # "regular expressions": patterns for finding text
import sys
import unicodedata                      # knows every character in Unicode
from pathlib import Path

from .reader import Unit, read_packet   # the dot means "from THIS package" (your reader.py)

# Documents are full of look-alike characters. Word turns "-" into a long dash
# and ' into a curly quote. The AI often types the plain one. To Python they are
# different characters, so "Rev C-D" would NOT be found in "Rev C–D" (long dash).
# str.maketrans builds a "swap table": each key character becomes its value.
# The \u2013 style is a character's Unicode number, so you can type it on any keyboard.
CHARACTER_FIXES = str.maketrans({
    "\u2010": "-",      # hyphen
    "\u2011": "-",      # non-breaking hyphen
    "\u2012": "-",      # figure dash
    "\u2013": "-",      # en dash        –
    "\u2014": "-",      # em dash        —
    "\u2212": "-",      # minus sign     −
    "\u2018": "'",      # left single quote   ‘
    "\u2019": "'",      # right single quote  ’
    "\u201c": '"',      # left double quote   “
    "\u201d": '"',      # right double quote  ”
})

# Two small patterns. r"..." is a "raw string": the backslashes stay as typed.
#   \b  = the start of a word      \d+ = one or more digits      \s* = any spaces
ROW_PREFIX = re.compile(r"\br\d+:\s*")          # the "r6: " at the start of a spreadsheet row
ROWS_SUFFIX = re.compile(r"\s+rows \d+-\d+$")   # " rows 1-200" at the END of a label ($ = end)


# ============================================================================
# PART 2 - norm(): make two pieces of text comparable
# ============================================================================

def norm(text: str) -> str:
    """Return a "normalized" copy of the text: same words, but no differences
    that don't matter (capitals, dashes, curly quotes, spacing, table pipes,
    row numbers). We always compare norm(quote) with norm(document text)."""
    text = text or ""                                   # None becomes "" so nothing below crashes
    text = unicodedata.normalize("NFKC", text)          # e.g. the single character "½" becomes "1/2"
    text = text.translate(CHARACTER_FIXES)              # long dashes and curly quotes -> plain ones
    text = text.lower()                                 # "Rev D" and "REV D" now match
    text = text.replace("|", " ")                       # table cells were joined with " | " in reader.py
    text = ROW_PREFIX.sub(" ", text)                    # remove "r6: " so a quote can span two rows
    text = " ".join(text.split())                       # any run of spaces / new lines -> one space
    return text.strip(" .,:;\"'")                       # drop punctuation hanging off the two ends


# ============================================================================
# PART 3 - Reading labels
# ============================================================================

def label_key(label: str) -> str:
    """The label in a form we can search for inside the AI's location.
    'sheet Control Plan (hidden)' -> 'sheet control plan'   'page 3' -> 'page 3'
    A very big sheet can be split into pieces like 'sheet Control Plan rows 1-200';
    the AI usually just says 'sheet Control Plan', so the rows part is dropped."""
    key = norm(label)
    key = ROWS_SUFFIX.sub("", key)          # .sub("", ...) = replace what the pattern found with nothing
    key = key.replace(" (hidden)", "")
    return key


def label_name(label: str) -> str:
    """Just the NAME part of a label, without 'sheet' or 'section:'.
    'sheet PFMEA Rev D' -> 'pfmea rev d'   'section: Summary of change' -> 'summary of change'"""
    name = label_key(label)
    if name.startswith("sheet"):
        name = name[len("sheet"):]          # slicing: everything after the first 5 characters
    elif name.startswith("section:"):
        name = name[len("section:"):]
    return name.strip()


def mentions(location: str, key: str) -> bool:
    """True if `key` appears in `location` and is NOT followed by another digit.
    Without that rule, "page 1" would be found inside "page 12"."""
    if not key:
        return False
    start = 0
    while True:
        position = location.find(key, start)    # .find gives the index where it starts, or -1
        if position == -1:
            return False                        # not there (any more)
        after = position + len(key)             # the index of the character right after the match
        if after == len(location) or not location[after].isdigit():
            return True                         # it ends there, or the next character isn't a digit
        start = position + 1                    # "page 12": keep looking further along


# ============================================================================
# PART 4 - Which units did the AI point at?
# ============================================================================

def units_named_in(location: str, units: list[Unit]) -> list[Unit]:
    """The units that the AI's location refers to. The AI might write
    "page 2", "Page 2 of the report", or "sheet Control Plan, R6"."""
    location = norm(location)
    named = []
    for unit in units:
        if mentions(location, label_key(unit.label)):
            named.append(unit)

    # Second chance for Word sections: the AI often writes "Summary of change"
    # without the "section:" in front.
    if not named:
        for unit in units:
            heading = label_key(unit.label).replace("section: ", "")
            if ":" in unit.label and heading in location:
                named.append(unit)
    return named


# ============================================================================
# PART 5 - How much of a quote is there? (for near-misses)
# ============================================================================

def word_coverage(quote: str, text: str) -> float:
    """The share of the quote's words found in the text: 1.0 means all, 0.5 half.
    Both should already be normalized. One-letter words like "a" are ignored."""
    words = []
    for word in quote.split():
        if len(word) > 1:
            words.append(word)
    if not words:
        return 0.0                              # nothing to count; also avoids dividing by zero
    found = 0
    for word in words:
        if word in text:                        # "in" on strings = "appears somewhere inside"
            found = found + 1
    return found / len(words)                   # "/" always gives a float: 9 / 10 = 0.9


# ============================================================================
# PART 6 - check_quote(): the four answers
# ============================================================================

def check_quote(quote: str, location: str, units: list[Unit]) -> tuple[str, str]:
    """Check one quote against one document's units.
    Returns (status, label where it was found). The label is "" when not found.
    The checks go from strictest to loosest; the first one that succeeds wins."""
    wanted = norm(quote)
    if len(wanted) < 3:
        return "unverified", ""                 # "", "a", "ok" can't prove anything

    # 1. In the unit the AI named?  -> verified
    for unit in units_named_in(location, units):
        if wanted in norm(unit.text):
            return "verified", unit.label

    # 2. Is the quote the sheet's or section's NAME itself, like "PFMEA Rev D"?
    #    That text is real; it just lives in the label instead of the body.
    for unit in units:
        if wanted == label_name(unit.label):
            return "verified", unit.label

    # 3. Somewhere else in the same document?  -> relocated (and we say where)
    for unit in units:
        if wanted in norm(unit.text):
            return "relocated", unit.label

    # 4. Nearly all its words together in one unit?  -> approximate
    best_unit = None
    best_score = 0.0
    for unit in units:
        score = word_coverage(wanted, norm(unit.text))
        if best_unit is None or score > best_score:    # ">" keeps the FIRST unit when two tie
            best_unit = unit
            best_score = score
    if best_unit is not None and best_score >= 0.9:
        return "approximate", best_unit.label

    # 5. Nothing matched.
    return "unverified", ""


# ============================================================================
# PART 7 - Try it from the terminal
# ============================================================================
#   python -m packetcheck.verify samples/RC-DEMO-7741
#       runs the six example checks below
#   python -m packetcheck.verify samples/RC-DEMO-7741 12_ "Approved by" "page 2"
#       checks YOUR quote: folder, part of a file name, quote, location

# Each example is a tuple: (part of the file name, quote, where the "AI" says it is)
EXAMPLES = [
    ("12_", "Approved by (Quality Assurance)", "page 2"),
    ("12_", "Approved by (Quality Assurance)", "page 1"),
    ("06_", "Part Number 7741-0251", "sheet Control Plan, R2"),
    ("05_", "PFMEA Rev D", "sheet PFMEA Rev D"),
    ("12_", "The OQ acceptance criteria were met at every process setting", "page 1"),
    ("12_", "Approved by S. Patel on 2026-09-12", "page 2"),
]


def find_doc(docs, name_part: str):
    """The first document whose file name contains name_part, or None."""
    for doc in docs:
        if name_part.lower() in doc.file_name.lower():
            return doc
    return None


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")

    if len(sys.argv) not in (2, 5):
        print("Usage: python -m packetcheck.verify <packet folder> [file name part] [quote] [location]")
        sys.exit(1)

    docs, skipped, duplicates = read_packet(Path(sys.argv[1]))

    if len(sys.argv) == 5:
        checks = [(sys.argv[2], sys.argv[3], sys.argv[4])]   # just the one you typed
    else:
        checks = EXAMPLES

    for name_part, quote, location in checks:
        doc = find_doc(docs, name_part)
        if doc is None:
            print(f"No file name contains {name_part!r}")      # !r prints it with quotes around it
            continue
        status, found_in = check_quote(quote, location, doc.units)
        print(f"{status.upper():12} {doc.file_name}")
        print(f"             quote:    {quote!r}")
        print(f"             said:     {location}")
        print(f"             found in: {found_in or '-'}\n")
