"""
PacketCheck UI.   Run:  streamlit run app.py

  intro       the emblem: hover to crack it, click to shatter it into the app
  start       drop documents (or open a packet folder), add instructions (Open Review only), review
  packet      STORY / ISSUES / ASK / DOCUMENTS, plus "add documents" and "update review"

PROFILE=ppap in .env gives the manager's version: PPAP only, no instructions box.
Everything shown that comes from a document or the model is HTML-escaped.
"""

from __future__ import annotations

import html
import importlib.util
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)  # .env, reviews/ and packets/ are relative to the project folder

import streamlit as st  # noqa: E402

from packetcheck.ask import ask  # noqa: E402
from packetcheck.crosscheck import save_answers  # noqa: E402
from packetcheck.pipeline import (  # noqa: E402
    load_chat,
    load_review,
    new_files,
    out_dir,
    run_full_review,
    save_chat,
)
from packetcheck.prompts import PPAP_INSTRUCTIONS  # noqa: E402
from packetcheck.reader import SUPPORTED  # noqa: E402
from packetcheck.settings import Settings  # noqa: E402
from packetcheck.story import VERDICT_LABEL, story_summary  # noqa: E402
from packetcheck.ui import emblem_path, emblem_src, intro, stylesheet  # noqa: E402
from packetcheck.ui.richtext import (  # noqa: E402
    SEVERITY_TONE,
    VERDICT_TONE,
    Context,
    doc_style,
    history,
    inline,
    issue_tone,
    structured,
    timeline,
)

PACKETS = ROOT / "packets"
SAMPLES = ROOT / "samples"
EXTS = sorted(e.lstrip(".") for e in SUPPORTED)
SEV_ORDER = {"critical": 0, "major": 1, "minor": 2}
SUGGESTIONS = [
    "Why is this packet not ready?",
    "What should I ask the supplier first?",
    "Which documents are missing?",
    "Is the material change supported by the evidence?",
]
esc = lambda x: html.escape(str(x or ""))
EYE_AVATAR = emblem_path("eye") or None  # the emblem's eye answers in the chat

st.set_page_config(
    page_title="PacketCheck",
    page_icon="👁️",
    layout="wide",
    initial_sidebar_state="collapsed",
)
s = Settings.load()
ss = st.session_state
for k, v in {
    "entered": not s.intro,
    "packet": "",
    "pending": None,
    "flash": "",
    "enter_anim": False,
    "up_key": 0,
    "view": "STORY",
}.items():
    ss.setdefault(k, v)
PPAP = s.profile == "ppap"

# Reviews and chat call the model through LangChain, which is installed in the project's .venv.
# Started with another Python (e.g. Anaconda's `streamlit`), saved reviews still open but every
# model call fails, so say so up front. Same package list as `python -m packetcheck doctor`.
PROVIDER_PKG = {"claude": "langchain_anthropic", "anthropic": "langchain_anthropic",
                "ollama": "langchain_ollama"}
NEEDED = [] if s.provider == "fake" else ["langchain_core", PROVIDER_PKG.get(s.provider, "langchain_openai")]
MISSING = [m for m in NEEDED if importlib.util.find_spec(m) is None]

# =============================================================================== style
# All the CSS lives in packetcheck/ui/style.css (colours, hatches, cards, chips).
# Blank lines are dropped so the markdown parser sees one unbroken <style> block.
st.markdown(
    "<style>\n"
    + "\n".join(line for line in stylesheet().splitlines() if line.strip())
    + "\n</style>",
    unsafe_allow_html=True,
)


def card_html(inner: str, strip: bool = False, tone: str = "ink", cls: str = "") -> str:
    """A rounded card; `tone` colours its hatched top strip, icons and bullets (see style.css)."""
    anim = " pc-enter" if ss.enter_anim else ""
    return (
        f'<div class="pc-wrap t-{tone}{anim}">'
        + ('<div class="pc-strip"></div>' if strip else "")
        + f'<div class="pc-card {cls}">{inner}</div></div>'
    )


