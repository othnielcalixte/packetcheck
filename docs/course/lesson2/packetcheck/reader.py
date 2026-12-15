"""
reader.py - Lesson 1 of PacketCheck

Job: open every document in a packet folder and turn it into plain text,
split into labeled pieces ("units"), so every later step can say exactly
WHERE something came from:

    PDF   -> one unit per page              label: "page 3"
    Word  -> one unit per heading           label: "section: Summary of change"
    Excel -> one unit per sheet             label: "sheet Control Plan"
             (each row starts with its row number, like "R6: ...")
    Text  -> one unit for the whole file    label: "lines 1-40"

No AI in this file. Just Python and three libraries: pypdf, python-docx, openpyxl.

Run it:   python -m packetcheck.reader samples/RC-DEMO-7741
"""

# ============================================================================
# PART 1 - Imports and settings
# ============================================================================

import hashlib                          # makes "fingerprints" of files (SHA-256)
import sys                              # lets us read words typed after the command
from dataclasses import dataclass, field
from pathlib import Path                # Path = a file or folder location (works on Mac AND Windows)

from docx import Document               # python-docx: opens .docx Word files
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook      # openpyxl: opens .xlsx Excel files
from pypdf import PdfReader             # pypdf: opens .pdf files

# The file types we know how to read. Anything else is skipped and reported.
SUPPORTED = {".pdf", ".docx", ".xlsx", ".xlsm", ".txt", ".md", ".csv"}


# ============================================================================
# PART 2 - The two containers for our data
# ============================================================================
# A dataclass is a class whose job is to HOLD data. You list the fields and
# Python writes the boring parts (like __init__) for you.

@dataclass
class Unit:
    """One labeled piece of a document, for example page 2 of a PDF."""
    label: str      # where it came from: "page 2", "sheet Checklist", ...
    text: str       # the text found there


@dataclass
class DocText:
    """Everything we pulled out of ONE file."""
    file_name: str              # "03_Drawing_7741-0215_RevD.pdf"
    ext: str                    # ".pdf"
    sha256: str                 # the file's fingerprint (see fingerprint() below)
    method: str                 # which library read it: "pypdf", "python-docx", ... or "failed"
    # A list must use field(default_factory=list), not "= []".
    # With "= []" every DocText would SHARE one list. This gives each its own.
    units: list[Unit] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)   # problems worth telling the user

    def total_chars(self) -> int:
        """How many characters of text we got from this file."""
        total = 0
        for unit in self.units:
            total = total + len(unit.text)
        return total

    def as_prompt_text(self) -> str:
        """All units as one string, each starting with its [label].
        In a later lesson this exact text is what we send to the AI."""
        parts = []
        for unit in self.units:
            parts.append(f"[{unit.label}]\n{unit.text}")
        return "\n\n".join(parts)


# ============================================================================
# PART 3 - Small helpers
# ============================================================================

def fingerprint(path: Path) -> str:
    """Return the SHA-256 fingerprint of a file's bytes.

    Two files with exactly the same content always get the same fingerprint,
    even if their names are different. We use it to spot duplicates, and
    later to know which files changed since the last review.
    """
    hasher = hashlib.sha256()
    with open(path, "rb") as f:             # "rb" = read bytes, not text
        while True:
            block = f.read(1024 * 1024)      # 1 MB at a time, so huge files don't fill memory
            if not block:                    # an empty block means we reached the end
                break
            hasher.update(block)
    return hasher.hexdigest()                # 64 characters, like "9f86d081884c7d65..."


def clean_cell(value) -> str:
    """Turn one table cell (Excel or Word) into tidy text."""
    if value is None:                        # an empty cell
        return ""
    if isinstance(value, float):             # 3.2700000000000001 -> "3.27"
        return f"{value:.6g}"
    words = str(value).split()               # split on any spaces / tabs / new lines
    return " ".join(words)                   # ...and glue back with single spaces


