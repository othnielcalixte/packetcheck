"""
Scanned pages: read a PDF page that has no text layer by sending the page itself to the model.

pypdf only reads a PDF's text layer. A scanned certificate or a photographed form has none, so its
pages came back empty and the whole review was blind to them. This module:

  1. finds those pages (almost no text, or little text plus an image),
  2. cuts each one into a one-page PDF (pypdf, no new package) and asks the model for an exact
     transcription (PageTranscription, prompt in prompts.py),
  3. saves it next to the extracted text: reviews/<packet>/extracted/<sha>.vision.json,
  4. puts the transcription in as that page's text, keeping its label ("page 3"), with a note
     saying the text came from the image.

Everything after that (fact cards, cross-check, story, chat, quote check) works unchanged. Quotes on
these pages are checked against the transcription, not the original image, and the notes say so.

`apply_saved` never calls the model, so read_packet uses it everywhere (chat, reopening a review).
`transcribe_scanned_pages` is the paid step; the review and `cards` run it after reading.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Callable

from .prompts import VISION_PROMPT_VERSION, VISION_SYSTEM, VISION_USER
from .reader import DocText

MIN_TEXT = 20          # fewer characters than this: the page is treated as an image
MIXED_TEXT = 200       # fewer than this AND an image on the page: mostly a scan with a printed header


def saved_path(cache: Path, doc: DocText) -> Path:
    return cache / f"{doc.sha256[:16]}.vision.json"


def load_saved(cache: Path, doc: DocText) -> dict:
    """Saved transcriptions for this file, or {} (also when made with an older prompt)."""
    path = saved_path(cache, doc)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if data.get("prompt_version") == VISION_PROMPT_VERSION else {}


def _page_number(label: str) -> int:
    return int(label.split()[1]) if label.startswith("page ") and label.split()[1].isdigit() else 0


def _note(page: int, entry: dict) -> str:
    extra = f"; {entry['notes']}" if entry.get("notes") else ""
    return (f"page {page}: no text layer, so its text was transcribed from the page image by "
            f"{entry.get('model', 'the model')} (legibility: {entry.get('legibility', '?')}{extra}). "
            f"Quotes from this page are checked against that transcription.")


def apply_saved(doc: DocText, cache: Path) -> None:
    """Put saved transcriptions in as page text. No model call. Safe to run twice."""
    data = load_saved(cache, doc)
    if not data.get("pages"):
        return
    units = {_page_number(u.label): u for u in doc.units}
    for key in sorted(data["pages"], key=int):
        page, entry = int(key), data["pages"][key]
        if page not in units:
            continue
        units[page].text = entry["text"].strip()
        doc.warnings = [w for w in doc.warnings
                        if not w.startswith(f"page {page} has little or no text")
                        and not w.startswith(f"page {page}: no text layer")]
        doc.warnings.append(_note(page, entry))
        if page not in doc.vision_pages:
            doc.vision_pages.append(page)
    if not doc.method.endswith("+vision"):
        doc.method += "+vision"
    pages = json.dumps(data["pages"], sort_keys=True, ensure_ascii=False)
    doc.vision = f"{VISION_PROMPT_VERSION}:{hashlib.sha256(pages.encode('utf-8')).hexdigest()[:12]}"


def pages_needing_vision(doc: DocText, pdf_path: Path) -> list[int]:
    """Pages of a PDF that need reading from the image (and haven't been yet)."""
    if doc.ext != ".pdf" or doc.method == "failed":
        return []
    wanted, reader = [], None
    for unit in doc.units:
        page = _page_number(unit.label)
        if not page or page in doc.vision_pages:
            continue
        chars = len(unit.text.strip())
        if chars < MIN_TEXT:
            wanted.append(page)
        elif chars < MIXED_TEXT:
            try:
                if reader is None:
                    from pypdf import PdfReader
                    reader = PdfReader(pdf_path)
                if len(reader.pages[page - 1].images) > 0:
                    wanted.append(page)
            except Exception:  # noqa: BLE001 - can't tell: leave the page as it is
                pass
    return wanted


def one_page_pdf(pdf_path: Path, page: int) -> bytes:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    writer.add_page(PdfReader(pdf_path).pages[page - 1])
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def transcribe_scanned_pages(docs: list[DocText], folder: Path, out: Path, client, *,
                             enabled: bool = True,
                             on_progress: Callable[[str], None] = print) -> int:
    """Transcribe every page that needs it, save, and apply. Returns pages transcribed now.
    A failure never stops the review: the page stays unread and is tried again next run."""
    from .schemas import PageTranscription

    cache = out / "extracted"
    model_id = f"{client.s.provider}:{client.s.model}"
    done = 0
    for doc in docs:
        pdf_path = folder / doc.rel_path
        pages = pages_needing_vision(doc, pdf_path)
        if not pages:
            continue
        listed = ", ".join(str(p) for p in pages)
        if not enabled:
            on_progress(f"{doc.file_name}: page(s) {listed} have no text layer and VISION=off, "
                        "so they stay unread")
            continue
        data = load_saved(cache, doc) or {"prompt_version": VISION_PROMPT_VERSION, "pages": {}}
        total = len(doc.units)
        for page in pages:
            on_progress(f"{doc.file_name}: page {page} has no text layer; reading the page image "
                        f"with {model_id} ...")
            try:
                result = client.structured(
                    PageTranscription, VISION_SYSTEM,
                    VISION_USER.format(file_name=doc.file_name, page=page, pages=total),
                    pdf=one_page_pdf(pdf_path, page))
            except Exception as exc:  # noqa: BLE001 - report it and stop asking this provider
                on_progress(f"    could not read the page image: {str(exc)[:300]}\n"
                            "    Scanned pages stay unread this run (tried again next run). "
                            "If this provider can't read images, set VISION=off in .env.")
                return done
            data["pages"][str(page)] = {"text": result.text, "legibility": result.legibility,
                                        "notes": result.notes, "model": model_id}
            saved_path(cache, doc).write_text(json.dumps(data, ensure_ascii=False, indent=1),
                                              encoding="utf-8")   # save each page: a crash keeps the rest
            done += 1
            on_progress(f"    {len(result.text)} characters, legibility: {result.legibility}")
        apply_saved(doc, cache)
    return done