def card(inner: str, strip: bool = False, tone: str = "ink", cls: str = "") -> None:
    st.html(card_html(inner, strip, tone, cls))


def head(title: str, meta: str = "") -> str:
    """Section heading: a small hatched square in the card's colour + an UPPERCASE title."""
    right = f'<span class="meta">{meta}</span>' if meta else ""
    return f'<div class="pc-h"><span class="pc-ico"></span>{esc(title)}{right}</div>'


def label(title: str) -> str:
    return f'<div class="pc-label"><span class="pc-ico"></span>{esc(title)}</div>'


def pill(text: str, tone: str = "") -> str:
    """Outlined pill; with a tone it is tinted and gets a colour square, without one it is grey."""
    if not tone:
        return f'<span class="pc-pill muted">{esc(text)}</span>'
    return f'<span class="pc-pill t-{tone}"><i class="pc-ico"></i>{esc(text)}</span>'


def sev_pill(sev: str) -> str:
    return pill(sev, SEVERITY_TONE.get(sev, "ink"))


def mark(check: str) -> str:
    return (
        '<span class="pc-check bad">QUOTE NOT FOUND</span>'
        if check == "unverified"
        else '<span class="pc-check ok">✓ QUOTE CHECKED</span>' if check else ""
    )


def quote_html(file: str, location: str, quote: str, check: str, num: str = "", tone: str = "") -> str:
    """One piece of evidence: file · location · quote check, then the exact quote."""
    cls = f" t-{tone}" if tone else ""
    n = f'<span class="pc-n">{esc(num)}</span>' if num else ""
    return (
        f'<div class="pc-quote{cls}"><div class="src">{n}<span class="pc-file">{esc(file)}</span></div>'
        f'<div class="where"><span class="loc">{esc(location)}</span>{check}</div>'
        f"<blockquote>“{esc(quote)}”</blockquote></div>"
    )


# =============================================================================== intro
if not ss.entered:
    st.markdown(
        "<style>.block-container{max-width:1400px;padding-top:2.5rem}</style>",
        unsafe_allow_html=True,
    )
    result = intro()
    if result and result.get("entered"):
        ss.entered, ss.enter_anim = True, True
        st.rerun()
    _, mid, _ = st.columns([5, 1, 5])
    if mid.button("Skip", use_container_width=True):
        ss.entered, ss.enter_anim = True, True
        st.rerun()
    st.stop()

# Inside the app, use the whole screen: small side margins (3% of the width) instead of a
# 1240px column, up to 1920px on very wide monitors. Set after the intro so it keeps its size.
st.markdown(
    "<style>[data-testid='stMainBlockContainer'].block-container, [data-testid='stBottomBlockContainer'] {"
    " max-width: 1920px !important; padding-left: clamp(16px, 3vw, 56px) !important;"
    " padding-right: clamp(16px, 3vw, 56px) !important; }</style>",
    unsafe_allow_html=True,
)


# =============================================================================== helpers
def known_packets() -> list[Path]:
    out = []
    for base in (PACKETS, SAMPLES):
        if base.exists():
            out += [
                p
                for p in sorted(base.iterdir())
                if p.is_dir()
                and any(
                    f.suffix.lower() in SUPPORTED for f in p.rglob("*") if f.is_file()
                )
            ]
    return out


def save_uploads(files, folder: Path) -> tuple[list[str], list[str]]:
    """Save uploaded files into the packet folder. Never saves an answer key into a packet."""
    folder.mkdir(parents=True, exist_ok=True)
    saved, skipped = [], []
    for f in files or []:
        name = Path(f.name).name
        if re.search(r"answer[_ -]?key", name, re.I):
            skipped.append(f"{name} (answer keys never go into a packet)")
            continue
        data, dest = f.getvalue(), folder / name
        if dest.exists():
            if dest.read_bytes() == data:
                skipped.append(f"{name} (already in the packet)")
                continue
            stem, ext, n = dest.stem, dest.suffix, 2
            while dest.exists():
                dest = folder / f"{stem} ({n}){ext}"
                n += 1
        dest.write_bytes(data)
        saved.append(dest.name)
    return saved, skipped


