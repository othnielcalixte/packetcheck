"""
fake.py - Lesson 5 of PacketCheck (part 2 of 2)

A pretend AI for PROVIDER=fake. It needs no key and no internet, answers
instantly, and costs nothing, so tests run anywhere. It does NOT understand
documents. It copies the first few lines of each page or sheet as "facts",
then adds two deliberate mistakes so you can watch the quote check catch them:

    a made-up quote                               -> should come back UNVERIFIED
    a real quote with the wrong page (2+ pages)   -> should come back RELOCATED

Lesson 5 teaches it fact cards. Lessons 9 and 11 teach it the story and the chat.
"""

from .schemas import Fact, FactCard


# ============================================================================
# PART 1 - Reading the prompt back
# ============================================================================
# The prompt the fake AI receives looks like this (Lesson 6 builds it):
#
#     File name: 06_Control_Plan_7741-0215.xlsx
#     Extraction notes: none
#
#     --- DOCUMENT TEXT ---
#     [sheet Control Plan]
#     R1: SYNTHETIC TEST DOCUMENT ...
#     --- END OF DOCUMENT TEXT ---

def find_file_name(prompt: str) -> str:
    """The text after 'File name:'."""
    for line in prompt.splitlines():
        if line.startswith("File name:"):
            return line[len("File name:"):].strip()
    return "unknown file"


def is_label_line(line: str) -> bool:
    """True for a unit label line like '[page 2]' or '[sheet Control Plan]'."""
    return line.startswith("[") and line.endswith("]") and "]" not in line[1:-1] and len(line) > 2


def find_units(prompt: str) -> list[tuple[str, list[str]]]:
    """Split the document text back into (label, lines) pairs."""
    units = []
    for line in prompt.splitlines():
        if line.startswith("--- END OF DOCUMENT TEXT"):
            break                                   # nothing after this is document text
        if is_label_line(line):
            units.append((line[1:-1], []))          # a new unit: the label without the [ ]
        elif units:
            units[-1][1].append(line)               # a line of the unit we're in
    return units


# ============================================================================
# PART 2 - The pretend answer
# ============================================================================

class FakeChat:
    """Stands in for a real LangChain chat model. ModelClient (llm.py) calls
    structured() for shaped answers and invoke() for plain text."""

    def structured(self, schema, system: str, user: str):
        if schema is not FactCard:
            raise NotImplementedError("the fake model only makes FactCards so far")
        name = find_file_name(user)
        units = find_units(user)

        facts = []
        for label, lines in units:
            useful = []
            for line in lines:
                if len(line.strip()) > 8 and "SYNTHETIC" not in line:   # skip blanks and the banner
                    useful.append(line.strip())
            for line in useful[:3]:                                      # the first 3 useful lines
                quote = " ".join(line.split()[:12])                      # at most 12 words
                facts.append(Fact(kind="other", subject="Line copied by fake model",
                                  value=quote[:60], location=label, quote=quote))

        # Mistake 1: a quote that is in no document.
        first_label = units[0][0] if units else "page 1"
        facts.append(Fact(kind="other", subject="Self-test: invented quote (should be UNVERIFIED)",
                          value="n/a", location=first_label,
                          quote="this sentence was invented by the fake model"))

        # Mistake 2: a real quote, said to be on the LAST page although it's on an earlier one.
        if len(units) > 1:
            last_label = units[-1][0]
            borrowed = None
            for fact in facts:                                           # find one (never change a
                if fact.subject.startswith("Line copied") and fact.location != last_label:
                    borrowed = fact                                      # list while looping over it)
                    break
            if borrowed is not None:
                facts.append(Fact(kind="other",
                                  subject="Self-test: right quote, wrong location (should be moved)",
                                  value="n/a", location=last_label, quote=borrowed.quote))

        return FactCard(doc_type="other", title=name,
                        summary=f"Offline fake card for {name}.", facts=facts)

    def invoke(self, messages):
        """A plain-text reply. Real chat models return an object with .content."""
        return FakeReply("OK (fake model)")


class FakeReply:
    """Looks like LangChain's reply object: the text is in .content."""
    def __init__(self, content: str):
        self.content = content