def save_section(units: list[Unit], label: str, lines: list[str]) -> None:
    """Add a Word section to the list, but only if it has some text in it."""
    text = "\n".join(lines).strip()
    if text:
        units.append(Unit(label=label, text=text))


# ============================================================================
# PART 4 - Find the files in the packet folder
# ============================================================================

def find_files(folder: Path):
    """Look through the folder (and every subfolder) and sort what we find into:
         to_read     files we can read:  a list of (path, fingerprint)
         skipped     files we can't:     a list of (name, reason)
         duplicates  same bytes as a file we already have: a list of (name, original name)
    """
    to_read = []
    skipped = []
    duplicates = []
    seen = {}                                # fingerprint -> name of the first file with it

    for path in sorted(folder.rglob("*")):   # rglob("*") = everything, in all subfolders
        if not path.is_file():
            continue                         # it's a folder; keep going
        parts = path.relative_to(folder).parts
        if any(part.startswith(".") for part in parts):
            continue                         # hidden files and hidden folders (like .DS_Store)
        if path.name.startswith("~$"):
            continue                         # the lock file Word/Excel make while a file is open
        if path.suffix.lower() not in SUPPORTED:
            skipped.append((path.name, f"can't read {path.suffix or 'files with no extension'} yet"))
            continue

        digest = fingerprint(path)
        if digest in seen:
            duplicates.append((path.name, seen[digest]))
            continue
        seen[digest] = path.name
        to_read.append((path, digest))

    return to_read, skipped, duplicates


# ============================================================================
# PART 5 - One reader per file type
# ============================================================================
# Every reader takes a Path and returns two things: (units, warnings).

def read_pdf(path: Path):
    """PDF: one unit per page."""
    units = []
    warnings = []
    pdf = PdfReader(path)
    for number, page in enumerate(pdf.pages, start=1):   # enumerate counts for us: 1, 2, 3...
        text = page.extract_text() or ""                  # "or ''" covers pages with no text at all
        text = text.strip()
        if len(text) < 20:
            warnings.append(f"page {number} has little or no text (a scanned image?). "
                            "OCR is not supported yet.")
        units.append(Unit(label=f"page {number}", text=text))
    return units, warnings


def read_docx(path: Path):
    """Word: one unit per heading. Text before the first heading goes in
    'section: (start of document)'. Tables stay in reading order, one row per
    line, cells joined with ' | '."""
    document = Document(path)
    units = []
    label = "section: (start of document)"
    lines = []

    # iter_inner_content() gives paragraphs AND tables in the order they appear
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue                                  # skip empty paragraphs
            style = block.style.name if block.style is not None else ""
            if style.startswith("Heading") or style == "Title":
                save_section(units, label, lines)         # close the section we were in
                label = f"section: {text}"                # ...and start a new one
                lines = []
            elif "List" in style:
                lines.append("- " + text)                 # keep bullet points looking like bullets
            else:
                lines.append(text)
        else:                                             # not a paragraph, so it's a table
            for row in block.rows:
                cells = []
                for cell in row.cells:
                    text = clean_cell(cell.text)
                    # merged cells show up several times in a row; keep just one copy
                    if not cells or cells[-1] != text:
                        cells.append(text)
                lines.append(" | ".join(cells))

    save_section(units, label, lines)                     # don't forget the last section
    warnings = ["Word files have no fixed page numbers; locations are given by section heading."]
    return units, warnings


def read_xlsx(path: Path):
    """Excel: one unit per sheet. Each row becomes 'R<row number>: cell | cell | cell'."""
    # data_only=True -> a formula cell gives its last saved RESULT, not the formula
    # read_only=True -> faster and lighter on big workbooks
    workbook = load_workbook(path, data_only=True, read_only=True)
    units = []
    warnings = []
    for sheet in workbook.worksheets:
        lines = []
        for row_number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = []
            for value in row:
                cells.append(clean_cell(value))
            while cells and cells[-1] == "":              # drop the empty cells at the END of the row
                cells.pop()
            if cells:                                     # skip rows that are completely empty
                lines.append(f"R{row_number}: " + " | ".join(cells))
        if not lines:
            continue                                      # skip empty sheets
        label = f"sheet {sheet.title}"
        if getattr(sheet, "sheet_state", "visible") != "visible":
            label = label + " (hidden)"
            warnings.append(f"sheet '{sheet.title}' is hidden; it was read anyway.")
        units.append(Unit(label=label, text="\n".join(lines)))
    workbook.close()
    return units, warnings