def instructions_for(review=None) -> str:
    if PPAP:
        return PPAP_INSTRUCTIONS
    return ss.get("instructions_draft") or (
        review.story.instructions if review and review.story else ""
    )


def run_review_now(folder: Path, instructions: str) -> bool:
    """Runs the pipeline with a live progress bar and log. Returns True if it finished."""
    bar = st.progress(0.0, text="Starting the review…")
    state = {"frac": 0.0}

    with st.status("Reviewing the packet…", expanded=True) as box:

        def progress(msg: str) -> None:
            m, b = re.match(r"\[(\d+)/(\d+)\]", msg), re.match(
                r"\[batch (\d+)/(\d+)\]", msg
            )
            if b:
                state["frac"] = 0.6 + 0.38 * (int(b[1]) - 1) / max(1, int(b[2]))
            elif m:
                state["frac"] = 0.55 * int(m[1]) / max(1, int(m[2]))
            elif msg.startswith("Cross-checking"):
                state["frac"] = 0.57
            elif msg.startswith("Writing the review"):
                state["frac"] = 0.6
            bar.progress(min(state["frac"], 1.0), text=msg.strip()[:110])
            if not msg.startswith("    ") and "cached" not in msg:
                box.write(msg.strip())

        try:
            t0 = time.time()
            r = run_full_review(
                folder, s, instructions=instructions, on_progress=progress
            )
        except Exception as exc:  # noqa: BLE001 - show the reason, keep the app alive
            box.update(label="The review stopped", state="error", expanded=True)
            bar.empty()
            st.error(f"{type(exc).__name__}: {str(exc)[:1500]}")
            st.caption(
                "Check `python -m packetcheck doctor` in a terminal (model, key, connection)."
            )
            return False
        verdict = VERDICT_LABEL.get(r.story.verdict, r.story.verdict)
        box.update(
            label=f"Done in {time.time() - t0:.0f}s · {r.calls} model call(s) · {verdict}",
            state="complete",
            expanded=False,
        )
    bar.empty()
    return True


def cached_review(folder: Path):
    """load_review is free but re-reads files; reuse it until something on disk changes."""
    out = out_dir(s, folder)
    sig = tuple(
        sorted(
            (p.name, p.stat().st_size, p.stat().st_mtime_ns)
            for p in folder.rglob("*")
            if p.is_file()
        )
    )
    sig += tuple((p.name, p.stat().st_mtime_ns) for p in sorted(out.glob("*.json")))
    hit = ss.get("review_cache")
    if hit and hit[0] == (str(folder), sig):
        return hit[1]
    review = load_review(folder, s)
    ss.review_cache = ((str(folder), sig), review)
    return review


# =============================================================================== header
def header() -> None:
    left, right = st.columns([3, 2], vertical_alignment="center")
    with left:
        profile = "PPAP REVIEW" if PPAP else "OPEN REVIEW"
        st.html(
            f'<div class="pc-brand"><img src="{emblem_src("eye")}" alt=""><b>OSIRIS</b>'
            f'{pill(profile, "purple" if PPAP else "blue")}{pill(s.model)}</div>'
        )
    with right:
        if ss.packet:
            c1, c2 = st.columns(2)
            if c2.button("New packet", use_container_width=True):
                ss.packet, ss.view = "", "STORY"
                st.rerun()
            with c1.popover("Add documents", use_container_width=True):
                files = st.file_uploader(
                    "Drop more documents",
                    accept_multiple_files=True,
                    type=EXTS,
                    key=f"add_{ss.up_key}",
                )
                if st.button(
                    "Add and update the review",
                    type="primary",
                    disabled=not files,
                    use_container_width=True,
                ):
                    saved, skipped = save_uploads(files, Path(ss.packet))
                    ss.flash = (f"Added {len(saved)} file(s)." if saved else "") + (
                        f" Skipped: {'; '.join(skipped)}." if skipped else ""
                    )
                    ss.up_key += 1
                    ss.pending = {"folder": ss.packet}
                    st.rerun()


