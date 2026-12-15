"""
PacketCheck command line.

  python -m packetcheck doctor                 check Python, packages, settings and the model connection
  python -m packetcheck read  <packet folder>  extract every file page by page (no AI)
  python -m packetcheck cards <packet folder>  build a fact card per document (uses the model)
  python -m packetcheck crosscheck <folder>    compare facts across documents (no AI, free)
  python -m packetcheck requests <folder>      ask for documents that are referenced but missing
  python -m packetcheck review <folder>        full review: cards + cross-check + story + verdict
  python -m packetcheck score <folder>         compare stories to the answer key (no AI)
  python -m packetcheck ask <folder> "..."     ask a question about the packet (cited answer)

Outputs go to reviews/<packet folder name>/ (change with OUTPUT_DIR in .env).
"""

from __future__ import annotations

import argparse
import importlib
import platform
import sys
import time
from pathlib import Path

from pydantic import BaseModel

from .settings import Settings


def _out_dir(s: Settings, folder: Path) -> Path:
    d = s.output_dir / folder.resolve().name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _packet(folder: str) -> Path:
    p = Path(folder).expanduser()
    if not p.is_dir():
        sys.exit(f"Not a folder: {p}")
    return p


# ------------------------------------------------------------------------------ doctor
class _Ping(BaseModel):
    answer: str
    number: int


def cmd_doctor(args, s: Settings) -> int:
    ok = True
    print(
        f"Python {platform.python_version()} on {platform.system()} {platform.machine()}"
    )
    if sys.version_info < (3, 10):
        print("  !! Python 3.10 or newer is required")
        ok = False

    provider_pkg = {
        "ollama": "langchain_ollama",
        "gemini": "langchain_openai",
        "openai": "langchain_openai",
        "claude": "langchain_anthropic",
        "anthropic": "langchain_anthropic",
        "azure": "langchain_openai",
        "fake": None,
    }.get(s.provider)
    needed = ["pypdf", "docx", "openpyxl", "pydantic", "dotenv"] + (
        ["langchain_core", provider_pkg] if provider_pkg else []
    )
    for mod in needed:
        try:
            m = importlib.import_module(mod)
            print(f"  ok  {mod} {getattr(m, '__version__', '')}")
        except ImportError:
            print(f"  !!  {mod} is missing -> pip install -r requirements.txt")
            ok = False
    try:
        importlib.import_module("fitz")
        print("  ok  PyMuPDF (optional, better PDF text)")
    except ImportError:
        print("  --  PyMuPDF not installed (optional; pypdf is used instead)")

    print("\nSettings (.env):")
    for k, v in s.masked().items():
        print(f"  {k:16} {v}")
    if not ok:
        return 1

    print(f"\nTalking to the model ({s.provider}:{s.model}) ...")
    from .llm import ModelClient

    client = ModelClient(s)
    try:
        t0 = time.time()
        reply = client.text("You are a connection test.", "Reply with exactly: OK")
        print(f"  ok  plain reply in {time.time() - t0:.1f}s: {reply.strip()[:60]!r}")
        if s.provider != "fake":
            t0 = time.time()
            r = client.structured(
                _Ping,
                "You are a connection test.",
                "Return answer='ready' and number=42.",
            )
            print(
                f"  ok  structured reply in {time.time() - t0:.1f}s: {r.model_dump()} "
                f"(method: {client.method_used})"
            )
            if client.method_used != "json_schema":
                print(
                    f"      tip: put STRUCTURED_MODE={client.method_used} in .env to skip failed attempts"
                )
    except Exception as exc:  # noqa: BLE001
        print(f"  !!  model call failed:\n{exc}")
        return 1
    print("\nAll good. Next: python -m packetcheck read <packet folder>")
    return 0


