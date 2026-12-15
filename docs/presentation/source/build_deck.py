"""Builds the PacketCheck final presentation (.pptx), styled after Frantz's example deck:
white slides, bold navy titles top-left, rounded light-grey panels with bold underlined headings,
Google chart colours. Colour meaning is fixed across the deck:
  blue = AI step, green = code step, yellow = a person, red = a problem."""
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "PacketCheck_Final_Presentation.pptx"

FONT, MONO = "Roboto", "Roboto Mono"
NAVY, INK, INK2, MUTED = "0B3A5B", "202124", "3C4043", "5F6368"
PANEL, LINE = "F1F3F4", "DADCE0"
BLUE, GREEN, YELLOW, RED = "4285F4", "34A853", "FBBC04", "EA4335"
BLUE_T, GREEN_T, YELLOW_T, RED_T = "E8F0FE", "E6F4EA", "FEF7E0", "FCE8E6"
GREEN_D, AMBER_D, RED_D, BLUE_D = "137333", "B06000", "C5221F", "1967D2"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(10), Inches(5.625)
BLANK = prs.slide_layouts[6]
SLIDE_NO = [0]


def rgb(h):
    return RGBColor.from_string(h)


def _strip_style(shape):
    """Drop the theme style python-pptx adds to autoshapes (default shadow / white text)."""
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)


def para(tf, first, runs, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT, font=FONT,
         bullet=False, space_after=0, line=None, italic=False):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    if space_after:
        p.space_after = Pt(space_after)
    if line:
        p.line_spacing = line
    if bullet:
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(Emu(Inches(0.22))))
        pPr.set("indent", str(-Emu(Inches(0.2))))
        bu = etree.SubElement(pPr, qn("a:buFont"))
        bu.set("typeface", "Arial")
        ch = etree.SubElement(pPr, qn("a:buChar"))
        ch.set("char", "•")
    if isinstance(runs, str):
        runs = [(runs, {})]
    for text, o in runs:
        r = p.add_run()
        r.text = text
        f = r.font
        f.name = o.get("font", font)
        f.size = Pt(o.get("size", size))
        f.bold = o.get("bold", bold)
        f.italic = o.get("italic", italic)
        f.underline = o.get("underline", False)
        f.color.rgb = rgb(o.get("color", color))
    return p


def text(slide, x, y, w, h, paras, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT,
         font=FONT, anchor=MSO_ANCHOR.TOP, margin=0.0, space_after=0, line=None):
    """paras: str, or list of str / (runs, opts) / dict(runs=..., **opts)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, pr in enumerate(paras):
        o = dict(size=size, color=color, bold=bold, align=align, font=font,
                 space_after=space_after, line=line)
        if isinstance(pr, dict):
            pr = dict(pr)
            runs = pr.pop("runs")
            o.update(pr)
        else:
            runs = pr
        para(tf, i == 0, runs, **o)
    return tb


def box(slide, x, y, w, h, fill=PANEL, line=None, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
        line_w=1.25):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _strip_style(s)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
    else:
        s.line.fill.background()
    return s


def boxtext(slide, x, y, w, h, paras, fill=PANEL, line=None, radius=0.08, inset=0.14,
            anchor=MSO_ANCHOR.TOP, **kw):
    box(slide, x, y, w, h, fill=fill, line=line, radius=radius)
    return text(slide, x + inset, y + inset * 0.8, w - 2 * inset, h - 1.6 * inset, paras,
                anchor=anchor, **kw)


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=2.0):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def circle_num(slide, x, y, d, label, fill=NAVY, color="FFFFFF", size=13):
    s = box(slide, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    tf = s.text_frame
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", 0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para(tf, True, label, size=size, color=color, bold=True, align=PP_ALIGN.CENTER)
    return s


def pill(slide, x, y, w, h, label, fill, color="FFFFFF", size=11):
    s = box(slide, x, y, w, h, fill=fill, radius=0.5)
    tf = s.text_frame
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", 0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para(tf, True, label, size=size, color=color, bold=True, align=PP_ALIGN.CENTER)
    return s


def new_slide(title, takeaway=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    SLIDE_NO[0] += 1
    if title:
        text(s, 0.5, 0.3, 9.0, 0.62, title, size=30, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    if takeaway:
        text(s, 0.5, 0.9, 9.0, 0.42, takeaway, size=15, color=INK2)
    if SLIDE_NO[0] > 1:
        text(s, 9.0, 5.22, 0.5, 0.25, str(SLIDE_NO[0]), size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = notes.strip()
    return s


def table(slide, x, y, col_w, rows, size=13, row_h=0.36, status_col=None, bold_first=True):
    nrows, ncols = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(sum(col_w)), Inches(row_h * nrows))
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "1")
    tblPr.set("bandRow", "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is None:
        sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
    sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid
    for i, w in enumerate(col_w):
        tbl.columns[i].width = Inches(w)
    for r in range(nrows):
        tbl.rows[r].height = Inches(row_h)
        for c in range(ncols):
            cell = tbl.cell(r, c)
            cell.fill.background()
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            val = rows[r][c]
            opts = {}
            if isinstance(val, tuple):
                val, opts = val
            tf = cell.text_frame
            tf.word_wrap = True
            is_head = r == 0
            para(tf, True, val, size=size, color=opts.get("color", NAVY if is_head else INK),
                 bold=opts.get("bold", is_head or (bold_first and c == 0)))
            tcPr = cell._tc.get_or_add_tcPr()
            lnB = etree.SubElement(tcPr, qn("a:lnB"))
            lnB.set("w", str(Pt(1.5 if is_head else 0.75)))
            sf = etree.SubElement(lnB, qn("a:solidFill"))
            clr = etree.SubElement(sf, qn("a:srgbClr"))
            clr.set("val", NAVY if is_head else LINE)
    return gf


# ======================================================================================== slides
# 1 ------------------------------------------------------------------------------------ title
s = new_slide(None, notes="""
Hi everyone. I'm Frantz Calixte, a quality engineer at a medical-device company. My project is PacketCheck.

In one sentence: PacketCheck reads a whole supplier submission packet (PDFs, Word and Excel files), checks it, and tells me whether it is ready for approval. For every problem it says what is wrong, where it is (file, page and the exact quote), and why it matters.

It is decision support. It never approves anything; I do.

The eye on the right is my own drawing. It's the logo of the app's interface, which I called Osiris.

Timing plan (30 min): problem and old process 4 min, how it works and the code 10 min, live demo 6 min, accuracy and failure modes 5 min, lessons and roadmap 5 min. Then 15 min of questions.
""")
text(s, 0.6, 1.35, 5.4, 0.95, "PacketCheck", size=54, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 2.35, 5.3, 0.85, "AI decision support for reviewing supplier quality packets",
     size=20, color=INK2)
text(s, 0.6, 3.45, 5.3, 0.4, "Frantz Calixte", size=16, bold=True, color=INK)
text(s, 0.6, 3.82, 5.3, 0.6, ["AIML 6002 · Engineering AI-Enabled Systems", "Fall 2026"],
     size=14, color=MUTED)
box(s, 6.25, 1.15, 3.25, 3.3, fill=PANEL, radius=0.12)
s.shapes.add_picture(str(HERE / "eye.png"), Inches(6.5), Inches(1.93), width=Inches(2.75))

# 2 ------------------------------------------------------------------------------------ problem
s = new_slide("The Problem", "One supplier packet is up to 300 documents, and one wrong value can hide in any of them",
              notes="""