header()
st.html('<div class="pc-sep"></div>')
if MISSING:
    st.error(
        f"**This app was started with the wrong Python**, so it can't talk to the model "
        f"(chat and new reviews will fail). It is missing {', '.join(f'`{m}`' for m in MISSING)}.  \n"
        f"Running: `{sys.executable}` (Streamlit {st.__version__}).  \n"
        "Stop it (Ctrl+C) and start it from the project's environment:  \n"
        "Mac: `.venv/bin/streamlit run app.py`  ·  Windows: `.venv\\Scripts\\streamlit run app.py`"
    )
if ss.flash:
    st.toast(ss.flash)
    ss.flash = ""


# =============================================================================== start screen
def start_screen() -> None:
    left, right = st.columns([3, 2], gap="large")
    with left:
        card(
            head("Start a review")
            + '<div class="pc-sub">Drop the whole packet: '
            "PDF, Word, Excel, text. As many files as you have. "
            + (
                "PPAP Review: the packet is checked against PPAP requirements."
                if PPAP
                else "Tell it what you want in plain words, or leave the box empty."
            )
            + "</div>",
            strip=True,
            tone="blue",
        )
        files = st.file_uploader(
            "Documents",
            accept_multiple_files=True,
            type=EXTS,
            key=f"up_{ss.up_key}",
            label_visibility="collapsed",
        )
        name = st.text_input(
            "Packet name", value=f"packet-{datetime.now():%Y%m%d-%H%M}"
        )
        if not PPAP:
            ss.instructions_draft = st.text_area(
                "What do you want from this review?",
                value=ss.get("instructions_draft", ""),
                height=90,
                placeholder="e.g. Focus on whether the material change is fully validated.",
            )
        if st.button(
            "Review packet",
            type="primary",
            disabled=not files,
            use_container_width=True,
        ):
            folder = PACKETS / (re.sub(r"[^\w.-]+", "-", name).strip("-") or "packet")
            saved, skipped = save_uploads(files, folder)
            if skipped:
                ss.flash = "Skipped: " + "; ".join(skipped)
            ss.packet, ss.up_key, ss.view = str(folder), ss.up_key + 1, "STORY"
            ss.pending = {"folder": str(folder)} if saved or folder.exists() else None
            st.rerun()
    with right:
        card(
            head("Open a packet")
            + '<div class="pc-sub">Folders in <code>packets/</code> '
            "and <code>samples/</code>. Reviewed packets open instantly, with no model calls.</div>",
            strip=True,
            tone="purple",
        )
        for p in known_packets():
            done = (out_dir(s, p) / "story.json").exists()
            label = f"{p.name}  ·  {'reviewed' if done else 'not reviewed'}"
            if st.button(label, key=f"open_{p}", use_container_width=True):
                ss.packet, ss.view = str(p), "STORY"
                st.rerun()
        path = st.text_input(
            "Or a folder path", placeholder="C:\\Users\\me\\Documents\\PPAP-1234"
        )
        if st.button("Open folder", disabled=not path):
            p = Path(path.strip().strip('"')).expanduser()
            if p.is_dir():
                ss.packet, ss.view = str(p), "STORY"
                st.rerun()
            else:
                st.error(f"Not a folder: {p}")


if not ss.packet:
    start_screen()
    ss.enter_anim = False
    st.stop()


# =============================================================================== packet screen
folder = Path(ss.packet)
if ss.pending:
    ok = run_review_now(
        Path(ss.pending["folder"]), instructions_for(cached_review(folder))
    )
    ss.pending = None
    ss.pop("review_cache", None)
    if ok:
        st.rerun()
    st.stop()

review = cached_review(folder)
if review is None:
    files = [
        f.name
        for f in sorted(folder.rglob("*"))
        if f.is_file() and f.suffix.lower() in SUPPORTED
    ]
    card(
        head(folder.name)
        + f'<div class="pc-sub">{len(files)} document(s), '
        f'not reviewed yet with {esc(s.model)}.</div><div class="pc-sep"></div><div class="pc-files">'
        + "".join(f'<span class="pc-file">{esc(f)}</span>' for f in files[:40])
        + "</div>",
        strip=True,
        tone="blue",
    )
    if not PPAP:
        ss.instructions_draft = st.text_area(
            "What do you want from this review?",
            value=ss.get("instructions_draft", ""),
            height=90,
        )
    if st.button("Review packet", type="primary"):
        ss.pending = {"folder": str(folder)}
        st.rerun()
    st.stop()

