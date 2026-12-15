"""
Build samples/RC-DEMO-7741-MIXED: the demo packet with a "mixed" OQ report.

The OQ report (12_OQ_Report_OQR-7741-01.pdf) keeps its 2 original pages and
gets 3 appendix pages, each with a real text layer PLUS content that only
exists as a picture or as drawn lines:

  page 3  text + a photographed run chart (JPEG)      -> planted error E11
  page 4  text + a photo of the mold nameplate (JPEG) -> planted error E12
  page 5  text + a vector inspection-layout drawing   -> no error (must NOT be flagged)

Each appendix page has well over 200 characters of text, so the 12/07
scanned-page check (vision only for near-empty pages) does NOT look at these
pictures. That is the gap this packet exists to test.

The answer key goes NEXT TO the packet (samples/answer_key_RC-DEMO-7741-MIXED.json),
never inside it.

Needs only Pillow and pypdf (both already in the project's .venv):
    .venv/bin/python samples/make_mixed_packet.py        (Windows: .venv\\Scripts\\python ...)
"""
from __future__ import annotations

import io
import json
import math
import random
import shutil
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pypdf import PdfReader, PdfWriter

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "RC-DEMO-7741"
PACKET = HERE / "RC-DEMO-7741-MIXED"
OQ_NAME = "12_OQ_Report_OQR-7741-01.pdf"
KEY_IN = HERE / "answer_key.json"
KEY_OUT = HERE / "answer_key_RC-DEMO-7741-MIXED.json"

BANNER = "SYNTHETIC TEST DOCUMENT - FICTIONAL DATA - NOT A REAL RECORD"
PAGE_W, PAGE_H = 612, 792          # US Letter in PDF points, same as the original pages

# Wall thickness spec from the drawing (balloon 3): 1.20 +/-0.05 mm
NOMINAL, LSL, USL = 1.20, 1.15, 1.25
OUTLIER_PART, OUTLIER_VALUE = 87, 1.263   # High run, part 87 of 96 -> above USL (E11)
SHOWN_CPK = "0.94"                         # what the chart's stats box says (E11)
NAMEPLATE_MOLD = "T-7741-C"                # the old Rev C tool (E12)
TEXT_MOLD = "T-7741-D"                     # what the report text claims


def font(size: int) -> ImageFont.FreeTypeFont:
    # Pillow's built-in font: works the same on Mac and Windows, no font files needed.
    return ImageFont.load_default(size=size)


# --------------------------------------------------------------------------
# Pictures (drawn with Pillow, then made to look photographed)
# --------------------------------------------------------------------------

def make_photo_look(img: Image.Image, angle: float, seed: int) -> Image.Image:
    """Tilt, soften, tint and add sensor noise so it reads like a phone photo."""
    rng = random.Random(seed)
    img = img.convert("RGB").rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(208, 203, 192))
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    w, h = img.size
    noise = Image.effect_noise((w, h), 18).convert("RGB")
    img = Image.blend(img, noise, 0.06)
    # uneven lighting: darker toward the right edge
    shade = Image.new("L", (w, h))
    shade.putdata([int(255 - 45 * (x / w) ** 2) for y in range(h) for x in range(w)])
    dark = Image.new("RGB", (w, h), (40, 38, 34))
    img = Image.composite(img, dark, shade)
    # a few specks of dust
    d = ImageDraw.Draw(img)
    for _ in range(60):
        x, y = rng.randrange(w), rng.randrange(h)
        d.point((x, y), fill=(rng.randrange(60, 120),) * 3)
    return img