def read_text(path: Path):
    """Plain text (.txt, .md, .csv): the whole file is one unit."""
    text = path.read_text(encoding="utf-8", errors="replace")   # errors="replace": never crash on odd characters
    line_count = len(text.splitlines())
    return [Unit(label=f"lines 1-{line_count}", text=text)], []


# A dictionary can hold FUNCTIONS as values. Look up the extension, get the
# right reader. Adding a new file type later = write a reader + add one line here.
READERS = {
    ".pdf": read_pdf,
    ".docx": read_docx,
    ".xlsx": read_xlsx,
    ".xlsm": read_xlsx,
    ".txt": read_text,
    ".md": read_text,
    ".csv": read_text,
}

METHOD_NAMES = {
    read_pdf: "pypdf",
    read_docx: "python-docx",
    read_xlsx: "openpyxl",
    read_text: "text",
}


# ============================================================================
# PART 6 - Read one file, then the whole packet
# ============================================================================

def read_file(path: Path, digest: str) -> DocText:
    """Read one file with the right reader. A broken file never crashes the
    program: it comes back with method 'failed' and a warning saying why."""
    ext = path.suffix.lower()
    reader = READERS[ext]
    try:
        units, warnings = reader(path)
    except Exception as error:
        problem = f"could not read file: {type(error).__name__}: {error}"
        return DocText(file_name=path.name, ext=ext, sha256=digest, method="failed",
                       warnings=[problem])

    if not units:
        warnings.append("no text extracted")
    return DocText(file_name=path.name, ext=ext, sha256=digest, method=METHOD_NAMES[reader],
                   units=units, warnings=warnings)


def read_packet(folder: Path):
    """Read every supported file in the folder.
    Returns (docs, skipped, duplicates)."""
    to_read, skipped, duplicates = find_files(folder)
    docs = []
    for path, digest in to_read:
        docs.append(read_file(path, digest))
    return docs, skipped, duplicates


# ============================================================================
# PART 7 - Try it from the terminal
# ============================================================================
#   python -m packetcheck.reader samples/RC-DEMO-7741          a table of every file
#   python -m packetcheck.reader samples/RC-DEMO-7741 06_      ...plus the text of files whose name contains "06_"
#
# This block only runs when you start this file directly, not when another
# file imports it.

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")      # so symbols like ± don't crash a Windows terminal

    if len(sys.argv) < 2:
        print("Usage: python -m packetcheck.reader <packet folder> [part of a file name]")
        sys.exit(1)

    folder = Path(sys.argv[1])
    if not folder.is_dir():
        print(f"Not a folder: {folder}")
        sys.exit(1)

    docs, skipped, duplicates = read_packet(folder)

    print(f"{folder.name}: {len(docs)} readable file(s)\n")
    print(f"{'File':48} {'Method':12} {'Units':>5} {'Chars':>7}")
    for doc in docs:
        print(f"{doc.file_name[:48]:48} {doc.method:12} {len(doc.units):>5} {doc.total_chars():>7}")
        for warning in doc.warnings:
            print(f"    note: {warning}")
    for name, reason in skipped:
        print(f"skipped: {name} ({reason})")
    for name, original in duplicates:
        print(f"duplicate: {name} is identical to {original} (ignored)")

    if len(sys.argv) > 2:                          # show the text of the matching files
        wanted = sys.argv[2].lower()
        for doc in docs:
            if wanted in doc.file_name.lower():
                print(f"\n===== {doc.file_name} =====")
                print(doc.as_prompt_text())