story = review.story
summ = story_summary(story)
o = summ["open"]
pending_files = new_files(review)
unanswered = review.unanswered

# what the text highlighter knows: file names to chip, and each issue's colour + hover text
ctx = Context(
    files=[d.file_name for d in review.docs],
    issues={
        i.id: (
            issue_tone(i.severity, i.status),
            f"{i.id} · {i.severity} · {i.status.replace('_', ' ')} · {i.title}",
        )
        for i in story.issues
    },
)


# ---------------------------------------------------------------- verdict header
def count_tile(name: str, n: int, tone: str, caption: str) -> str:
    """One count tile; the little hatched bar shows its share of all issues."""
    share = 100 * n / max(1, len(story.issues))
    return (
        f'<div class="pc-kpi t-{tone}"><div class="lab"><span class="pc-ico"></span>{esc(name)}</div>'
        f'<div class="num">{n}</div><div class="cap">{esc(caption)}</div>'
        f'<div class="meter" title="{n} of {len(story.issues)} issues"><i class="hx" style="width:{share:.0f}%"></i></div></div>'
    )


tiles = [
    count_tile("critical", o["critical"], "red", "open"),
    count_tile("major", o["major"], "orange", "open"),
    count_tile("minor", o["minor"], "blue", "open"),
]
if summ["needs_human"]:
    tiles.append(count_tile("need a human", summ["needs_human"], "purple", "issues"))
tiles.append(count_tile("closed", summ["closed"], "green", "issues"))
hero = (
    f'<div class="pc-kpi hero t-{VERDICT_TONE.get(story.verdict, "orange")}">'
    f'<div class="lab"><span class="pc-ico"></span>{esc(folder.name)}</div>'
    f'<div class="big"><span>{esc(VERDICT_LABEL.get(story.verdict, story.verdict)).upper()}</span></div>'
    f'<div class="pc-sub">{len(story.reviewed_files)} documents reviewed · {esc(story.model)} · updated {esc(story.updated[:16].replace("T", " "))}</div></div>'
)
st.html(
    f'<div class="pc-kpis{" pc-enter" if ss.enter_anim else ""}" '
    f'style="grid-template-columns: minmax(0, 2.3fr) repeat({len(tiles)}, minmax(0, 1fr))">{hero}{"".join(tiles)}</div>'
    + (
        f'<div class="pc-callout t-orange"><span class="pc-ico"></span><div>{inline(story.verdict_note, ctx)}</div></div>'
        if story.verdict_note
        else ""
    )
    + '<div class="pc-foot">Decision support only: a person makes the approval decision.</div>'
)

if pending_files or unanswered:
    msg = []
    if pending_files:
        msg.append(
            f"{len(pending_files)} new document(s) not reviewed yet: {', '.join(pending_files[:4])}"
        )
    if unanswered:
        msg.append(
            f"{len(unanswered)} referenced document(s) missing; answer them in DOCUMENTS"
        )
    a, b = st.columns([4, 1], vertical_alignment="center")
    a.info(" · ".join(msg))
    if pending_files and b.button(
        "Update review", type="primary", use_container_width=True
    ):
        ss.pending = {"folder": str(folder)}
        st.rerun()

views = ["STORY", "ISSUES", "ASK", "DOCUMENTS"]
if ss.get("view") not in views:
    ss.view = "STORY"
st.segmented_control("View", views, key="view", label_visibility="collapsed")