# ------------------------------------------------------------------------------ read
def cmd_read(args, s: Settings) -> int:
    from .reader import read_packet

    folder = _packet(args.folder)
    out = _out_dir(s, folder)
    docs, inv = read_packet(folder, out)
    print(f"{folder.name}: {len(docs)} readable file(s)\n")
    print(f"{'File':48} {'Method':12} {'Units':>5} {'Chars':>8}")
    for d in docs:
        print(f"{d.rel_path[:48]:48} {d.method:12} {len(d.units):>5} {d.chars:>8}")
        for w in d.warnings:
            print(f"{'':4}note: {w}")
    for rel, reason in inv.skipped:
        print(f"skipped: {rel} ({reason})")
    for rel, orig in inv.duplicates:
        print(f"duplicate: {rel} is identical to {orig} (ignored)")
    if args.show:
        match = [d for d in docs if args.show.lower() in d.file_name.lower()]
        for d in match:
            print(f"\n===== {d.file_name} =====\n{d.as_prompt_text()}")
    print(f"\nExtracted text cached in {out / 'extracted'}")
    return 0


# ------------------------------------------------------------------------------ cards
def cmd_cards(args, s: Settings) -> int:
    from .cards import build_cards, cards_dir, model_slug, save_cards_report
    from .llm import ModelClient
    from .reader import read_packet

    folder = _packet(args.folder)
    out = _out_dir(s, folder)
    docs, _ = read_packet(folder, out)
    if args.only:
        docs = [d for d in docs if args.only.lower() in d.file_name.lower()]
        if not docs:
            sys.exit(f"No file name contains '{args.only}'")
    t0 = time.time()
    client = ModelClient(s)
    from .vision import transcribe_scanned_pages

    transcribe_scanned_pages(docs, folder, out, client, enabled=s.vision)
    cards = build_cards(docs, client, out, force=args.force, focus=args.focus or "")
    if args.only:  # keep the full-packet report complete: merge with other cached cards
        from .schemas import StoredCard

        cached = {
            c.sha256: c
            for c in (
                StoredCard.model_validate_json(p.read_text(encoding="utf-8"))
                for p in cards_dir(out, client).glob("*.json")
            )
        }
        cached.update({c.sha256: c for c in cards})
        all_docs, _ = read_packet(folder, out)
        cards = [cached[d.sha256] for d in all_docs if d.sha256 in cached]
    md = save_cards_report(cards, out, folder.name, model_slug(client))
    facts = sum(len(c.facts) for c in cards)
    unverified = sum(
        1 for c in cards for x in [*c.facts, *c.concerns] if x.check == "unverified"
    )
    concerns = sum(len(c.concerns) for c in cards)
    failed = [c.file_name for c in cards if c.doc_type == "failed"]
    print(
        f"\nDone in {time.time() - t0:.0f}s, {client.calls} model call(s). "
        f"{len(cards)} cards, {facts} facts, {concerns} concerns, {unverified} unverified quote(s)."
    )
    if failed:
        print(
            f"Failed: {', '.join(failed)}  (re-run the same command to retry just those)"
        )
    print(f"Open: {md}")
    _hint_missing(folder, out, cards, args.folder)
    return 1 if failed else 0


def _hint_missing(folder: Path, out: Path, cards, cmd_folder: str) -> None:
    """After reading documents: say if they point to documents that aren't in the folder."""
    from .crosscheck import build_context, find_missing, load_answers
    from .reader import read_packet

    docs, inv = read_packet(folder, out)
    answers = load_answers(out)
    names = [p.name for p in inv.files] + [r.rsplit("/", 1)[-1] for r, _ in inv.skipped]
    missing, _, _ = find_missing(build_context(cards, docs, names, answers))
    open_ = [m for m in missing if m.key not in answers]
    if open_:
        print(
            f"\n{len(open_)} referenced document(s) are not in the packet: "
            + "; ".join(m.label for m in open_[:3])
            + (" ..." if len(open_) > 3 else "")
        )
        print(
            f"Add them or say why they're missing:  python -m packetcheck requests {cmd_folder}"
        )