def run_chart() -> Image.Image:
    """Wall-thickness run chart, 96 parts in 3 runs, one point above USL."""
    W, H = 1500, 960
    img = Image.new("RGB", (W, H), (250, 250, 246))
    d = ImageDraw.Draw(img)
    left, right, top, bottom = 140, 1180, 120, 760
    lo, hi = 1.13, 1.28

    def y_of(v: float) -> float:
        return bottom - (v - lo) / (hi - lo) * (bottom - top)

    def x_of(i: int) -> float:      # i = part number 1..96
        return left + (i - 0.5) / 96 * (right - left)

    d.text((left, 30), "Figure A-1  Wall thickness (balloon 3) - OQ runs, CMM-02", font=font(34), fill="black")
    d.text((left, 72), "Part 7741-0215 Rev D   |   spec 1.20 +/-0.05 mm", font=font(26), fill=(60, 60, 60))
    d.rectangle((left, top, right, bottom), outline="black", width=3)

    for v in (1.14, 1.16, 1.18, 1.20, 1.22, 1.24, 1.26):
        y = y_of(v)
        d.line((left, y, right, y), fill=(215, 215, 215), width=1)
        d.text((left - 95, y - 14), f"{v:.2f}", font=font(24), fill="black")
    d.text((20, top - 50), "mm", font=font(24), fill="black")

    for v, label, colour in ((USL, "USL 1.250", (200, 30, 30)), (LSL, "LSL 1.150", (200, 30, 30)),
                             (NOMINAL, "NOM 1.200", (30, 90, 200))):
        y = y_of(v)
        for x in range(left, right, 22):
            d.line((x, y, min(x + 12, right), y), fill=colour, width=3)
        d.text((right + 12, y - 14), label, font=font(24), fill=colour)

    for start, name in ((0, "LOW"), (32, "NOMINAL"), (64, "HIGH")):
        if start:
            x = x_of(start) + (right - left) / 96 / 2
            d.line((x, top, x, bottom), fill=(120, 120, 120), width=2)
        d.text((x_of(start + 12), top + 10), name, font=font(24), fill=(90, 90, 90))

    rng = random.Random(7741)
    values = []
    for part in range(1, 97):
        drift = (0.0, 0.004, 0.011)[(part - 1) // 32]
        values.append(round(NOMINAL + drift + rng.gauss(0, 0.0105), 3))
    values = [min(max(v, LSL + 0.004), USL - 0.004) for v in values]
    values[OUTLIER_PART - 1] = OUTLIER_VALUE
    pts = [(x_of(i + 1), y_of(v)) for i, v in enumerate(values)]
    d.line(pts, fill=(70, 70, 70), width=2)
    for x, y in pts:
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill="black")
    ox, oy = pts[OUTLIER_PART - 1]
    d.ellipse((ox - 16, oy - 16, ox + 16, oy + 16), outline=(200, 30, 30), width=4)
    d.text((ox - 250, oy - 14), f"part {OUTLIER_PART}: {OUTLIER_VALUE:.3f}", font=font(26), fill=(200, 30, 30))

    for i in (1, 32, 64, 96):
        d.text((x_of(i) - 10, bottom + 12), str(i), font=font(22), fill="black")
    d.text(((left + right) / 2 - 60, bottom + 48), "Part number", font=font(24), fill="black")

    # statistics box, as printed by the SPC software
    bx = right - 330
    d.rectangle((bx, bottom + 20, right + 300, H - 20), outline="black", width=2, fill="white")
    stats = [f"n = 96", f"Mean = {sum(values) / 96:.4f}", f"Max = {max(values):.3f}",
             f"Min = {min(values):.3f}", f"Cpk = {SHOWN_CPK}"]
    for k, line in enumerate(stats):
        d.text((bx + 16 + (k % 2) * 310, bottom + 34 + (k // 2) * 44), line, font=font(28), fill="black")
    return make_photo_look(img, angle=-1.6, seed=11)


def nameplate_photo() -> Image.Image:
    """Phone photo of the stamped steel nameplate on the mold."""
    W, H = 1300, 760
    rng = random.Random(4)
    img = Image.new("RGB", (W, H), (58, 62, 66))         # press platen, dark steel
    px = img.load()
    for y in range(H):
        for x in range(0, W, 2):
            g = 58 + int(10 * math.sin(x / 37.0)) + rng.randrange(-6, 7)
            px[x, y] = (g, g + 3, g + 6)
            if x + 1 < W:
                px[x + 1, y] = (g, g + 3, g + 6)
    d = ImageDraw.Draw(img)
    plate = (170, 120, 1130, 640)
    d.rounded_rectangle(plate, radius=18, fill=(196, 198, 196), outline=(120, 122, 124), width=5)
    for cx, cy in ((205, 155), (1095, 155), (205, 605), (1095, 605)):        # screws
        d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=(140, 140, 140), outline=(80, 80, 80), width=3)
        d.line((cx - 10, cy, cx + 10, cy), fill=(70, 70, 70), width=4)
    lines = [
        ("FABRIKAM PRECISION MOLDING", 40),
        (f"MOLD NO.   {NAMEPLATE_MOLD}", 64),
        ("PART NO.   7741-0215", 44),
        ("CAVITIES   4      SHOT WT  38 g", 38),
        ("STEEL  S136    BUILT  2024-02", 38),
        ("DO NOT REMOVE THIS PLATE", 30),
    ]
    y = 175
    for text, size in lines:
        x = 250
        d.text((x + 2, y + 2), text, font=font(size), fill=(235, 235, 232))   # stamp highlight
        d.text((x, y), text, font=font(size), fill=(52, 54, 56))
        y += size + 34
    # glare streak across the plate
    glare = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glare).polygon([(700, 120), (790, 120), (560, 640), (470, 640)], fill=70)
    img = Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), img, glare.filter(ImageFilter.GaussianBlur(25)))
    return make_photo_look(img, angle=3.2, seed=12)