# ---------------------------------------------------------------- STORY
def view_story() -> None:
    # The same story text as before, laid out like a chat answer: lead sentence + bullets,
    # with chips for issue ids, files, dates and values. One grid, so the cards line up.
    tone = VERDICT_TONE.get(story.verdict, "orange")
    reasoning = card_html(
        f'<div class="pc-ai"><div class="pc-avatar"><img src="{emblem_src("eye")}" alt=""></div><div class="body">'
        + head("Verdict reasoning")
        + structured(story.verdict_reasoning, ctx)
        + "</div></div>",
        strip=True,
        tone=tone,
    )
    sections = [
        ("What's going on", story.overview, "blue"),
        ("What part is changing", story.parts_changing, "purple"),
        ("What's driving the change", story.change_driver, "orange"),
        ("Does the change make sense?", story.change_makes_sense, "cyan"),
    ]
    quad = "".join(
        card_html(head(title) + structured(text, ctx), strip=True, tone=t)
        for title, text, t in sections
    )
    qs = story.questions_for_supplier
    items = "".join(
        f'<li><span class="pc-n">{n}</span><span>{inline(q, ctx)}</span></li>'
        for n, q in enumerate(qs, 1)
    ) or '<li><span class="pc-empty">-</span></li>'
    questions = card_html(
        head("Questions for the supplier", meta=f'<span class="pc-pill muted">{len(qs)}</span>')
        + f'<ol class="pc-qs">{items}</ol>',
        strip=True,
        tone="slate",
    )
    built = card_html(
        f'<details class="pc-det"><summary>How this review was built</summary>{timeline(story.batches, ctx)}</details>'
    )
    st.html(
        f'<div class="pc-story"><div class="pc-col">{reasoning}<div class="pc-quad">{quad}</div>{built}</div>'
        f'<div class="pc-col">{questions}</div></div>'
    )


# ---------------------------------------------------------------- ISSUES
def view_issues() -> None:
    c1, c2, c3 = st.columns(3)
    status = c1.pills(
        "Status",
        ["Open", "Needs a human", "Closed"],
        selection_mode="multi",
        default=["Open", "Needs a human"],
        key="f_status",
    )
    sev = c2.pills(
        "Severity",
        ["Critical", "Major", "Minor"],
        selection_mode="multi",
        default=["Critical", "Major", "Minor"],
        key="f_sev",
    )
    src = c3.pills(
        "Found by",
        ["Cross-check", "Model"],
        selection_mode="multi",
        default=["Cross-check", "Model"],
        key="f_src",
    )
    want_status = {
        {"Open": "open", "Needs a human": "needs_human", "Closed": "closed"}[x]
        for x in status or []
    }
    want_src = {{"Cross-check": "crosscheck", "Model": "review"}[x] for x in src or []}
    shown = [
        i
        for i in story.issues
        if i.status in want_status
        and i.severity.title() in (sev or [])
        and i.source in want_src
    ]
    shown.sort(key=lambda i: (i.status == "closed", SEV_ORDER.get(i.severity, 9), i.id))
    st.caption(f"{len(shown)} of {len(story.issues)} issues")
    for i in shown:
        ev = "".join(
            quote_html(
                e.file,
                e.location,
                e.quote,
                mark(i.quote_check) if i.source == "review" else mark("verified"),
            )
            for e in i.evidence[:4]
        )
        closed = (
            f'<div class="pc-block pc-callout t-green"><span class="pc-ico"></span>'
            f"<div><b>Closed by:</b> {inline(i.closed_by, ctx)}</div></div>"
            if i.closed_by
            else ""
        )
        found = "cross-check (code)" if i.source == "crosscheck" else "model review"
        status = i.status.replace("_", " ")
        left = (
            f'<div class="pc-block">{label("What is wrong")}{structured(i.what, ctx)}</div>'
            f'<div class="pc-block">{label("Why it matters")}{structured(i.why, ctx)}</div>{closed}'
        )
        right = f'<div class="pc-block">{label(f"Evidence · {len(i.evidence[:4])}")}{ev}</div>' if ev else ""
        card(
            f'<div class="pc-issue-head"><span class="id">{esc(i.id)}</span>'
            f'<span class="title">{inline(i.title, ctx)}</span><span class="tags">{sev_pill(i.severity)}'
            f'{pill(status, {"closed": "green", "needs_human": "purple"}.get(i.status, ""))}{pill(found)}</span></div>'
            f'<div class="pc-issue-grid{"" if right else " one"}"><div>{left}</div><div>{right}</div></div>'
            f'<div class="pc-issue-foot"><details class="pc-det"><summary>History</summary>{history(i.history, ctx)}</details></div>',
            tone=issue_tone(i.severity, i.status),
            cls="pc-issue",
        )