What a packet is: when a supplier changes a part (new material, new machine, new process), they send a submission packet: PPAP, change package or validation package. It holds the drawing, control plan, PFMEA, measurement results, capability studies, material certificates, IQ/OQ/PQ reports and more.

Before I approve it, I have to check that everything agrees: same part number, same revision, same tolerances, measurements inside the limits, equipment calibrated when it was used, every promised document present.

The third box is a real kind of error: a control plan with part number 7741-0251 instead of 7741-0215. Two digits swapped, and the control plan now describes a different part. It's easy to miss on page 40 of a long packet.

Today this is done by hand. For a big packet it takes hours, and it depends on how tired the reviewer is.

If asked "is this real data?": no. Everything I show today is synthetic, built to look like a real packet. Real work documents never touch my home computer.
""")
stats = [("Up to 300", "documents in one packet:\ndrawing, control plan, PFMEA, test reports"),
         ("3 formats", "PDF, Word and Excel,\neach laid out differently"),
         ("1 digit", "7741-0251 instead of 7741-0215:\nthe control plan now describes another part")]
for i, (big, small) in enumerate(stats):
    x = 0.5 + i * 3.08
    box(s, x, 1.55, 2.84, 2.55, radius=0.12)
    text(s, x + 0.15, 1.8, 2.54, 0.8, big, size=34, bold=True, color=RED_D if i == 2 else NAVY,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.15, 2.7, 2.54, 1.2, small.split("\n"), size=14, color=INK2, align=PP_ALIGN.CENTER)
text(s, 0.5, 4.35, 9.0, 0.75,
     [[("Today: ", {"bold": True, "color": NAVY}),
       ("a quality engineer reads every page by hand before approving or rejecting the change.", {})]],
     size=16, color=INK)

# 3 ------------------------------------------------------------------------------------ old process
s = new_slide("My Old Process", "I fed a chatbot 3 documents at a time and had it keep a running story file",
              notes="""
Before this project I already used AI, but by hand. I gave a chatbot 3 documents at a time and asked it to keep a "story file" with the sections on the left. After each batch it updated the story and the issue list, opening new issues and closing old ones when a later document answered them.

The idea worked, so PacketCheck keeps the exact same story shape. The app's STORY view uses these same sections.

What did not scale, on the right:
1. For a 300-file packet that's about 100 rounds of copy and paste.
2. The chatbot quoted documents, but nothing proved the quotes were real. A model can make up a quote that sounds right.
3. The chatbot was also doing the comparisons (does this tolerance match that one?), so the results could change from run to run. For a quality decision that isn't acceptable.

Those three problems are exactly what the design fixes: read everything automatically, check every quote in code, and do every comparison in code.
""")
box(s, 0.5, 1.5, 4.3, 3.6, radius=0.12)
text(s, 0.65, 1.62, 4.0, 0.4, [[("The story file", {"underline": True})]], size=17, bold=True,
     align=PP_ALIGN.CENTER)
story_lines = ["What's going on", "What part is changing", "What's driving the change",
               "Does the change make sense?", "Issues list: open → closed", "Can it be approved yet?"]
text(s, 0.75, 2.12, 3.8, 2.9, story_lines, size=16, color=INK, align=PP_ALIGN.CENTER, space_after=6)
text(s, 5.15, 1.5, 4.35, 0.4, "Why it didn't scale", size=17, bold=True, color=NAVY)
probs = [("3 files at a time", "about 100 rounds of copy and paste for a 300-file packet"),
         ("No proof the quotes were real", "a model can make up a quote that sounds right"),
         ("The chatbot did the comparisons", "so the result could change from run to run")]
for i, (head, body) in enumerate(probs):
    y = 2.05 + i * 1.0
    circle_num(s, 5.15, y + 0.04, 0.42, str(i + 1), fill=RED)
    text(s, 5.75, y, 3.75, 0.9, [[(head, {"bold": True})], body], size=15, color=INK)

# 4 ------------------------------------------------------------------------------------ what it does
s = new_slide("What PacketCheck Does", "Drop in the whole packet; get a verdict and, for every issue, what, where and why",
              notes="""
Left: the input is just a folder. This is PKT-3306-A, a machined bracket packet with 15 files. You can drop in any number of files.

Right: the output. First a verdict: Ready, Ready with minor fixes, or Not ready. Then a list of issues.

The example is a real issue PacketCheck found in PKT-3306-A (planted error F08). The QA approval on the OQ report is dated October 12, but the OQ runs happened October 14 and 15. Someone approved the results before they existed.

Each issue carries:
- WHAT is wrong, with the actual values
- WHERE: file, page and the exact quote, and the green check means code found that quote in the file
- WHY it matters for approval

That's the format I used to write by hand, and it's what my manager wants to see.
""")
box(s, 0.5, 1.5, 3.0, 3.6, radius=0.12)
text(s, 0.65, 1.6, 2.7, 0.4, [[("In: the whole packet", {"underline": True})]], size=16, bold=True,
     align=PP_ALIGN.CENTER)
files = ["01_Cover_Letter.docx", "02_PSW_3306-1180.pdf", "03_PPAP_Checklist.xlsx", "04_Drawing_RevC.pdf",
         "07_Control_Plan.xlsx", "08_MSA_GRR_BG-11.pdf", "14_OQ_Report.pdf", "15_Calibration.pdf"]
text(s, 0.7, 2.08, 2.6, 2.6, files + ["… 15 files in all"], size=12, font=MONO, color=INK2, space_after=3)
arrow(s, 3.62, 3.3, 4.13, 3.3, color=NAVY, width=2.5)
pill(s, 4.3, 1.5, 1.6, 0.42, "NOT READY", fill=RED, size=13)
text(s, 6.05, 1.5, 3.45, 0.42, "2 critical · 12 major · 5 minor open", size=14, color=INK2,
     anchor=MSO_ANCHOR.MIDDLE)
box(s, 4.3, 2.1, 5.2, 3.0, fill="FFFFFF", line=LINE, radius=0.08)
text(s, 4.5, 2.2, 4.9, 0.4, [[("I14 · MAJOR   ", {"color": AMBER_D}), ("OQ approved before it ran", {})]],
     size=15, bold=True, color=INK)
rows4 = [("WHAT", "QA approval is dated 2026-10-12; the OQ runs were on 10-14 and 10-15."),
         ("WHERE", "14_OQ_Report_OQR-3306-02.pdf, page 2:\n\"R. Haddad R. Haddad 2026-10-12\"  ✓ quote checked"),
         ("WHY", "The approval came before the data and the review existed.")]
y = 2.68
for lab, body in rows4:
    text(s, 4.5, y, 0.85, 0.3, lab, size=12, bold=True, color=NAVY)
    lines = body.split("\n")
    text(s, 5.35, y - 0.02, 4.0, 0.75, lines, size=13, color=INK)
    y += 0.78

# 5 ------------------------------------------------------------------------------------ architecture
s = new_slide("How It Works", "AI reads and explains, code checks and compares, and a person decides",
              notes="""
This is the whole pipeline, left to right. The colour tells you who does each step.

1. Read (code, reader.py): every PDF, Word and Excel file becomes plain text cut into labeled pieces: "page 2", "sheet Control Plan, row 6", "section: Summary of change". Every file gets a SHA-256 fingerprint, so a file that hasn't changed is never read or paid for twice.
2. Fact cards (AI, cards.py): the model reads one document and fills in a fact card: part numbers, revisions, tolerances, measurements, dates, signatures, each with its location and an exact quote.
3. Quote check (code, verify.py): code looks up every quote in the original text. If it isn't there, it's flagged.
4. Cross-check (code, crosscheck.py): ten rules in plain Python compare the documents with each other: part numbers, revisions, tolerances, calibration dates and so on. The AI does not do the comparing.
5. Story and verdict (AI, story.py): the model reads the cards in batches of 4 and writes the running story, the same shape as my old story file. Code then guards the verdict: if any critical or major issue is still open, it can't say Ready.
6. A person decides.

