"""
Quote check: every quote the model gives must really be in the document.

  verified     quote found in the unit the model said (e.g. "page 2")
  relocated    quote found, but in a different unit -> location corrected
  approximate  ~90%+ of the quote's words found together in one unit (minor paraphrase)
  unverified   not found -> treat as a possible hallucination

A quote that is exactly a sheet tab name or Word heading (e.g. "PFMEA Rev D") counts as verified:
that text is real, it just lives in the unit's label instead of its body.
"""

from __future__ import annotations

import re
import unicodedata

from .reader import Unit

_DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
_QUOTES = {ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"'}


def norm(s: str) -> str:
    s = (
        unicodedata.normalize("NFKC", s or "")
        .translate(_DASHES)
        .translate(_QUOTES)
        .lower()
    )
    s = s.replace("|", " ")
    s = re.sub(r"\br\d+:\s*", " ", s)  # spreadsheet row prefixes "R5:"
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .,:;\"'")


def _key(label: str) -> str:
    """'sheet Control Plan rows 1-200' -> 'sheet control plan'; 'page 3' -> 'page 3'."""
    return re.sub(r"\s+rows \d+-\d+$", "", norm(label)).replace(" (hidden)", "")


def _claimed(units: list[Unit], location: str) -> list[Unit]:
    loc = norm(location)
    has = (
        lambda key: bool(key) and re.search(re.escape(key) + r"(?!\d)", loc) is not None
    )  # "page 1" != "page 12"
    hits = [u for u in units if has(_key(u.label))]
    if not hits:  # "section: summary of change" written as just "summary of change"
        hits = [
            u
            for u in units
            if _key(u.label).replace("section: ", "") in loc and ":" in u.label
        ]
    return hits


def _name(label: str) -> str:
    """'sheet PFMEA Rev D' -> 'pfmea rev d'; 'section: Summary of change' -> 'summary of change'."""
    return re.sub(r"^(sheet|section:)\s*", "", _key(label))


def _token_cover(q: str, text: str) -> float:
    words = [w for w in q.split() if len(w) > 1]
    if not words:
        return 0.0
    return sum(1 for w in words if w in text) / len(words)


def check_quote(quote: str, location: str, units: list[Unit]) -> tuple[str, str]:
    q = norm(quote)
    if len(q) < 3:
        return "unverified", ""
    normed = [(u, norm(u.text)) for u in units]
    claimed = {id(u) for u in _claimed(units, location)}
    for u, t in normed:
        if id(u) in claimed and q in t:
            return "verified", u.label
    for u in units:  # the quote is the sheet tab / section heading itself, e.g. "PFMEA Rev D"
        if q == _name(u.label):
            return "verified", u.label
    for u, t in normed:
        if q in t:
            return "relocated", u.label
    best = max(normed, key=lambda ut: _token_cover(q, ut[1]), default=None)
    if best and _token_cover(q, best[1]) >= 0.9:
        return "approximate", best[0].label
    return "unverified", ""