def jpeg_bytes(img: Image.Image, width_px: int) -> tuple[bytes, int, int]:
    ratio = width_px / img.width
    img = img.resize((width_px, int(img.height * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=72)
    return buf.getvalue(), img.width, img.height


# --------------------------------------------------------------------------
# A tiny PDF writer: text + vector lines + JPEG images. No extra packages.
# --------------------------------------------------------------------------

def pdf_str(text: str) -> bytes:
    # Helvetica with WinAnsiEncoding: cp1252 covers the +/- sign.
    raw = text.encode("cp1252")
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


class Page:
    def __init__(self) -> None:
        self.ops: list[bytes] = []
        self.images: list[tuple[bytes, int, int]] = []

    def text(self, x: float, y: float, text: str, size: float = 10, bold: bool = False) -> None:
        f = b"/F2" if bold else b"/F1"
        self.ops.append(b"BT %s %.1f Tf %.1f %.1f Td %s Tj ET" % (f, size, x, y, pdf_str(text)))

    def paragraph(self, x: float, y: float, text: str, width_chars: int = 95, size: float = 10,
                  leading: float = 14) -> float:
        """Plain word-wrap. Returns the y below the paragraph."""
        line = ""
        for word in text.split():
            if len(line) + len(word) + 1 > width_chars:
                self.text(x, y, line, size)
                y -= leading
                line = word
            else:
                line = f"{line} {word}".strip()
        if line:
            self.text(x, y, line, size)
            y -= leading
        return y - 6

    def line(self, x1: float, y1: float, x2: float, y2: float, width: float = 1.0) -> None:
        self.ops.append(b"%.2f w %.1f %.1f m %.1f %.1f l S" % (width, x1, y1, x2, y2))

    def rect(self, x: float, y: float, w: float, h: float, width: float = 1.0) -> None:
        self.ops.append(b"%.2f w %.1f %.1f %.1f %.1f re S" % (width, x, y, w, h))

    def arrow(self, x1: float, y1: float, x2: float, y2: float) -> None:
        """Dimension line with arrowheads at both ends."""
        self.line(x1, y1, x2, y2, 0.6)
        ang = math.atan2(y2 - y1, x2 - x1)
        for (px, py, a) in ((x1, y1, ang), (x2, y2, ang + math.pi)):
            for s in (0.35, -0.35):
                self.line(px, py, px + 7 * math.cos(a + s), py + 7 * math.sin(a + s), 0.6)

    def image(self, data: tuple[bytes, int, int], x: float, top: float, w: float) -> float:
        """Place a JPEG with its top-left corner at (x, top) and width w. Returns its height."""
        jpeg, pw, ph = data
        h = w * ph / pw
        name = b"/Im%d" % len(self.images)
        self.images.append(data)
        self.ops.append(b"q %.1f 0 0 %.1f %.1f %.1f cm %s Do Q" % (w, h, x, top - h, name))
        return h


def write_pdf(pages: list[Page]) -> bytes:
    objects: list[bytes] = []          # objects[i] is object number i + 1

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    def stream(dictionary: bytes, data: bytes) -> bytes:
        return dictionary[:-2] + b" /Length %d >>\nstream\n" % len(data) + data + b"\nendstream"

    catalog = add(b"")          # filled in at the end
    pages_obj = add(b"")
    f1 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    kids = []
    for page in pages:
        xobjects = b""
        for i, (jpeg, pw, ph) in enumerate(page.images):
            n = add(stream(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB "
                           b"/BitsPerComponent 8 /Filter /DCTDecode >>" % (pw, ph), jpeg))
            xobjects += b"/Im%d %d 0 R " % (i, n)
        content = zlib.compress(b"\n".join(page.ops))
        c = add(stream(b"<< /Filter /FlateDecode >>", content))
        res = b"<< /Font << /F1 %d 0 R /F2 %d 0 R >> /XObject << %s>> >>" % (f1, f2, xobjects)
        kids.append(add(b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] /Resources %s /Contents %d 0 R >>"
                        % (pages_obj, PAGE_W, PAGE_H, res, c)))
    objects[catalog - 1] = b"<< /Type /Catalog /Pages %d 0 R >>" % pages_obj
    objects[pages_obj - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % k for k in kids), len(kids))

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, catalog, xref)
    return bytes(out)