Data lineage: every finding traces back to file, then page or row, then exact quote.

Below the line: "Ask the packet" is the RAG chat, and score.py is my accuracy test.
""")
steps = [("Read", "reader.py", "files → labeled text", GREEN),
         ("Fact cards", "cards.py", "one card per document", BLUE),
         ("Quote check", "verify.py", "is each quote in the file?", GREEN),
         ("Cross-check", "crosscheck.py", "10 rules compare documents", GREEN),
         ("Story + verdict", "story.py", "cards in batches of 4", BLUE),
         ("Decision", "reviewer", "approve or not", YELLOW)]
bw, gap = 1.3, 0.24
for i, (name, mod, desc, col) in enumerate(steps):
    x = 0.5 + i * (bw + gap)
    dark = col == YELLOW
    fg = INK if dark else "FFFFFF"
    box(s, x, 1.6, bw, 2.0, fill=col, radius=0.1)
    text(s, x + 0.03, 1.7, bw - 0.06, 0.62, name, size=13, bold=True, color=fg, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.03, 2.35, bw - 0.06, 0.3, mod, size=10, font=MONO, color=fg, align=PP_ALIGN.CENTER)
    text(s, x + 0.08, 2.72, bw - 0.16, 0.8, desc, size=13, color=fg, align=PP_ALIGN.CENTER)
    if i < len(steps) - 1:
        arrow(s, x + bw + 0.02, 2.6, x + bw + gap - 0.02, 2.6, color=MUTED, width=2)
legend = [("AI: reads and explains", BLUE, "FFFFFF"), ("Code: checks and compares", GREEN, "FFFFFF"),
          ("Person: decides", YELLOW, INK)]
for i, (lab, col, fg) in enumerate(legend):
    pill(s, 0.5 + i * 3.08, 3.85, 2.84, 0.38, lab, fill=col, color=fg, size=13)
text(s, 0.5, 4.45, 9.0, 0.7,
     [[("Every finding traces back: ", {"bold": True, "color": NAVY}), ("file → page or row → exact quote.", {})],
      [("Also: ", {"bold": True, "color": NAVY}),
       ("Ask the packet (ask.py, RAG chat) · score.py grades the story against a hidden answer key.", {})]],
     size=14, color=INK, space_after=4)

# 6 ------------------------------------------------------------------------------------ components
s = new_slide("The Code, Module by Module", "Twelve modules with one job each; I have rebuilt the first four by hand",
              notes="""
This is the code, one card per module. Green tag = plain code, blue tag = calls the AI, grey = the app.

To make sure I understand the code and don't just own it, I'm rebuilding PacketCheck myself, one file per lesson, typed by hand with tests. Four are done (the cards with the check mark):
- reader.py, Lesson 1: turns files into labeled text. My version gives identical output to the real one on all 13 sample files.
- verify.py, Lesson 2: the quote check. Same answer as the real one on 9,969 test cases.
- settings.py, Lesson 3: reads the model, key and limits from .env, so the key never sits in the code.
- schemas.py, Lesson 4: the Pydantic shapes the AI must fill.

Next is Lesson 5, llm.py (the LangChain connection). The route goes to 13 lessons, ending with agent tools.

Numbers: about 5,300 lines of Python and 29 automated tests. The tests run offline with a fake model (fake.py) that deliberately makes mistakes, like inventing a quote, to prove the safety checks catch them.

If asked about a module, the one-line job is on the card. Be ready to open the file.
""")
mods = [("reader.py", "Files → labeled text", "CODE", 1), ("verify.py", "Is each quote really in the file?", "CODE", 2),
        ("settings.py", "Model and API key from .env", "CODE", 3), ("schemas.py", "Pydantic shapes the AI must fill", "CODE", 4),
        ("llm.py", "One client for 6 model providers", "CODE", 0), ("prompts.py", "All prompt text, versioned", "AI", 0),
        ("cards.py", "One fact card per document", "AI", 0), ("crosscheck.py", "10 rules compare documents", "CODE", 0),
        ("story.py", "Running story, issues, verdict", "AI", 0), ("score.py", "Grades results vs. answer key", "CODE", 0),
        ("ask.py", "Talk to the packet (RAG)", "AI", 0), ("app.py", "Streamlit app in the browser", "UI", 0)]
cw, ch = 2.1, 1.08
for i, (name, job, tag, lesson) in enumerate(mods):
    r, c = divmod(i, 4)
    x, y = 0.5 + c * (cw + 0.2), 1.5 + r * (ch + 0.14)
    box(s, x, y, cw, ch, fill=GREEN_T if lesson else PANEL, radius=0.1)
    text(s, x + 0.12, y + 0.08, 1.45, 0.3, name, size=12, bold=True, font=MONO, color=NAVY)
    tcol = {"CODE": GREEN, "AI": BLUE, "UI": MUTED}[tag]
    pill(s, x + cw - 0.5, y + 0.1, 0.42, 0.24, tag, fill=tcol, size=9)
    text(s, x + 0.12, y + 0.36, cw - 0.24, 0.44, job, size=13, color=INK)
    if lesson:
        text(s, x + 0.12, y + 0.84, cw - 0.24, 0.2, f"✓ Rebuilt: Lesson {lesson}", size=11,
             bold=True, color=GREEN_D)
text(s, 0.5, 5.15, 8.3, 0.3, "About 5,300 lines of Python · 29 automated tests, run offline with a fake model",
     size=12, color=MUTED)

# 7 ------------------------------------------------------------------------------------ code: reader
s = new_slide("Code Example: Reading a Packet", "Every piece of text keeps a label, so every finding can say exactly where",
              notes="""
This is from reader.py, the file I rebuilt in Lesson 1 (shortened a little to fit the slide; the lesson version uses keyword arguments and a longer warning message).

Walk through the code:
- enumerate(..., start=1) gives each page its number, so each piece of text gets a label like "page 2".
- If a page has almost no text, it's probably a scanned image. Instead of silently returning nothing, it adds a warning: "OCR is not supported yet". Scanned documents are on the roadmap.
- READERS is a dictionary whose values are functions: look up ".pdf" and you get read_pdf. That's the adapter pattern from class: one interface, many file types. A new file type means one new reader and one new line here.

On the right is what it produces. Excel rows keep their row number (R2), and that is how a finding can say "sheet Control Plan, row 2". Row 2 here holds planted error E01: 7741-0251 instead of 7741-0215.