# ---------------------------------------------------------------- ASK
SOURCE_TONES = ["blue", "purple", "cyan", "orange", "green"]


def answer_html(t: dict) -> str:
    """A chat answer: the same words, as lead sentence + bullets, then its numbered sources."""
    cites = t.get("citations") or []
    sources = ""
    if cites:
        sources = (
            f'<div class="pc-sep"></div>{label(f"Sources · {len(cites)}")}<div class="pc-sources">'
            + "".join(
                quote_html(
                    c["file"],
                    c["location"],
                    c["quote"],
                    mark(c.get("check", "")),
                    num=str(k),
                    tone=SOURCE_TONES[(k - 1) % len(SOURCE_TONES)],
                )
                for k, c in enumerate(cites, 1)
            )
            + "</div>"
        )
    return f'<div class="pc-wrap t-blue"><div class="pc-answer">{structured(t["answer"], ctx)}{sources}</div></div>'


def view_ask() -> None:
    turns = load_chat(review.out)
    bar = (
        f'<div class="bar"><span class="pc-dot"></span><b>Osiris | Talk to the packet</b>'
        f"<span>{esc(folder.name)}</span></div>"
    )
    if not turns:
        st.html(
            f'<div class="pc-advisor">{bar}<div class="hello"><div class="pc-avatar t-blue">'
            f'<img src="{emblem_src("eye")}" alt=""></div><div><div class="greet">Talk to the packet</div>'
            '<div class="tag">Ask anything about these documents.</div></div></div>'
            '<div class="pc-sub">Answers come only from the packet and cite file, location and the exact quote; '
            "every quote is checked against the document.</div></div>"
        )
    else:
        st.html(f'<div class="pc-advisor compact">{bar}</div>')
    for t in turns:
        with st.chat_message("user"):
            st.markdown(t["question"])
        with st.chat_message("assistant", avatar=EYE_AVATAR):
            st.html(answer_html(t))
    pick = st.pills(
        "Try", SUGGESTIONS, key=f"sugg_{len(turns)}", label_visibility="collapsed"
    )
    q = st.chat_input("Ask about this packet…", key="chat_in") or pick
    if turns and st.button("Clear conversation"):
        save_chat(review.out, [])
        st.rerun()
    if q:
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant", avatar=EYE_AVATAR):
            with st.spinner("Reading the packet…"):
                try:
                    from packetcheck.llm import ModelClient

                    turn = ask(
                        q,
                        review.docs,
                        story,
                        ModelClient(s),
                        history=turns,
                        packet=folder.name,
                    )
                except Exception as exc:  # noqa: BLE001
                    st.error(f"{type(exc).__name__}: {str(exc)[:800]}")
                    return
        save_chat(review.out, turns + [turn])
        st.rerun()