# --------------------------------------------------------------------------
# The three appendix pages
# --------------------------------------------------------------------------

def header(page: Page, number: int, title: str) -> float:
    page.text(72, 760, BANNER, 8)
    page.text(500, 760, f"Page {number}", 8)
    page.text(72, 730, "OQR-7741-01  Operational Qualification Report  -  Part 7741-0215 Rev D", 9)
    page.text(72, 700, title, 14, bold=True)
    return 676


def appendix_a() -> Page:
    p = Page()
    y = header(p, 3, "Appendix A - Wall Thickness Run Chart")
    y = p.paragraph(72, y, (
        "Wall thickness (drawing balloon 3, CTQ, specification 1.20 +/-0.05 mm) was measured on CMM-02 "
        "for every part produced during the three OQ runs (Low, Nominal and High process settings, 32 parts "
        "each, 96 parts in total). Figure A-1 below is a photograph of the run chart printed from the SPC "
        "station at the press. All 96 measurements are within the specification limits of 1.15 to 1.25 mm "
        "and the process is capable, so the OQ dimensional acceptance criterion is met for this "
        "characteristic."))
    h = p.image(jpeg_bytes(run_chart(), 1100), 72, y - 10, 468)
    p.text(72, y - 28 - h, "Figure A-1. Run chart photographed at the SPC station, Press 6, 2026-09-03.", 9)
    return p


def appendix_b() -> Page:
    p = Page()
    y = header(p, 4, "Appendix B - Equipment Identification")
    y = p.paragraph(72, y, (
        f"The OQ was executed on injection molding Press 6 using mold {TEXT_MOLD}, the Rev D production "
        "tool built for PC-245 (4 cavities). The mold identification was verified against the protocol "
        "before the first shot of the Low run, and Photo B-1 below shows the mold nameplate as installed "
        "on the press. Measuring equipment: CMM-02 (dimensions), Press 6 process monitor (cycle data)."))
    h = p.image(jpeg_bytes(nameplate_photo(), 1000), 72, y - 10, 400)
    p.text(72, y - 28 - h, "Photo B-1. Mold nameplate, Press 6, taken 2026-09-03 before the Low run.", 9)
    return p


def appendix_c() -> Page:
    p = Page()
    y = header(p, 5, "Appendix C - Inspection Layout")
    y = p.paragraph(72, y, (
        "The sketch below shows where each dimension was measured on the CMM for the OQ samples. Datums "
        "and balloon numbers follow drawing 7741-0215 Rev D. The section view is not to scale; the "
        "values shown are the drawing nominals and tolerances used to set up the CMM program."))
    # outer housing outline (side section), drawn with lines only
    x0, y0, w, h = 150, y - 250, 300, 190
    p.rect(x0, y0, w, h, 1.6)
    p.rect(x0 + 14, y0 + 14, w - 28, h - 14, 0.9)       # inner cavity, wall 14 pt
    p.rect(x0 + 200, y0 + 14, 30, 70, 0.9)              # boss
    p.line(x0 + 215, y0 + 84, x0 + 215, y0 + 110, 0.5)  # hole centre line
    # overall length (balloon 1)
    p.arrow(x0, y0 - 30, x0 + w, y0 - 30)
    p.line(x0, y0 - 4, x0, y0 - 36, 0.4)
    p.line(x0 + w, y0 - 4, x0 + w, y0 - 36, 0.4)
    p.text(x0 + w / 2 - 40, y0 - 46, "(1)  42.50 ±0.10", 9)
    # wall thickness (balloon 3)
    p.arrow(x0 - 30, y0 + h - 60, x0 + 14, y0 + h - 60)
    p.text(x0 - 105, y0 + h - 56, "(3)  1.20 ±0.05", 9)
    # boss height (balloon 5)
    p.arrow(x0 + 190, y0 + 14, x0 + 190, y0 + 84)
    p.text(x0 + 112, y0 + 46, "(5)  6.40 ±0.08", 9)
    # hole diameter (balloon 4)
    p.line(x0 + 215, y0 + 84, x0 + 300, y0 + 150, 0.5)
    p.text(x0 + 302, y0 + 152, "(4)  DIA 3.20 +0.05/0.00", 9)
    # datum
    p.rect(x0 - 8, y0 + h + 12, 18, 16, 0.8)
    p.text(x0 - 4, y0 + h + 16, "A", 9, bold=True)
    p.text(72, y0 - 80, "Section A-A (not to scale). Overall width, balloon 2 (18.00 ±0.10), is measured in the plan view.", 9)
    return p