The SHA-256 fingerprint: the same bytes always give the same 64-character fingerprint. PacketCheck uses it to spot duplicate files and to know which files are new. When a supplier adds 2 files, only those 2 are read and paid for. That's the data pipeline: incremental, not a one-shot download.
""")
code7 = ['def read_pdf(path):', '    """PDF: one labeled unit per page."""', '    units, warnings = [], []',
         '    pages = PdfReader(path).pages', '    for number, page in enumerate(pages, start=1):',
         '        text = (page.extract_text() or "").strip()', '        if len(text) < 20:  # scanned image?',
         '            warnings.append(f"page {number}: no text")', '        units.append(Unit(f"page {number}", text))',
         '    return units, warnings', '', '# one reader per file type (adapter pattern)',
         'READERS = {".pdf": read_pdf, ".docx": read_docx,', '           ".xlsx": read_xlsx, ".txt": read_text}']
box(s, 0.5, 1.5, 5.55, 3.6, radius=0.05)
text(s, 0.65, 1.6, 5.3, 3.4, code7, size=11, font=MONO, color=INK, line=1.05)
box(s, 6.3, 1.5, 3.2, 1.82, fill="FFFFFF", line=LINE, radius=0.06)
text(s, 6.42, 1.56, 3.0, 0.3, "What it produces", size=13, bold=True, color=NAVY)
text(s, 6.42, 1.9, 3.0, 1.4, ["[page 2]", "Approved by (Quality Assurance)", "", "[sheet Control Plan]",
                               "R2: Part Number | 7741-0251 | Rev | D"], size=11, font=MONO, color=INK2)
text(s, 6.3, 3.5, 3.2, 1.65,
     [{"runs": "Labels: page, sheet + row, Word heading", "bullet": True},
      {"runs": "SHA-256 fingerprint: unchanged files are never re-read", "bullet": True},
      {"runs": "Scanned page → a warning, not silence", "bullet": True}], size=13, color=INK, space_after=5)

# 8 ------------------------------------------------------------------------------------ prompt
s = new_slide("Prompt Framework", "The fact-card prompt sets a role, hard rules, labeled input and an output shape",
              notes="""
All prompts live in one file, prompts.py, so wording can change without touching code. This is the fact-card prompt, in four parts:

ROLE: a meticulous quality-engineering document reviewer. It sets the level of care and the vocabulary.

RULES: use only the text provided; never invent values, signatures or dates; every quote copied character for character, under 20 words. The quote rule is what makes the quote check possible.

INPUT: the document goes between clear delimiters, with the bracketed labels from the reader. The model must start every location with one of those labels, so "page 2" means the same thing to the model and to my code.

OUTPUT: we don't ask for free text. We send the FactCard schema (Pydantic) with the request, and the field descriptions in the schema are instructions too.

Honest detail if asked: the templates use Python str.format with placeholders like {file_name} and {text}, not LangChain's PromptTemplate class. Same idea, simpler.

PROMPT_VERSION: when I change a prompt, I bump the version. Cached cards made with the old prompt rebuild automatically. Then I re-run score.py to see whether the change helped: caught, missed and severity before and after.
""")
bands = [("ROLE", "\"You are a meticulous quality-engineering document reviewer.\"", FONT),
         ("RULES", "\"Use ONLY the text provided. Never invent values, signatures, dates or results.\" "
                   "Quotes copied character for character, under 20 words.", FONT),
         ("INPUT", ["--- DOCUMENT TEXT ---  [page 2] …", "[sheet Control Plan] R2: …  --- END ---"], MONO),
         ("OUTPUT", "A FactCard: facts and concerns, each with a location and an exact quote "
                    "(Pydantic schema sent with the call)", FONT)]
for i, (lab, body, fnt) in enumerate(bands):
    y = 1.5 + i * 0.9
    box(s, 0.5, y, 6.5, 0.78, radius=0.12)
    pill(s, 0.65, y + 0.2, 1.05, 0.38, lab, fill=NAVY, size=12)
    text(s, 1.9, y + 0.05, 4.95, 0.68, body, size=12 if fnt == MONO else 13, font=fnt, color=INK,
         anchor=MSO_ANCHOR.MIDDLE)
box(s, 7.25, 1.5, 2.25, 3.48, radius=0.12)
text(s, 7.37, 1.62, 2.0, 0.35, [[("Versioned", {"underline": True})]], size=15, bold=True, align=PP_ALIGN.CENTER)
text(s, 7.37, 2.05, 2.0, 0.5, "PROMPT_VERSION\n= \"cards-v1\"".split("\n"), size=11, font=MONO,
     color=NAVY, align=PP_ALIGN.CENTER)
text(s, 7.37, 2.7, 2.0, 2.2, ["Change a prompt", "↓", "bump the version", "↓", "old cards rebuild", "↓",
                              "re-run score.py"], size=13, color=INK, align=PP_ALIGN.CENTER)

# 9 ------------------------------------------------------------------------------------ structured output
s = new_slide("Structured Output", "The model fills in a FactCard that Pydantic checks, not text that I have to parse",
              notes="""
Top left is the real text of the control plan, row 2. Bottom left is a simplified version of the Pydantic class from schemas.py (Lesson 4). The real one has a Field(description=...) on each line, and those descriptions are sent to the model as instructions.

Right: the real JSON the model returned for that row (Claude Sonnet 5.5), with one change: the last field, "check", is added by my code after the quote check. The model never fills it in, so it can't mark its own quotes as verified.

The model also raised a concern on this document: the part number has its last digits swapped compared with the control plan's own number. That's planted error E01. The cross-check rule finds it in code as well.

How the call works (llm.py): LangChain's with_structured_output(FactCard). If a provider doesn't support the first method, it falls back: json_schema, then function calling, then "answer in JSON" plus validate and retry. It remembers the first method that works. If the JSON comes back broken or a field is missing, Pydantic raises a clear error instead of passing bad data along.

"Flat" rule: no Optional fields; an empty string means unknown. That makes the schema work the same way on Claude, Gemini, a company gateway or a small local model.
""")
box(s, 0.5, 1.5, 4.3, 1.28, fill="FFFFFF", line=LINE, radius=0.06)
text(s, 0.62, 1.56, 4.1, 0.3, "Document text · 06_Control_Plan.xlsx", size=13, bold=True, color=NAVY)
text(s, 0.62, 1.92, 4.1, 0.8, ["[sheet Control Plan]", "R2: Control Plan No. | CP-7741-0215 |",
                               "    Part Number | 7741-0251 | Rev | D"], size=11, font=MONO, color=INK2)
box(s, 0.5, 2.98, 4.3, 2.12, radius=0.05)
text(s, 0.62, 3.04, 4.1, 0.3, "schemas.py (simplified)", size=13, bold=True, color=NAVY)
text(s, 0.62, 3.4, 4.1, 1.6, ["class Fact(BaseModel):", "    kind: str      # part_number, ...",
                              "    value: str     # exactly as written", "    location: str  # sheet + row",
                              "    quote: str     # copied word for word"], size=11, font=MONO, color=INK)
arrow(s, 4.9, 3.3, 5.25, 3.3, color=NAVY, width=2.5)
box(s, 5.35, 1.5, 4.15, 3.6, fill="FFFFFF", line=LINE, radius=0.06)
text(s, 5.47, 1.56, 3.9, 0.3, "What the model returned", size=13, bold=True, color=NAVY)
json9 = ['{', '  "kind": "part_number",', '  "subject": "Part number",', '  "value": "7741-0251",',
         '  "location": "sheet Control Plan, R2",', '  "quote": "Part Number | 7741-0251",']
text(s, 5.47, 1.93, 3.95, 1.75, json9, size=11, font=MONO, color=INK)
text(s, 5.47, 3.22, 3.95, 0.5, [[('  "check": "verified"', {"color": GREEN_D, "bold": True}),
                                 ("  ← added by code", {"font": FONT, "color": GREEN_D, "size": 11})], "}"],
     size=11, font=MONO, color=INK)
text(s, 5.47, 4.05, 3.95, 1.0, [[("Concern raised: ", {"bold": True, "color": AMBER_D}),
                                 ("major, part number digits swapped vs. CP-7741-0215 (planted error E01)", {})]],
     size=12, color=INK)

# 10 ----------------------------------------------------------------------------------- quote check
s = new_slide("Hallucination Guard: the Quote Check", "Code looks up every AI quote in the source file before anyone sees it",
              notes="""