# ------------------------------------------------------------------------------ crosscheck
def _load_review(folder: Path, out: Path, cmd_folder: str):
    """Cached fact cards + extracted text + every file name in the folder. No model calls."""
    import json

    from .cards import recheck_quotes
    from .reader import read_packet
    from .schemas import StoredCard

    cards_file = out / "cards.json"
    if not cards_file.exists():
        sys.exit(
            f"No fact cards yet. Run first:  python -m packetcheck cards {cmd_folder}"
        )
    cards = [
        StoredCard.model_validate(c)
        for c in json.loads(cards_file.read_text(encoding="utf-8"))
    ]
    docs, inv = read_packet(folder, out)
    texts = {d.sha256: d for d in docs}
    for c in cards:  # free, and keeps quote statuses current with verify.py
        if c.sha256 in texts:
            recheck_quotes(c.facts, c.concerns, texts[c.sha256].units)
    names = [p.name for p in inv.files] + [r.rsplit("/", 1)[-1] for r, _ in inv.skipped]
    return cards, docs, names


def _write_crosscheck(out: Path, report) -> Path:
    from .crosscheck import crosscheck_markdown

    (out / "crosscheck.json").write_text(
        report.model_dump_json(indent=1), encoding="utf-8"
    )
    md = out / "crosscheck.md"
    md.write_text(crosscheck_markdown(report), encoding="utf-8")
    return md


def cmd_crosscheck(args, s: Settings) -> int:
    from .crosscheck import crosscheck_markdown, load_answers, run_crosscheck

    folder = _packet(args.folder)
    out = _out_dir(s, folder)
    cards, docs, names = _load_review(folder, out, args.folder)
    report = run_crosscheck(cards, docs, names, folder.name, load_answers(out))
    md = _write_crosscheck(out, report)

    print(
        f"Reference: {report.ref_document or '(none)'} | part {report.ref_part_number or '?'} "
        f"Rev {report.ref_revision or '?'} | material {report.ref_material or '?'}\n"
    )
    for f in report.findings:
        print(f"  {f.id} {f.severity.upper():8} {f.check:15} {f.what}")
    if not report.findings:
        print("  no cross-document findings")
    print()
    for c in report.checks:
        if c.status != "ran":
            print(f"  note: {c.check} {c.status}: {c.note}")
    if report.files_without_cards:
        print(
            f"  note: no fact card for {', '.join(report.files_without_cards)} (run cards)"
        )
    print(f"\n{len(report.findings)} finding(s). Open: {md}")
    return 0


# ------------------------------------------------------------------------------ review
def cmd_review(args, s: Settings) -> int:
    """The whole pipeline: cards (cached) -> cross-check -> missing documents -> story."""
    from .pipeline import run_full_review
    from .story import story_summary

    folder = _packet(args.folder)
    t0 = time.time()
    r = run_full_review(folder, s, instructions=args.instructions or "", focus=args.focus or "",
                        fresh=args.fresh, batch=args.batch, on_progress=print)
    if r.failed:
        print(f"  !! no card for {', '.join(r.failed)}; left out of the story. Re-run to retry.")
    sm = story_summary(r.story)
    o = sm["open"]
    print(f"\nVERDICT: {sm['verdict'].upper()}")
    if r.story.verdict_note:
        print(f"  {r.story.verdict_note}")
    print(f"Open issues: {o['critical']} critical, {o['major']} major, {o['minor']} minor; "
          f"{sm['needs_human']} need a human; {sm['closed']} closed.")
    print(f"Done in {time.time() - t0:.0f}s, {r.calls} model call(s). Open: {r.out / 'story.md'}")
    if r.unanswered:
        print(f"\n{len(r.unanswered)} referenced document(s) are missing and unanswered:  "
              f"python -m packetcheck requests {args.folder}")
    return 0


# ------------------------------------------------------------------------------ requests
def _clean_path(raw: str) -> Path:
    """Paths dragged into a terminal come quoted ('...') or with escaped spaces (\\ )."""
    raw = raw.strip().strip("'\"").replace("\\ ", " ")
    return Path(raw).expanduser()


