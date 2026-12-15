"""
Step 1: read every file in a packet into labeled units ("page 3", "sheet Control Plan rows 1-200",
"section: Summary of change") so every later finding can say exactly where it came from.

Results are cached by file fingerprint (SHA-256): re-running only reads new or changed files.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".xlsx", ".xlsm", ".txt", ".md", ".csv"}
READER_VERSION = "reader-v1"
XLSX_ROWS_PER_UNIT = 200
TEXT_LINES_PER_UNIT = 150


@dataclass
class Unit:
    label: str
    text: str


@dataclass
class DocText:
    file_name: str
    rel_path: str
    sha256: str
    ext: str
    method: str
    units: list[Unit] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    vision: str = ""  # set by vision.apply_saved: tag of the page transcriptions in use ("" = none)
    vision_pages: list[int] = field(default_factory=list)  # pages whose text came from the image

    @property
    def chars(self) -> int:
        return sum(len(u.text) for u in self.units)

    def as_prompt_text(self, units: list[Unit] | None = None) -> str:
        return "\n\n".join(f"[{u.label}]\n{u.text}" for u in (units or self.units))

    @classmethod
    def from_dict(cls, d: dict) -> "DocText":
        d = dict(d)
        d["units"] = [Unit(**u) for u in d["units"]]
        return cls(**d)


@dataclass
class Inventory:
    files: list[Path]
    skipped: list[tuple[str, str]]  # (relative path, reason)
    duplicates: list[tuple[str, str]]  # (relative path, duplicate of)


# --------------------------------------------------------------------------- helpers
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.6g}"
    return " ".join(str(v).split())


def inventory(folder: Path) -> Inventory:
    files, skipped, dups, seen = [], [], [], {}
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(folder).as_posix()
        if any(
            part.startswith(".") for part in p.relative_to(folder).parts
        ) or p.name.startswith("~$"):
            continue  # hidden files and Office lock files
        if p.suffix.lower() not in SUPPORTED:
            skipped.append((rel, f"unsupported type {p.suffix or '(none)'}"))
            continue
        digest = sha256_file(p)
        if digest in seen:
            dups.append((rel, seen[digest]))
            continue
        seen[digest] = rel
        files.append(p)
    return Inventory(files, skipped, dups)


# --------------------------------------------------------------------------- extractors
def _read_pdf(path: Path) -> tuple[str, list[Unit], list[str]]:
    warnings: list[str] = []
    try:
        import fitz  # PyMuPDF (optional, often better on tables)

        doc = fitz.open(path)
        pages = [p.get_text("text") for p in doc]
        method = "pymupdf"
    except ImportError:
        from pypdf import PdfReader

        pages = [p.extract_text() or "" for p in PdfReader(path).pages]
        method = "pypdf"
    units = []
    for i, text in enumerate(pages, 1):
        if len(text.strip()) < 20:
            warnings.append(
                f"page {i} has little or no text (scanned image?). OCR is not supported yet."
            )
        units.append(Unit(f"page {i}", text.strip()))
    return method, units, warnings


def _read_docx(path: Path) -> tuple[str, list[Unit], list[str]]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(path)
    units: list[Unit] = []
    label, lines = "section: (start of document)", []

    def flush():
        if any(l.strip() for l in lines):
            units.append(Unit(label, "\n".join(lines).strip()))

    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(child, doc)
            style = (p.style.name if p.style is not None else "") or ""
            text = p.text.strip()
            if not text:
                continue
            if style.startswith("Heading") or style == "Title":
                flush()
                label, lines = f"section: {text}", []
            else:
                lines.append(("- " if "List" in style else "") + text)
        elif tag == "tbl":
            for row in Table(child, doc).rows:
                cells, prev = [], None
                for c in row.cells:  # merged cells repeat; drop consecutive duplicates
                    t = _cell(c.text)
                    if t != prev:
                        cells.append(t)
                    prev = t
                lines.append(" | ".join(cells))
    flush()
    warnings = [
        "Word files have no fixed page numbers; locations are given by section heading."
    ]
    return "python-docx", units, warnings


def _read_xlsx(path: Path) -> tuple[str, list[Unit], list[str]]:
    from openpyxl import load_workbook

    wb = load_workbook(path, data_only=True, read_only=True)
    units, warnings = [], []
    for ws in wb.worksheets:
        hidden = (
            " (hidden)" if getattr(ws, "sheet_state", "visible") != "visible" else ""
        )
        rows = []
        for r_idx, row in enumerate(ws.iter_rows(values_only=True), 1):
            vals = [_cell(v) for v in row]
            while vals and not vals[-1]:
                vals.pop()
            if any(vals):
                rows.append((r_idx, f"R{r_idx}: " + " | ".join(vals)))
        if not rows:
            continue
        for i in range(0, len(rows), XLSX_ROWS_PER_UNIT):
            block = rows[i : i + XLSX_ROWS_PER_UNIT]
            label = f"sheet {ws.title}{hidden}"
            if len(rows) > XLSX_ROWS_PER_UNIT:
                label += f" rows {block[0][0]}-{block[-1][0]}"
            units.append(Unit(label, "\n".join(t for _, t in block)))
    wb.close()
    return "openpyxl", units, warnings


def _read_text(path: Path) -> tuple[str, list[Unit], list[str]]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    units = []
    for i in range(0, max(len(lines), 1), TEXT_LINES_PER_UNIT):
        block = lines[i : i + TEXT_LINES_PER_UNIT]
        units.append(Unit(f"lines {i + 1}-{i + len(block)}", "\n".join(block)))
    return "text", units, []


READERS = {
    ".pdf": _read_pdf,
    ".docx": _read_docx,
    ".xlsx": _read_xlsx,
    ".xlsm": _read_xlsx,
    ".txt": _read_text,
    ".md": _read_text,
    ".csv": _read_text,
}


def extract(path: Path, folder: Path, digest: str | None = None) -> DocText:
    ext = path.suffix.lower()
    digest = digest or sha256_file(path)
    rel = path.relative_to(folder).as_posix()
    try:
        method, units, warnings = READERS[ext](path)
    except (
        Exception
    ) as exc:  # noqa: BLE001 - an unreadable file becomes a finding, not a crash
        return DocText(
            path.name,
            rel,
            digest,
            ext,
            "failed",
            [],
            [f"could not read file: {type(exc).__name__}: {exc}"],
        )
    if not units:
        warnings.append("no text extracted")
    return DocText(path.name, rel, digest, ext, method, units, warnings)


def read_packet(folder: Path, out_dir: Path) -> tuple[list[DocText], Inventory]:
    """Extract every supported file, reusing the cache in out_dir/extracted/."""
    from .vision import apply_saved  # here, not at the top: vision.py imports this module

    inv = inventory(folder)
    cache = out_dir / "extracted"
    cache.mkdir(parents=True, exist_ok=True)
    docs = []
    for path in inv.files:
        digest = sha256_file(path)
        cached = cache / f"{digest[:16]}.json"
        if cached.exists():
            data = json.loads(cached.read_text(encoding="utf-8"))
            if data.get("reader_version") == READER_VERSION:
                data.pop("reader_version")
                doc = DocText.from_dict(data)
                doc.rel_path = path.relative_to(
                    folder
                ).as_posix()  # file may have been renamed
                doc.file_name = path.name
                apply_saved(doc, cache)  # scanned pages read earlier (no model call)
                docs.append(doc)
                continue
        doc = extract(path, folder, digest)
        cached.write_text(
            json.dumps(
                {"reader_version": READER_VERSION, **asdict(doc)},
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        apply_saved(doc, cache)
        docs.append(doc)
    return docs, inv
