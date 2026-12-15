"""Rough text-fit check for a .pptx: wraps each paragraph with real font metrics and compares the
needed height with the box height. Arial stands in for Roboto (slightly wider, so conservative)."""
import sys

from PIL import ImageFont
from pptx import Presentation
from pptx.util import Emu

SANS = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 100)
SANS_B = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 100)
MONO = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 100)


def width_pt(text, size, bold, mono):
    f = MONO if mono else (SANS_B if bold else SANS)
    return f.getlength(text) / 100 * size


def para_lines(p, avail_pt):
    runs = [(r.text, (r.font.size.pt if r.font.size else 18), bool(r.font.bold), (r.font.name or "").endswith("Mono"))
            for r in p.runs]
    if not runs or not "".join(t for t, *_ in runs).strip():
        size = runs[0][1] if runs else 14
        return 1, size
    size = max(s for _, s, _, _ in runs)
    # build word list with per-word style
    words = []
    for t, s, b, m in runs:
        for i, w in enumerate(t.split(" ")):
            words.append((w, s, b, m))
    lines, cur = 1, 0.0
    for w, s, b, m in words:
        ww = width_pt(w + " ", s, b, m)
        if width_pt(w, s, b, m) * 1.05 > avail_pt and w.strip():
            print(f"    !! word wider than its box: {w!r} ({width_pt(w, s, b, m):.0f}pt > {avail_pt:.0f}pt)")
        if cur + ww > avail_pt and cur > 0:
            lines += 1
            cur = ww
        else:
            cur += ww
    return lines, size


def check(path):
    prs = Presentation(path)
    bad = 0
    for n, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip():
                tf = sh.text_frame
                ml = (tf.margin_left or 0) + (tf.margin_right or 0)
                mt = (tf.margin_top or 0) + (tf.margin_bottom or 0)
                avail = Emu(sh.width - ml).pt
                need = 0.0
                for p in tf.paragraphs:
                    lines, size = para_lines(p, avail)
                    ls = p.line_spacing if isinstance(p.line_spacing, float) else 1.0
                    need += lines * size * 1.2 * ls + (p.space_after.pt if p.space_after else 0)
                have = Emu(sh.height - mt).pt
                if need > have * 1.04:
                    bad += 1
                    print(f"slide {n:2}: needs {need:5.0f}pt, box {have:5.0f}pt  | {tf.text[:70]!r}")
            if sh.has_table:
                tbl = sh.table
                total = 0
                for r in tbl.rows:
                    rowmax = Emu(r.height).pt
                    for ci, cell in enumerate(r.cells):
                        avail = Emu(tbl.columns[ci].width - Emu(int(0.16 * 914400))).pt
                        need = sum(para_lines(p, avail)[0] * para_lines(p, avail)[1] * 1.2 for p in cell.text_frame.paragraphs) + 6
                        rowmax = max(rowmax, need)
                    total += rowmax
                bottom = Emu(sh.top).inches + total / 72
                flag = "  <-- past 5.25in" if bottom > 5.25 else ""
                print(f"slide {n:2}: table ends at {bottom:.2f} in{flag}")
    print("overflow flags:", bad)


if __name__ == "__main__":
    check(sys.argv[1])