def cmd_requests(args, s: Settings) -> int:
    import shutil
    from datetime import datetime

    from .crosscheck import (
        build_context,
        find_missing,
        first_per_place,
        load_answers,
        save_answers,
    )
    from .reader import SUPPORTED

    folder = _packet(args.folder)
    out = _out_dir(s, folder)
    cards, docs, names = _load_review(folder, out, args.folder)
    answers = load_answers(out)
    missing, checked, _ = find_missing(build_context(cards, docs, names, answers))
    if not missing:
        print(
            f"All {checked} referenced documents are in the packet. Nothing to request."
        )
        return 0

    status_text = {
        "open": "OPEN",
        "provided": "added",
        "not_available": "not available",
        "not_needed": "not needed",
    }
    print(f"{len(missing)} document(s) are referenced but not in {folder.name}:\n")
    for i, m in enumerate(missing, 1):
        a = answers.get(m.key, {})
        st = status_text[a.get("status", "open")]
        print(f"  R{i:02d} [{st}] {m.label}  ({m.level})")
        for e in first_per_place(m.evidence)[:4]:
            print(f'        referenced in {e.file}, {e.location}: "{e.quote[:70]}"')
        if a.get("note"):
            print(f"        note: {a['note']}")

    ask = [m for m in missing if args.all or m.key not in answers]
    interactive = sys.stdin.isatty() and not args.list
    if not ask or not interactive:
        if ask:
            print(f"\n{len(ask)} open. Run this command in a terminal to answer them.")
        return 0

    print(
        "\nFor each one: [a] add the file now  [n] don't have it  [x] not needed  [s] skip for now"
    )
    added = []
    for i, m in enumerate(missing, 1):
        if m not in ask:
            continue
        while True:
            choice = (
                input(f"\nR{i:02d} {m.label}\n  a / n / x / s > ").strip().lower()[:1]
            )
            if choice == "s":
                break
            if choice == "a":
                src = _clean_path(
                    input("  path to the file (you can drag it into this window): ")
                )
                if not src.is_file():
                    print(f"  not a file: {src}")
                    continue
                if src.suffix.lower() not in SUPPORTED:
                    print(
                        f"  can't read {src.suffix} files yet (supported: {', '.join(sorted(SUPPORTED))})"
                    )
                    continue
                dest = folder / src.name
                if dest.exists():
                    print(
                        f"  {dest.name} is already in the packet folder; not overwriting it"
                    )
                    continue
                shutil.copy2(src, dest)
                added.append(dest.name)
                answers[m.key] = {
                    "status": "provided",
                    "file": dest.name,
                    "note": "",
                    "label": m.label,
                }
                print(f"  copied into {folder.name}/")
            elif choice in ("n", "x"):
                note = input(
                    "  note (optional, e.g. 'supplier says PQ runs in December'): "
                ).strip()
                answers[m.key] = {
                    "status": "not_available" if choice == "n" else "not_needed",
                    "note": note,
                    "label": m.label,
                }
            else:
                print("  type a, n, x or s")
                continue
            answers[m.key]["answered"] = datetime.now().isoformat(timespec="seconds")
            save_answers(
                out, answers
            )  # saved after each answer, so Ctrl+C loses nothing
            break

    print(f"\nAnswers saved in {out / 'requests.json'}")
    if added:
        print(
            f"Added {len(added)} file(s). Next (only new files are read by the model):\n"
            f"  python -m packetcheck cards {args.folder}\n"
            f"  python -m packetcheck crosscheck {args.folder}"
        )
    else:
        print(f"Next:  python -m packetcheck crosscheck {args.folder}")
    return 0


# ------------------------------------------------------------------------------ ask
def cmd_ask(args, s: Settings) -> int:
    from .ask import ask
    from .llm import ModelClient
    from .pipeline import load_chat, out_dir, save_chat
    from .reader import read_packet
    from .story import load_story
    from .cards import model_slug

    folder = _packet(args.folder)
    out = out_dir(s, folder)
    client = ModelClient(s)
    docs, _ = read_packet(folder, out)
    story = load_story(out, model_slug(client))
    turns = load_chat(out)
    turn = ask(args.question, docs, story, client, history=turns, packet=folder.name)
    save_chat(out, turns + [turn])
    print(turn["answer"])
    mark = {"verified": "OK", "relocated": "OK (moved)", "approximate": "~", "unverified": "QUOTE NOT FOUND"}
    for c in turn["citations"]:
        print(f'  - {c["file"]}, {c["location"]}: "{c["quote"]}" [{mark.get(c["check"], c["check"])}]')
    if story is None:
        print("\n(note: no review story yet; run `review` for answers that know the issues)")
    return 0