This is my answer to "what if the AI makes something up?"

Every quote the model gives gets one of four answers (verify.py, Lesson 2):
- VERIFIED: found in the page or row the model named.
- RELOCATED: the quote is real but on another page. The location gets corrected, not thrown away.
- APPROXIMATE: 90% or more of the words match, for example one word changed. A person should look.
- UNVERIFIED: not found anywhere. It's treated as possibly made up, the issue is marked "needs a human", and it can't close anything.

Real numbers: across the 3 packets, the model gave 669 quotes and 667 were found on the first check.

The other 2 are a good lesson. Both were "PFMEA Rev D", which is the name of the Excel sheet. My checker only searched the cells, not the sheet name, so the checker was wrong, not the AI. I fixed the checker. UNVERIFIED doesn't automatically mean hallucinated. It means a person looks.

Proof it catches real inventions: the test suite has a fake model that deliberately invents a quote. The test checks that it comes back UNVERIFIED and goes to a person (tests/test_story.py).
""")
tiles = [("VERIFIED", "Found where the AI said", GREEN_T, GREEN_D),
         ("RELOCATED", "Found on another page; location corrected", GREEN_T, GREEN_D),
         ("APPROXIMATE", "90%+ of the words match; a person looks", YELLOW_T, AMBER_D),
         ("UNVERIFIED", "Not found; the issue goes to a person", RED_T, RED_D)]
for i, (name, desc, fill, fg) in enumerate(tiles):
    x = 0.5 + i * 2.3
    box(s, x, 1.5, 2.1, 1.45, fill=fill, radius=0.1)
    text(s, x + 0.12, 1.62, 1.86, 0.35, name, size=15, bold=True, color=fg)
    text(s, x + 0.12, 2.02, 1.86, 0.85, desc, size=13, color=INK)
text(s, 0.5, 3.25, 4.3, 0.85, "667 of 669", size=44, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.5, 4.12, 4.3, 0.9, "model quotes were found in the source on the first check, across 3 packets",
     size=15, color=INK2)
box(s, 5.1, 3.25, 4.4, 1.85, radius=0.1)
text(s, 5.25, 3.35, 4.1, 0.35, [[("The other 2", {"underline": True})]], size=15, bold=True)
text(s, 5.25, 3.75, 4.1, 1.3,
     ["Both were the sheet name \"PFMEA Rev D\". My checker only searched cells, so I fixed the checker, not the AI.",
      "A test proves an invented quote is flagged and sent to a person."], size=13, color=INK, space_after=5)

# 11 ----------------------------------------------------------------------------------- code + AI
s = new_slide("Code and AI Together", "Code and AI each caught planted errors that the other missed",
              notes="""
This chart is why the design is hybrid.

Each packet has 10 planted errors. The bars show who caught each one.

RC-DEMO-7741 is the packet I developed with. The code rules caught 9 of 10. The model caught the 10th, a blank QA signature, which is a reading job, not a comparison.

PKT-3306-A is a different product (a machined bracket instead of a molded housing) that I never tuned anything on. There the rules caught only 4, and the model caught the other 6: a surface-finish limit (Ra 1.6 instead of 0.8), an OQ approved before it ran, an expired calibration, a gage R&R of 24.6% marked PASS, a wrong passivation spec, and a PFMEA still describing the old machine.

Takeaways:
- Rules are exact and repeatable, but only find what they were written for.
- The model reads like a person and finds the unexpected, but needs checking. That's the quote check and the verdict guard.
- Together: 20 of 20.

On the right are the 10 rules, all plain Python in crosscheck.py. Each one is a function returning findings with evidence quotes.
""")
text(s, 0.5, 1.5, 5.6, 0.3, "Planted errors caught, out of 10", size=13, color=MUTED)
unit = 5.3 / 10
bars = [("RC-DEMO-7741 · development packet", 9, 1), ("PKT-3306-A · new product, never tuned on", 4, 6)]
for i, (lab, code_n, ai_n) in enumerate(bars):
    y = 1.95 + i * 1.35
    text(s, 0.5, y, 5.6, 0.32, lab, size=14, bold=True, color=INK)
    b1 = box(s, 0.5, y + 0.4, code_n * unit, 0.58, fill=GREEN, shape=MSO_SHAPE.RECTANGLE)
    b2 = box(s, 0.5 + code_n * unit, y + 0.4, ai_n * unit, 0.58, fill=BLUE, shape=MSO_SHAPE.RECTANGLE)
    text(s, 0.55, y + 0.4, code_n * unit - 0.1, 0.58, f"Code {code_n}", size=14, bold=True, color="FFFFFF",
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.5 + code_n * unit + 0.04, y + 0.4, ai_n * unit - 0.06, 0.58, f"AI {ai_n}", size=13, bold=True,
         color="FFFFFF", anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER if ai_n < 3 else PP_ALIGN.LEFT)
text(s, 0.5, 4.65, 5.6, 0.5, "On the new product, the model found the 6 errors that need reading, not matching.",
     size=13, color=INK2)
box(s, 6.35, 1.5, 3.15, 3.6, radius=0.12)
text(s, 6.47, 1.6, 2.9, 0.35, [[("10 code checks", {"underline": True})]], size=15, bold=True, align=PP_ALIGN.CENTER)
rules = ["Part numbers match", "Revisions match", "Material matches", "Specs match the drawing",
         "Results inside tolerance", "Capability (Cpk ≥ 1.33)", "Gages in calibration", "Record dates in order",
         "Promised documents present", "PFMEA covers every step"]
text(s, 6.6, 2.02, 2.8, 3.0, rules, size=13, color=INK, space_after=2)

# 12 ----------------------------------------------------------------------------------- course features
s = new_slide("Course Features Used", "Most course modules are in the build; agent tools and streaming are not built yet",
              notes="""
This maps the course modules to PacketCheck, including what is NOT there.

- M1: the core idea is hybrid: AI for reading messy documents, rules for comparisons.
- M2: problem, requirements and success metrics first (catch planted errors, every finding cited), then an MVP, then iterate with tests.
- M3: prompt engineering in prompts.py; API keys in .env through settings.py; six providers behind one client (Claude, Gemini, OpenAI-compatible company gateway, Azure, Ollama, and a fake one for tests). Templates use Python str.format, not LangChain's PromptTemplate class. Parsing is Pydantic structured output, never string parsing.
- Local / batch / stream: Ollama is supported in code, but my 2017 Mac can't run current Ollama (it needs macOS 14; mine stops at 13). Batching: the story reads cards in batches of 4. Streaming is not used: the app shows progress messages instead of streamed tokens.
- M4: with_structured_output gives a LangChain runnable. The pipeline is plain Python functions, not a chain built with the | operator.
- M5/M6: no training on purpose: no labeled data, and rules are auditable. The LLM itself is a pretrained transformer.
- M9: "Ask the packet" is RAG: pages cut into 1,200-character chunks, ranked with BM25 keyword search, top 6 go to the model, every cited quote is checked. No embeddings yet (that needs a new package). And why the review itself is NOT RAG: retrieval can skip the one document that holds the error, so the review reads every document.
- M10: the agent tools (search_packet, compare_field, check_deliverables) are planned, not built. The review is a fixed workflow on purpose (next slides).
""")
U, P, N = (("Used", {"color": GREEN_D, "bold": True}), ("Partly", {"color": AMBER_D, "bold": True}),
           ("Not built", {"color": RED_D, "bold": True}))
NU = ("Not used", {"color": MUTED, "bold": True})
rows12 = [["Module", "In PacketCheck", "Status"],
          ["M1 AI vs. rules", "Hybrid: the LLM reads, Python rules compare", U],
          ["M2 Life cycle", "Requirements → MVP → 29 automated tests", U],
          ["M3 Prompts + API", "prompts.py, keys in .env, 6 model providers", U],
          ["M3 Output parsing", "Pydantic structured output, never string parsing", U],
          ["M3 Local / batch / stream", "Ollama supported (Mac too old); batches of 4; no streaming", P],
          ["M4 LCEL", "with_structured_output runnable; no | chains", P],
          ["M5–M6 ML / DL", "No training on purpose: no labeled data", NU],
          ["M9 RAG", "Ask the packet: BM25 search, cited answers", U],
          ["M10 Agents", "Fixed workflow on purpose; tools planned", N]]
table(s, 0.5, 1.42, [2.35, 5.4, 1.25], rows12, size=13, row_h=0.35)

# 13 ----------------------------------------------------------------------------------- live demo
s = new_slide("Live Demo: PKT-3306-A", "A machined-bracket packet the tool was never tuned on: 15 files, 10 planted errors",
              notes="""