# ---------------------------------------------------------------- DOCUMENTS
def view_documents() -> None:
    answers = dict(review.answers)
    if review.missing:
        card(
            head("Referenced but not in the packet")
            + '<div class="pc-sub">Add the file, '
            "or say why it is missing. Your answer is remembered and shown in the review.</div>",
            strip=True,
            tone="orange",
        )
    answer_word = {
        "provided": "added",
        "not_available": "not available",
        "not_needed": "not needed",
    }
    answer_tone = {"provided": "green", "not_available": "orange", "not_needed": "slate"}
    for n, m in enumerate(review.missing):
        a = answers.get(m.key)
        where = ", ".join(sorted({e.file for e in m.evidence}))
        sev = {"required": "critical", "enclosed": "major", "referenced": "minor"}[
            m.level
        ]
        top = (
            f"{sev_pill(sev)}{pill(m.level)}"
            f'<div style="font-weight:800;font-size:16.5px;margin:10px 0 4px">{inline(m.label, ctx)}</div>'
            f'<div class="pc-sub">cited in {inline(where, ctx)}</div>'
        )
        if a:
            card(
                top
                + f'<div class="pc-sep"></div>{pill(answer_word.get(a["status"], a["status"]), answer_tone.get(a["status"], "slate"))}'
                f'<span class="pc-sub">{esc(a.get("note", ""))}</span>',
                tone=SEVERITY_TONE[sev],
                cls="pc-issue",
            )
            if st.button("Change answer", key=f"undo_{n}"):
                answers.pop(m.key, None)
                save_answers(review.out, answers)
                ss.pending = {"folder": str(folder)}
                st.rerun()
            continue
        card(top, tone=SEVERITY_TONE[sev], cls="pc-issue")
        c1, c2, c3 = st.columns([3, 3, 2])
        up = c1.file_uploader("Add it", type=EXTS, key=f"req_up_{n}_{ss.up_key}")
        note = c2.text_input(
            "Or a note",
            key=f"req_note_{n}",
            placeholder="e.g. supplier says PQ runs in December",
        )
        stamp = datetime.now().isoformat(timespec="seconds")
        if up is not None and c1.button("Add file", key=f"req_add_{n}", type="primary"):
            saved, _ = save_uploads([up], folder)
            answers[m.key] = {
                "status": "provided",
                "file": saved[0] if saved else up.name,
                "note": "",
                "label": m.label,
                "answered": stamp,
            }
        elif c2.button("Don't have it", key=f"req_na_{n}"):
            answers[m.key] = {
                "status": "not_available",
                "note": note,
                "label": m.label,
                "answered": stamp,
            }
        elif c3.button("Not needed", key=f"req_nn_{n}"):
            answers[m.key] = {
                "status": "not_needed",
                "note": note,
                "label": m.label,
                "answered": stamp,
            }
        else:
            continue
        save_answers(review.out, answers)
        ss.up_key += 1
        ss.pending = {"folder": str(folder)}
        st.rerun()

    families = []
    for c in review.cards:
        tone, family, _ = doc_style(c.doc_type)
        if (family, tone) not in families:
            families.append((family, tone))
    legend = "".join(
        f'<span class="t-{tone}"><span class="pc-ico"></span>{esc(family)}</span>'
        for family, tone in families
    )
    card(
        head(f"Documents in the packet ({len(review.cards)})")
        + '<div class="pc-sub">One fact card per document. Quote checks: every fact must be found in its document.</div>'
        + f'<div class="pc-legend">{legend}</div>',
        strip=True,
    )
    tiles = []
    for c in review.cards:
        tone, _, letters = doc_style(c.doc_type)
        bad = c.check_counts().get("unverified", 0)
        check = (
            f'<span class="pc-check bad">{bad} QUOTE(S) NOT FOUND</span>'
            if bad
            else '<span class="pc-check ok">✓ all quotes checked</span>'
        )
        tiles.append(
            card_html(
                f'<div class="top"><div class="pc-badge">{letters}</div><div style="min-width:0">'
                f'<div class="name">{esc(c.file_name)}</div>'
                f'{pill(c.doc_type.replace("_", " "), tone)}{pill("rev " + (c.revision or "-"))}</div></div>'
                f'<div class="sum">{structured(c.summary, ctx)}</div>'
                f'<div class="foot"><span class="pc-stat">{len(c.facts)} facts</span>'
                f'<span class="pc-stat{" t-orange" if c.concerns else ""}">{len(c.concerns)} concerns</span>{check}</div>',
                strip=True,
                tone=tone,
                cls="pc-doc",
            )
        )
    st.html(f'<div class="pc-grid">{"".join(tiles)}</div>')


{
    "STORY": view_story,
    "ISSUES": view_issues,
    "ASK": view_ask,
    "DOCUMENTS": view_documents,
}[ss.view or "STORY"]()
ss.enter_anim = False