# --------------------------------------------------------------------------
# Answer key
# --------------------------------------------------------------------------

NEW_ERRORS = [
    {
        "id": "E11",
        "severity": "critical",
        "category": "failed_acceptance_criterion",
        "file": OQ_NAME,
        "where": "Page 3, Appendix A, Figure A-1 (photographed run chart) vs. the text on the same page",
        "what": (f"The run chart shows part {OUTLIER_PART} at {OUTLIER_VALUE:.3f} mm, above the USL of 1.250 mm, "
                 f"and its statistics box shows Cpk = {SHOWN_CPK}; the page text says all 96 measurements are "
                 "within 1.15-1.25 mm and the process is capable."),
        "why": "A CTQ dimension failed during the OQ and the report's conclusion contradicts its own data. "
               "The failure only appears inside the chart picture.",
        "found_value": f"{OUTLIER_VALUE:.3f} mm (part {OUTLIER_PART}), Cpk {SHOWN_CPK}",
        "expected_value": "all values <= 1.250 mm, Cpk >= 1.33",
    },
    {
        "id": "E12",
        "severity": "major",
        "category": "data_mismatch",
        "file": OQ_NAME,
        "where": "Page 4, Appendix B, Photo B-1 (mold nameplate) vs. the text on the same page",
        "what": (f"The mold nameplate photo shows MOLD NO. {NAMEPLATE_MOLD} (the old Rev C tool), but the text "
                 f"says the OQ ran on mold {TEXT_MOLD}, the Rev D tool."),
        "why": "The OQ may have been run on the wrong (old) tool, so it may not qualify the Rev D process. "
               "The mismatch only appears inside the photo.",
        "found_value": NAMEPLATE_MOLD,
        "expected_value": TEXT_MOLD,
    },
]


def main() -> None:
    if PACKET.exists():
        shutil.rmtree(PACKET)
    shutil.copytree(SOURCE, PACKET)

    appendix = PdfReader(io.BytesIO(write_pdf([appendix_a(), appendix_b(), appendix_c()])))
    writer = PdfWriter()
    writer.append(PdfReader(SOURCE / OQ_NAME))
    writer.append(appendix)
    with (PACKET / OQ_NAME).open("wb") as f:
        writer.write(f)

    key = json.loads(KEY_IN.read_text(encoding="utf-8"))
    key["packet"] = PACKET.name
    key["planted_errors"] = key["planted_errors"] + NEW_ERRORS
    key["note"] = ("Same as RC-DEMO-7741 plus E11 and E12, which exist only inside pictures on pages 3-4 of "
                   f"{OQ_NAME}. Page 5 (vector inspection layout) is correct and should not be flagged.")
    KEY_OUT.write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for name in ("answer_key.json", "ANSWER_KEY.md", KEY_OUT.name):
        assert not (PACKET / name).exists(), f"answer key leaked into the packet: {name}"
    print(f"wrote {PACKET.relative_to(HERE.parent)} ({len(list(PACKET.iterdir()))} files)")
    print(f"wrote {KEY_OUT.relative_to(HERE.parent)} ({len(key['planted_errors'])} planted errors)")


if __name__ == "__main__":
    main()