DEMO SCRIPT (about 6 minutes). Start the app from the project's environment:
  .venv/bin/streamlit run app.py      (NOT plain "streamlit run", that's Anaconda's and chat will fail)

1. Open a packet → PKT-3306-A. The saved review opens in about half a second with no model calls. From scratch the review took about 4 minutes and 19 model calls.
2. Verdict: NOT READY, 2 critical and 12 major open. Point at "Decision support only: a person makes the approval decision."
3. ISSUES view. Show three planted errors:
   - F02 = I09: the control plan still says bore finish Ra 1.6, but Rev C of the drawing requires Ra 0.8.
   - F08 = I14: the OQ report was approved before the OQ was run.
   - F06 = I03: the capability study has part number 3306-1108 instead of 3306-1180. Two digits swapped, caught by code.
   Point at the green "QUOTE CHECKED" on the evidence.
4. ASK view: "Why is this packet not ready?" Answer with 6 sources, all quote-checked. Takes about 30 seconds and one model call.
5. Optional: Add documents → 16_Training_Records_Cell4.pdf (from PacketCheck_Demo_Packets/packets/PKT-3306-B/). Only that new file is read; in rehearsal 2 issues closed in 35 seconds.

AFTER THE DEMO: restore the saved review from PacketCheck_Demo_Packets/_reviews_backup/ so the next run starts clean.

PLAN B if the live demo fails (Wi-Fi, API): go to the next slide. It has screenshots of the same screens. That's also my answer to "what if the model is down".
""")
demo = [("Open the packet", "saved review loads in 0.5 s"),
        ("Verdict", "NOT READY: 2 critical, 12 major"),
        ("Issues", "Ra limit, OQ dates, swapped part number"),
        ("Ask", "\"Why is this packet not ready?\""),
        ("Add a file", "only the new file is read")]
for i, (head, body) in enumerate(demo):
    x = 0.5 + i * 1.82
    circle_num(s, x, 1.47, 0.36, str(i + 1), fill=NAVY, size=12)
    text(s, x + 0.44, 1.45, 1.32, 0.95, [[(head, {"bold": True})], body], size=12, color=INK)
s.shapes.add_picture(str(HERE / "story_top.jpg"), Inches(0.5), Inches(2.65), width=Inches(7.4))
text(s, 8.1, 2.65, 1.4, 2.4, ["The STORY view:", "verdict and open issues by severity at a glance"],
     size=12, color=MUTED, space_after=4)

# 14 ----------------------------------------------------------------------------------- demo backup
s = new_slide("What the Reviewer Sees", "Each issue shows what is wrong, why it matters, and the checked quote",
              notes="""
Demo backup, and a closer look at one issue from PKT-3306-A: I14, planted error F08.

Left half of the card: WHAT IS WRONG, written as a lead sentence plus bullets: QA approval dated 2026-10-12, OQ runs on 10-14 and 10-15, preparer and reviewer signed 10-20 and 10-21. Then WHY IT MATTERS: the approval came before the data and the review.

Right half: the EVIDENCE: file, page and the exact quote, with the green QUOTE CHECKED mark. That mark is verify.py finding the quote in the extracted text of page 2.

The tags at the top: severity (major), status (open), and who found it (model review, as opposed to cross-check, which is the code rules).

The colours mean the same thing everywhere in the app and in these slides: red critical, orange major, blue minor, green closed or checked.
""")
s.shapes.add_picture(str(HERE / "issue.jpg"), Inches(0.5), Inches(1.45), width=Inches(9.0))
cap = [("What is wrong", "the values from the documents, as a lead sentence and bullets"),
       ("Why it matters", "the reason it blocks approval"),
       ("Evidence", "file, page and exact quote, checked by code")]
for i, (head, body) in enumerate(cap):
    text(s, 0.5 + i * 3.08, 4.15, 2.84, 1.0, [[(head, {"bold": True, "color": NAVY})], body], size=13, color=INK,
         space_after=2)

# 15 ----------------------------------------------------------------------------------- RAG chat
s = new_slide("Talk to the Packet (RAG)", "Answers come only from the packet, and every cited quote is checked",
              notes="""
This is the RAG part of the course: "Ask the packet" (ask.py). I asked "Why is this packet not ready?"

How it works, step by step:
1. Every page or sheet is cut into chunks of about 1,200 characters, and each chunk keeps its file name and label.
2. The chunks are ranked against the question with BM25, a classic keyword-search score. It's pure Python, no extra package. Exact IDs like part numbers or CMM-02 get a bonus, because in quality work the ID is often the whole question.
3. The top 6 chunks, plus a short summary of the review, go to the model with strict rules: answer only from these excerpts, say so if the packet doesn't contain the answer, cite everything.
4. The answer comes back as a structured ChatAnswer (Pydantic) with citations: file, location, exact quote.
5. Every citation goes through the same quote check before it's shown. Here: 6 sources, all checked.

Why not embeddings? BM25 works well when people ask with exact IDs and terms. Embeddings would need a new package, and that's on the roadmap.

Why the main review is NOT done with RAG: retrieval picks the most similar chunks and can skip the one document that holds the error. The review must be complete, so it reads every document. RAG is used where completeness isn't required: open questions.
""")
s.shapes.add_picture(str(HERE / "ask.jpg"), Inches(0.5), Inches(1.45), width=Inches(6.0))
rag = ["Pages cut into 1,200-character chunks", "BM25 keyword search ranks them",
       "Top 6 + review summary go to the model", "Answer is Pydantic JSON with citations",
       "Every cited quote is checked"]
for i, line in enumerate(rag):
    y = 1.5 + i * 0.72
    circle_num(s, 6.75, y + 0.02, 0.36, str(i + 1), fill=BLUE, size=12)
    text(s, 7.22, y - 0.02, 2.28, 0.7, line, size=13, color=INK)

# 15 ----------------------------------------------------------------------------------- accuracy
s = new_slide("Measuring Accuracy", "20 of 20 planted errors caught, but the clean twin still came out NOT READY",
              notes="""
How I measure accuracy: each test packet has an answer key with its planted errors. score.py compares the review's issues to the key in plain Python, no AI. An error counts as caught only if the issue is on the same file and contains the same values (part numbers, dates, decimals, revision letters). Word overlap alone isn't enough: my first scorer was too generous and I tightened it (next slides). The key is never put in the packet folder or shown to the model; score.py refuses to run if it is.