# ------------------------------------------------------------------------------ score
def cmd_score(args, s: Settings) -> int:
    from .score import find_key, score_folder, score_markdown

    folder = _packet(args.folder)
    out = _out_dir(s, folder)
    try:
        key = find_key(folder, args.key)
    except (FileNotFoundError, ValueError) as exc:
        sys.exit(str(exc))
    report = score_folder(out, key, folder.name)
    if not report.scores:
        sys.exit(f"No stories to score yet. Run first:  python -m packetcheck review {args.folder}")
    (out / "score.json").write_text(report.model_dump_json(indent=1), encoding="utf-8")
    md = out / "score.md"
    md.write_text(score_markdown(report), encoding="utf-8")

    print(f"{'Model':34} {'Caught':>7} {'Severity':>9} {'Extra':>6}  Verdict")
    for sc in report.scores:
        v = sc.verdict.replace("_", " ").upper()
        print(f"{sc.model:34} {sc.caught:>4}/{sc.total:<2} {sc.severity_right:>6}/{sc.caught:<2} "
              f"{len(sc.extras):>6}  {v} {'(right)' if sc.verdict_right else '(WRONG)'}")
        missed = [e.id for e in sc.errors if e.status != "caught"]
        if missed:
            print(f"{'':34} missed: {', '.join(missed)}")
    print(f"\nOpen: {md}  (lists every match and every 'extra — review' issue)")
    return 0


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")  # Windows consoles + symbols like ±
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(
        prog="python -m packetcheck",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check setup and model connection")
    r = sub.add_parser("read", help="extract text from every file (no AI)")
    r.add_argument("folder")
    r.add_argument(
        "--show", help="print the extracted text of files whose name contains this"
    )
    c = sub.add_parser("cards", help="build fact cards with the model")
    c.add_argument("folder")
    c.add_argument("--only", help="only files whose name contains this text")
    c.add_argument("--force", action="store_true", help="ignore cached cards")
    c.add_argument(
        "--focus",
        help="extra reviewer instruction, e.g. 'pay attention to calibration dates'",
    )
    x = sub.add_parser(
        "crosscheck", help="compare facts across documents (no AI, free)"
    )
    x.add_argument("folder")
    q = sub.add_parser(
        "requests", help="ask for documents that are referenced but missing"
    )
    q.add_argument("folder")
    q.add_argument("--list", action="store_true", help="only list them, don't ask")
    q.add_argument(
        "--all", action="store_true", help="ask again about ones already answered"
    )
    v = sub.add_parser(
        "review", help="full review: cards, cross-check, story and verdict"
    )
    v.add_argument("folder")
    v.add_argument(
        "--batch", type=int, default=4, help="documents per model call (default 4)"
    )
    v.add_argument(
        "--fresh", action="store_true", help="start a new story instead of continuing"
    )
    v.add_argument(
        "--instructions", help="what you want from this review (Open Review)"
    )
    v.add_argument(
        "--focus", help="extra instruction for reading each document (fact cards)"
    )
    k = sub.add_parser("score", help="compare review stories to the answer key (no AI)")
    k.add_argument("folder")
    k.add_argument("--key", help="answer key JSON (default: answer_key_<packet>.json next to the packet folder, else answer_key.json)")
    a = sub.add_parser("ask", help="ask a question about the packet (answer with citations)")
    a.add_argument("folder")
    a.add_argument("question")
    args = ap.parse_args(argv)
    s = Settings.load()
    return {
        "doctor": cmd_doctor,
        "read": cmd_read,
        "cards": cmd_cards,
        "crosscheck": cmd_crosscheck,
        "requests": cmd_requests,
        "review": cmd_review,
        "score": cmd_score,
        "ask": cmd_ask,
    }[args.cmd](args, s)


if __name__ == "__main__":
    sys.exit(main())