Results:
- RC-DEMO-7741 (the development packet): 10 of 10 caught, severity right 10 of 10, verdict NOT READY as expected.
- PKT-3306-A (new product): 10 of 10 caught, severity right 9 of 10. The one miss: a missing training record that the key calls critical was rated minor.
- "Extra, review": both reviews raised other issues not in the key (10 and 9). I decided not to call them false alarms automatically. Many are fair (unsigned documents), and I review them myself.
- PKT-3306-B, the clean twin (same packet, errors fixed): expected READY, got NOT READY. No critical issues. The code found one minor issue (a work instruction cited but not included), and the model raised 2 major ones: the passivation cert and the mill cert have no signature or lot traceability. For a real QE that's a fair call, since the synthetic certs are thin. I chose not to tune the prompt on demo day just to get a green result. It shows the limit: the hard checks pass, and the rest is reviewer judgment.

How I'd measure a prompt change: bump PROMPT_VERSION, re-run both packets, re-run score.py, compare caught / missed / severity / extras before vs. after.
""")
cols15 = [("RC-DEMO-7741", "development packet", "10/10", "caught", ["Severity right: 10/10", "Verdict: NOT READY ✓", "10 extra issues to review"], NAVY),
          ("PKT-3306-A", "new product, never tuned on", "10/10", "caught", ["Severity right: 9/10", "Verdict: NOT READY ✓", "9 extra issues to review"], NAVY),
          ("PKT-3306-B", "clean twin, errors fixed", "NOT READY", "expected READY ✗", ["0 critical issues", "2 major: certs unsigned", "Reviewer judgment call"], RED_D)]
for i, (name, sub, big, bigsub, lines, col) in enumerate(cols15):
    x = 0.5 + i * 3.08
    box(s, x, 1.5, 2.84, 2.85, radius=0.12)
    text(s, x + 0.15, 1.6, 2.54, 0.32, name, size=15, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    text(s, x + 0.15, 1.92, 2.54, 0.3, sub, size=12, color=MUTED, align=PP_ALIGN.CENTER)
    text(s, x + 0.15, 2.22, 2.54, 0.62, big, size=34 if len(big) < 6 else 24, bold=True, color=col,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.15, 2.84, 2.54, 0.3, bigsub, size=13, bold=True, color=col, align=PP_ALIGN.CENTER)
    text(s, x + 0.15, 3.25, 2.54, 1.05, lines, size=13, color=INK, align=PP_ALIGN.CENTER, space_after=2)
text(s, 0.5, 4.5, 9.0, 0.7,
     [[("How: ", {"bold": True, "color": NAVY}),
       ("score.py compares the review to a hidden answer key in plain Python (same file, same values). "
        "The key never goes to the model. A prompt change is judged by re-running it.", {})]],
     size=13, color=INK)

# 16 ----------------------------------------------------------------------------------- failure modes
s = new_slide("When It Goes Wrong", "Every failure mode has a check in code, and a person behind it",
              notes="""
The professor's question: what happens when it goes wrong? Row by row:

1. Invented quote → the quote check marks it UNVERIFIED, the issue becomes "needs a human", and an unverified quote can never close an issue.
2. Missed issue → the code checks run on every packet whatever the model says; the answer-key tests measure the miss rate; a reviewer still signs. Each miss I find can become a new rule in crosscheck.py.
3. Verdict too optimistic → code guards the verdict. If any critical or major issue is open, or if not every file was read, it cannot say READY. In the tests the model says "ready" and code overrides it (test_verdict_guard).
4. Scanned PDF → the reader warns "little or no text, OCR not supported yet". That file gets read by hand. OCR is on the roadmap.
5. Model down or a setup problem → saved reviews still open without the model. A real example from this week: chat failed because I started the app with the wrong Python (Anaconda instead of the project's environment). Now the app shows a red banner naming the fix. Plan B is always the manual review I do today.
6. Confidential data → at home I only use synthetic packets with my personal key. At work it will run only through the company-approved AI API, with outputs kept on the work laptop.
7. Bias → the model looks for what the prompts and checklist tell it to, and can have blind spots on unusual formats. Mitigations: the deterministic rules, the answer-key tests, and the clean-twin test for false alarms. The clean twin shows the model leans strict on paperwork (unsigned certs).
""")
rows16 = [["What goes wrong", "What PacketCheck does", "Plan B"],
          ["AI invents a quote", "Quote check: UNVERIFIED, needs a human", "Reviewer reads the page"],
          ["AI misses an issue", "10 code checks run every time", "Reviewer signs; add a rule"],
          ["Verdict too optimistic", "Code blocks READY if critical or major is open", "Tested in the suite"],
          ["Scanned PDF, no text", "Flagged: \"OCR not supported yet\"", "Read that file by hand"],
          ["Model or setup down", "Saved reviews still open; banner names the fix", "Today's manual review"],
          ["Confidential documents", "Synthetic packets at home", "Company API only at work"],
          ["Bias, blind spots", "Clean-twin test for false alarms", "Answer-key tests"]]
table(s, 0.5, 1.45, [2.35, 4.1, 2.55], rows16, size=13, row_h=0.42)

# 17 ----------------------------------------------------------------------------------- proposal vs built
s = new_slide("Proposal vs. What I Built", "Three parts of the plan changed once I saw the risks",
              notes="""
Being upfront about what changed from my one-page proposal, and why:

1. Local model → API. I planned Ollama with Llama 3.1 8B locally. My 2017 Mac can't run current Ollama (needs macOS 14; mine maxes at 13). At work I'll have to use the company-approved API anyway. Ollama is still supported in the code: PROVIDER=ollama in .env.
2. RAG for the review → read every document. I planned ChromaDB with embeddings. But a review has to be complete: retrieval picks the "most similar" chunks and can skip the one document with the error. So the review reads everything (fact card per document, then a story over all cards). RAG is used where it fits: open questions in "Ask the packet".
3. Agent decides which checks to run → fixed workflow. The professor's point about not over-agenting a static flow applies. A quality review has to be repeatable and auditable: same checks, same order, every time.
4. Packet size: 13 to 16 synthetic documents, so I can verify every result by hand. The design is per file, so it scales with file count.
5. Two things weren't in the proposal at all: the quote check (added once I saw the hallucination risk), and the clean twin packet to test false alarms.
""")
rows17 = [["Proposal said", "Built", "Why it changed"],
          ["Ollama + Llama 3.1 8B, local", "Claude Sonnet 5.5 by API; Ollama still supported", "Mac too old; work needs the company API"],
          ["ChromaDB RAG for the review", "Every document read; RAG only for Q&A", "Retrieval can skip the one bad document"],
          ["Agent picks the checks", "Fixed workflow + 10 code checks", "Reviews must be repeatable and auditable"],
          ["20–30 documents", "13–16-document synthetic packets", "Small enough to verify by hand"],
          ["(not planned)", "Quote check against the source", "Added after seeing the hallucination risk"],
          ["(not planned)", "Clean twin packet", "Tests that it doesn't flag everything"]]
table(s, 0.5, 1.45, [2.55, 3.25, 3.2], rows17, size=13, row_h=0.5)

# 18 ----------------------------------------------------------------------------------- lessons
s = new_slide("What I Learned Working with AI", "The AI's mistakes, and my own, showed where code and tests have to check",
              notes="""
Four real moments from my build log (docs/BUILD_LOG.md, an entry after every session). It's my audit log, and I can show it.

1. Day one (Nov 17): every call to Claude failed. The settings sent "temperature 0" by default, and the newest Claude models refuse any temperature setting. Fix: an empty setting now means "don't send one". Lesson: "zero" and "nothing" are different, which became part of my Lesson 3.

2. Nov 17: the quote check flagged 2 quotes as invented. I looked: both were the Excel sheet name "PFMEA Rev D". My checker searched only the cells. Lesson: before blaming the AI, check the checker. UNVERIFIED means "a person looks", not "the AI lied".

3. Nov 18: my scorer was too generous. It gave credit on matching words alone, so an issue about process step 80 counted as catching the step-50 error. Fix: values must match, plus tests that near misses get no credit. Lesson: the measurement needs testing too.

4. Dec 1, Lesson 4: Pydantic sends a class's docstring to the model as part of the schema. A note meant for me would have changed the prompt without anyone noticing. Fix: notes became # comments.

I asked follow-up questions every time. For each fix I asked why it happened, and those answers became the lessons I'm now rebuilding by hand.
""")
cards18 = [("Claude refused every call", "Settings sent temperature 0, which new Claude models reject.",
            "Empty setting now means \"send none\"."),
           ("2 \"invented\" quotes were real", "Both were the Excel sheet name, which my checker didn't search.",
            "I fixed the checker, not the AI."),
           ("My scorer was too generous", "Word overlap alone gave credit for the wrong process step.",
            "Values must match; near-miss tests added."),
           ("A docstring would change the prompt", "Pydantic sends class docstrings to the model.",
            "Notes became # comments (Lesson 4).")]
for i, (head, what, fix) in enumerate(cards18):
    r, c = divmod(i, 2)
    x, y = 0.5 + c * 4.6, 1.5 + r * 1.85
    box(s, x, y, 4.4, 1.7, radius=0.1)
    text(s, x + 0.15, y + 0.12, 4.1, 0.35, head, size=15, bold=True, color=NAVY)
    text(s, x + 0.15, y + 0.52, 4.1, 1.1, [what, [("→ ", {"bold": True, "color": GREEN_D}), (fix, {"bold": True})]],
         size=13, color=INK, space_after=4)

# 19 ----------------------------------------------------------------------------------- roadmap
s = new_slide("Roadmap", "MVP today, work version in about 3 months, specialized checks within a year",
              notes="""
NOW, the MVP: the full review runs end to end on synthetic packets. 20 of 20 planted errors caught. Streamlit app with story, issues, chat and documents. 29 tests.

PHASE 2, about 3 months: the work version.
- Run it on the work laptop through the company AI API (only a .env change, thanks to the provider adapter).
- PPAP profile with our real checklist. My manager asked for a PPAP-only version.
- First real test: a known old PPAP whose problems I already know, so I can score it the same way.
- OCR for scanned pages.
- Agent tools for the Q&A side (search_packet, compare_field, check_deliverables), the course's agentic module. Kept to open questions only, not the review itself.

PHASE 3, 6 to 12 months:
- Deeper specialized checks: PFMEA vs. control plan line by line, first-article inspection vs. every drawing dimension.
- Learn issue priority from my past accept/reject decisions. That's where classical ML fits, once there's labeled data.
- Software validation under our quality management system before it's used in a regulated decision.
- The same design works for any document packet that needs a decision: insurance claims, loan files, RFP responses.

And personally: finish the 13-lesson rebuild, so I can maintain it myself.
""")
road = [("NOW · MVP", GREEN, ["Full review on synthetic packets", "20 of 20 planted errors caught",
                              "App: story, issues, chat", "29 automated tests"]),
        ("~3 MONTHS · WORK VERSION", BLUE, ["Company AI API on the work laptop", "PPAP profile with the real checklist",
                                             "Test on a known old PPAP", "OCR for scanned pages; agent tools for Q&A"]),
        ("6–12 MONTHS", NAVY, ["PFMEA vs. control plan, FAI vs. drawing", "Learn priority from my past decisions",
                               "Software validation under the QMS", "Claims, loan files, RFPs"])]
for i, (head, col, items) in enumerate(road):
    x = 0.5 + i * 3.08
    pill(s, x, 1.5, 2.84, 0.42, head, fill=col, size=12)
    box(s, x, 2.05, 2.84, 3.05, radius=0.1)
    text(s, x + 0.15, 2.2, 2.56, 2.85, [{"runs": it, "bullet": True} for it in items], size=14, color=INK,
         space_after=10)
for i in range(2):
    arrow(s, 0.5 + (i + 1) * 3.08 - 0.22, 1.71, 0.5 + (i + 1) * 3.08 - 0.03, 1.71, color=MUTED, width=2)

# 20 ----------------------------------------------------------------------------------- questions
s = new_slide(None, notes="""
Thank you. Questions?

QUICK ANSWERS FOR LIKELY QUESTIONS
- "What if the AI makes something up?" Every finding carries an exact quote, and code checks it against the source. Not found = UNVERIFIED and sent to a person. Comparisons are done in Python, and a person approves.
- "What if it misses something?" It's decision support. The answer key measures misses (0 of 20 on my packets), the code checks always run, and the reviewer still signs. A miss becomes a new rule.
- "Why not fine-tune?" No labeled training data, every packet is different, answers need citations to the actual documents, and the data is confidential. Grounding on the documents fits better.
- "Why isn't it more agentic?" Approvals must be repeatable and auditable: same checks every time. Autonomy belongs in open Q&A, which is where the planned agent tools go.
- "Which model?" Claude Sonnet 5.5 for everything shown today. Gemini, the company gateway, Azure and Ollama are supported by changing .env, but I haven't run a side-by-side comparison yet.
- "Bias?" It looks for what the prompts and checklist say. Mitigated by the code rules, the answer-key tests and the clean twin. It leans strict on paperwork.
- "How does it scale to 300 documents?" Each document is read once and cached by fingerprint. The story only sees the compact fact cards. Cost grows with file count, and new files only cost new calls.
- "How do you know a prompt change helped?" Bump PROMPT_VERSION, re-run both packets and score.py, and compare before and after.
- "Confidential data?" Synthetic only at home. At work, only the company-approved API.
- "Did you write the code?" Claude Code wrote most of it with me directing. I'm rebuilding it by hand, one file per lesson (4 of 13 done), and the build log is my audit trail of every AI session.
""")
text(s, 0.6, 1.45, 5.3, 0.95, "Thank you", size=48, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 2.4, 5.3, 0.6, "Questions?", size=26, color=INK2)
text(s, 0.6, 3.3, 5.4, 1.5,
     [[("Audit log: ", {"bold": True, "color": NAVY}), ("docs/BUILD_LOG.md, one entry per session", {})],
      [("Code: ", {"bold": True, "color": NAVY}), ("packetcheck/, 29 tests", {})],
      [("Learning: ", {"bold": True, "color": NAVY}), ("rebuilding it by hand, Lessons 1–4 done", {})]],
     size=14, color=INK, space_after=6)
box(s, 6.25, 1.15, 3.25, 3.3, fill=PANEL, radius=0.12)
s.shapes.add_picture(str(HERE / "eye.png"), Inches(6.5), Inches(1.93), width=Inches(2.75))
text(s, 9.0, 5.22, 0.5, 0.25, str(SLIDE_NO[0]), size=10, color=MUTED, align=PP_ALIGN.RIGHT)

prs.core_properties.title = "PacketCheck: Final Presentation"
prs.core_properties.author = "Frantz Calixte"
prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
