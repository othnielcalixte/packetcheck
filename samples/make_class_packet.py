"""
Build the class demo packets (fictional data, safe to show):

  PKT-5520-A   pill-bottle cap material change, 8 files, 7 planted errors  -> expected NOT READY
  PKT-5520-B   the same packet with every error fixed, 9 files              -> expected READY

The story, in one breath: Northwind Closures makes a child-resistant pill-bottle cap
(part 5520-0410) for Contoso Medical. Their plastic, polypropylene PP-110, was discontinued,
so they switch to PP-120 and send this packet to prove the cap is still as good.

Answer keys go NEXT TO the packets (samples/answer_key_PKT-5520-A.json / -B.json), never inside.
Folder names are neutral on purpose, so the model can't guess the answer from them.

Needs only what the project already uses: python-docx, openpyxl, pypdf (+ the small PDF writer
in make_mixed_packet.py). Run from the project folder:
    .venv/bin/python samples/make_class_packet.py      (Windows: .venv\\Scripts\\python samples\\make_class_packet.py)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Font

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_mixed_packet import Page, write_pdf  # noqa: E402  (tiny PDF writer, no extra package)

BANNER = "SYNTHETIC TEST DOCUMENT - FICTIONAL DATA - NOT A REAL RECORD"
PN, DESC, CR = "5520-0410", "Cap, Child-Resistant, 38 mm", "CR-2026-0911"
CUSTOMER, SUPPLIER = "Contoso Medical", "Northwind Closures"
OLD, NEW = "PP-110", "PP-120"
LOT = "L-4471"

# balloon, characteristic, nominal, tolerance, CTQ, lower, upper
CHARS = [
    (1, "Outer diameter", "38.00", "±0.20", True),
    (2, "Cap height", "15.50", "±0.15", False),
    (3, "Wall thickness", "1.00", "±0.10", True),
    (4, "Thread pitch", "3.00", "±0.05", False),
]
FILES = {
    "cover": f"01_Cover_Letter_{CR}.docx",
    "check": "02_PPAP_Checklist.xlsx",
    "draw": f"03_Drawing_{PN}_RevB.pdf",
    "cp": f"04_Control_Plan_{PN}.xlsx",
    "dim": "05_Dimensional_Results.xlsx",
    "cert": f"06_Material_Cert_Lot_{LOT}.pdf",
    "cal": "07_Calibration_Cert_CAL-07.pdf",
    "caltq": "08_Calibration_Cert_TQ-03.pdf",
    "torque": "09_Torque_Test_Report_TR-0410.pdf",
    "cap": f"10_Capability_Study_{PN}.pdf",
}


# ------------------------------------------------------------------ PDF helpers
def pdf_page(title: str, doc_no: str, rev: str) -> tuple[Page, float]:
    p = Page()
    p.text(72, 760, BANNER, 8)
    p.text(500, 760, "Page 1", 8)
    p.text(72, 724, title, 16, bold=True)
    y = 700
    for label, value in (("Document No.", doc_no), ("Rev", rev), ("Part Number", f"{PN} ({DESC})"),
                         ("Supplier", SUPPLIER)):
        p.text(72, y, label, 10, bold=True)
        p.text(180, y, value, 10)
        y -= 15
    return p, y - 12


def table(p: Page, y: float, rows: list[list[str]], cols: list[float], head: bool = True) -> float:
    """Rows as text at fixed column positions, one PDF line per row (reads back as one line)."""
    for i, row in enumerate(rows):
        p.text(72, y, " | ".join(row), 9.5, bold=head and i == 0)
        y -= 14
    p.line(72, y + 8, 540, y + 8, 0.4)
    return y - 10


def heading(p: Page, y: float, text: str) -> float:
    p.text(72, y, text, 12, bold=True)
    return y - 18


def sign_block(p: Page, y: float, rows: list[tuple[str, str, str]]) -> float:
    y = heading(p, y, "Approvals")
    return table(p, y, [["Role", "Name", "Signature", "Date"]] +
                 [[role, name, name if name else "", date] for role, name, date in rows], [])


def save_pdf(pages: list[Page], path: Path) -> None:
    path.write_bytes(write_pdf(pages))


# ------------------------------------------------------------------ the documents
def cover_letter(path: Path, files_listed: list[str]) -> None:
    d = Document()
    d.add_paragraph(BANNER)
    d.add_heading(f"PPAP Submission Cover Letter - {CR}", 1)
    for line in (f"To: Supplier Quality, {CUSTOMER}", f"From: Quality Engineering, {SUPPLIER}",
                 "Date: 2026-11-02", f"Subject: PPAP Level 3 submission for {PN} {DESC}, Rev A to Rev B"):
        d.add_paragraph(line)
    d.add_heading("Summary of change", 2)
    d.add_paragraph(
        f"{SUPPLIER} is submitting this PPAP for change request {CR}. On 2026-06-15 our resin supplier "
        f"discontinued polypropylene grade {OLD}, the material specified for cap {PN} Rev A. We are "
        f"qualifying the replacement grade {NEW}, a drug-contact polypropylene with the same stiffness and "
        f"melt flow. Drawing {PN} was revised from Rev A to Rev B to update the material callout to {NEW}. "
        "No dimensional, tooling or process changes are included. Production stays on Press 3 with mold M-0410-2.")
    d.add_heading("Enclosed deliverables", 2)
    for item in files_listed:
        d.add_paragraph(item, style="List Bullet")
    d.add_paragraph("We request approval of this submission. Please contact the undersigned with questions.")
    d.add_paragraph(f"Priya Raman, Quality Manager, {SUPPLIER}. Signed: Priya Raman, 2026-11-02")
    d.save(path)


def checklist(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Checklist"
    rows = [
        [BANNER],
        [f"PPAP Checklist - {PN} Rev B - {CR}"],
        ["PPAP Element", "Required", "Submitted", "File Reference", "Notes"],
        ["Cover Letter / Part Submission Warrant", "Y", "Y", FILES["cover"], ""],
        ["Design Record (Drawing)", "Y", "Y", FILES["draw"], "Rev B"],
        ["Control Plan", "Y", "Y", FILES["cp"], ""],
        ["Dimensional Results", "Y", "Y", FILES["dim"], ""],
        ["Initial Process Studies (Capability)", "Y", "Y", FILES["cap"], "Cpk >= 1.33 required for CTQ"],
        ["Material Certification", "Y", "Y", FILES["cert"], f"Must show {NEW}"],
        ["Calibration Records (caliper)", "Y", "Y", FILES["cal"], "Caliper CAL-07"],
        ["Calibration Records (torque tester)", "Y", "Y", FILES["caltq"], "Torque tester TQ-03"],
        ["Performance Test (Removal Torque)", "Y", "Y", FILES["torque"], "10.0 to 20.0 in-lb"],
        ["Process Flow / PFMEA", "N", "N/A", "", "Not affected: same process, same mold, same press"],
        ["MSA Studies", "N", "N/A", "", "No new gages; existing studies on file"],
        ["Appearance Approval Report", "N", "N/A", "", "Colour unchanged (white)"],
        [],
        ["Prepared by", "Priya Raman", "2026-11-02"],
    ]
    for r in rows:
        ws.append(r)
    ws["A3"].font = Font(bold=True)
    wb.save(path)


def drawing(path: Path) -> None:
    p, y = pdf_page("Engineering Drawing", PN, "B")
    y = heading(p, y, "Characteristics")
    y = table(p, y, [["Balloon", "Characteristic", "Nominal (mm)", "Tolerance", "CTQ"]] +
              [[str(b), name, nom, tol, "Yes" if ctq else ""] for b, name, nom, tol, ctq in CHARS], [])
    y = heading(p, y, "Notes")
    for n in (f"1. MATERIAL: {NEW} POLYPROPYLENE, WHITE, DRUG-CONTACT GRADE.",
              "2. ALL DIMENSIONS IN MILLIMETERS.",
              "3. CTQ = CRITICAL TO QUALITY. CPK >= 1.33 REQUIRED FOR CTQ CHARACTERISTICS.",
              "4. REMOVAL TORQUE 10.0 TO 20.0 IN-LB (CHILD-RESISTANT, SENIOR-FRIENDLY)."):
        p.text(72, y, n, 9.5)
        y -= 14
    y = heading(p, y - 10, "Revision History")
    table(p, y, [["Rev", "Description", "Date", "Approved"],
                 ["A", "Initial release", "2023-05-10", "L. Moreno"],
                 ["B", f"{CR}: material changed from {OLD} to {NEW}", "2026-08-14", "L. Moreno"]], [])
    save_pdf([p], path)


def control_plan(path: Path, pn_shown: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Control Plan"
    ws.append([BANNER])
    ws.append(["Control Plan No.", f"CP-{PN}", "Part Number", pn_shown, "Rev", "B"])
    ws.append(["Characteristic", "Specification", "Measurement Method", "Sample Size", "Frequency", "Reaction Plan"])
    for b, name, nom, tol, _ in CHARS:
        ws.append([f"{b}. {name}", f"{nom} {tol}", "Caliper CAL-07", 5, "Per shift", "Quarantine, notify QE"])
    ws.append(["Removal torque", "10.0 to 20.0 in-lb", "Torque tester TQ-03", 10, "Per shift", "Quarantine, notify QE"])
    ws.append(["Material grade", NEW, "Cert review", "Each lot", "Each lot", "Reject lot"])
    ws.append([])
    ws.append(["Approved by", "Priya Raman", "2026-10-28"])
    wb.save(path)


def dimensional(path: Path, od_s3: float) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Dimensional Results"
    ws.append([BANNER])
    ws.append(["Drawing", f"{PN} Rev B", "Inspection Date", "2026-10-20", "Gage", "CAL-07", "Material Lot", LOT])
    ws.append(["Balloon", "Characteristic", "Nominal", "Tolerance", "S1", "S2", "S3", "S4", "S5", "Result"])
    data = {
        1: [38.05, 37.96, od_s3, 38.11, 37.98],
        2: [15.52, 15.47, 15.55, 15.49, 15.51],
        3: [1.02, 0.98, 1.01, 1.03, 0.99],
        4: [3.01, 2.99, 3.00, 3.02, 2.98],
    }
    for b, name, nom, tol, _ in CHARS:
        ws.append([b, name, float(nom), tol, *data[b], "ACCEPT"])
    ws.append([])
    ws.append(["Inspected by", "Tom Becker", "2026-10-20", "Reviewed by", "Priya Raman", "2026-10-21"])
    wb.save(path)


def material_cert(path: Path, grade: str) -> None:
    p = Page()
    p.text(72, 760, BANNER, 8)
    p.text(500, 760, "Page 1", 8)
    p.text(72, 724, "Certificate of Analysis", 16, bold=True)
    p.text(72, 704, "Fabrikam Polymers Inc., Resin Plant 2 - Certificate No. COA-2026-08817", 10)
    y = table(p, 680, [["Product", "Grade", "Lot", "Manufacture Date", "Ship To"],
                       ["Polypropylene resin, white", grade, LOT, "2026-09-02", SUPPLIER]], [])
    y = table(p, y, [["Property", "Method", "Spec", "Result"],
                     ["Melt flow rate (g/10 min)", "ISO 1133", "10 - 14", "12.1"],
                     ["Flexural modulus (MPa)", "ISO 178", ">= 1400", "1520"],
                     ["Density (g/cm3)", "ISO 1183", "0.900 - 0.910", "0.905"],
                     ["Drug-contact compliance", "USP <661.1>", "Pass", "Pass"]], [])
    p.text(72, y, "We certify the above lot conforms to the stated specifications.", 10)
    p.text(72, y - 22, "Quality Manager: Elena Ruiz    Signed: Elena Ruiz    Date: 2026-09-03", 10)
    save_pdf([p], path)


def calibration_cert(path: Path, asset: str, desc: str, dates: tuple[str, str], cert_no: str) -> None:
    p = Page()
    p.text(72, 760, BANNER, 8)
    p.text(500, 760, "Page 1", 8)
    p.text(72, 724, "Calibration Certificate", 16, bold=True)
    p.text(72, 704, f"Litware Metrology Lab (ISO/IEC 17025 accredited) - Certificate No. {cert_no}", 10)
    y = table(p, 680, [["Asset ID", "Description", "Calibration Date", "Calibration Due", "Result"],
                       [asset, desc, dates[0], dates[1], "In tolerance"]], [])
    p.text(72, y, "Calibrated using traceable reference standards. Owner: " + SUPPLIER + ".", 10)
    p.text(72, y - 22, "Technician: Sam Ortiz    Signed: Sam Ortiz    Date: " + dates[0], 10)
    save_pdf([p], path)


def torque_report(path: Path, s4: float, qa_signed: bool) -> None:
    p, y = pdf_page("Removal Torque Test Report", "TR-0410", "A")
    y = p.paragraph(72, y, (
        f"Test of removal torque for cap {PN} Rev B molded from {NEW} lot {LOT} on Press 3, mold M-0410-2, "
        "on torque tester TQ-03, executed 2026-10-22. Requirement (drawing note 4): "
        "removal torque 10.0 to 20.0 in-lb, so the cap is hard for a child to open and still easy for an adult."),
        width_chars=100, size=9.5)
    values = [14.2, 15.1, 13.8, s4, 16.0, 14.9, 15.6, 13.5, 15.3, 14.7]
    y = table(p, y, [["Sample", "Removal torque (in-lb)", "Result"]] +
              [[str(i), f"{v:.1f}", "PASS"] for i, v in enumerate(values, 1)], [])
    p.text(72, y, "Conclusion: All 10 caps meet the removal torque requirement of 10.0 to 20.0 in-lb.", 10, bold=True)
    sign_block(p, y - 30, [("Performed by (Lab)", "Tom Becker", "2026-10-22"),
                           ("Reviewed by (Engineering)", "Ana Silva", "2026-10-23"),
                           ("Approved by (Quality Assurance)", "Priya Raman" if qa_signed else "",
                            "2026-10-24" if qa_signed else "")])
    save_pdf([p], path)


def capability(path: Path) -> None:
    p, y = pdf_page("Initial Process Capability Study", "CS-0410", "A")
    y = p.paragraph(72, y, (
        f"30 consecutive caps from {NEW} lot {LOT}, Press 3, mold M-0410-2, molded 2026-10-12 and measured "
        "on CAL-07. Requirement per drawing note 3: Cpk >= 1.33 for CTQ characteristics."), width_chars=100, size=9.5)
    y = table(p, y, [["Characteristic", "n", "Mean", "Std Dev", "Cpk"],
                     ["Outer diameter", "30", "38.030", "0.031", "1.83"],
                     ["Wall thickness", "30", "1.010", "0.016", "1.88"]], [])
    p.text(72, y, "Conclusion: Both CTQ characteristics meet the Cpk >= 1.33 requirement.", 10, bold=True)
    sign_block(p, y - 30, [("Prepared by (Engineering)", "Ana Silva", "2026-10-26"),
                           ("Approved by (Quality Assurance)", "Priya Raman", "2026-10-27")])
    save_pdf([p], path)


# ------------------------------------------------------------------ answer keys
ERRORS = [
    {"id": "E01", "severity": "major", "category": "data_mismatch", "file": FILES["cp"],
     "where": "Sheet 'Control Plan', header row, 'Part Number' cell (D2)",
     "what": f"The control plan header lists part number 5520-0401; every other document uses {PN} (last two digits swapped).",
     "why": "The control plan may not be controlling the right part.",
     "found_value": "5520-0401", "expected_value": PN},
    {"id": "E02", "severity": "critical", "category": "data_mismatch", "file": FILES["cert"],
     "where": "Page 1, product table, 'Grade' column",
     "what": f"The material cert for lot {LOT} shows grade {OLD}, the discontinued plastic. The drawing and cover letter require {NEW}.",
     "why": "The whole change is the plastic switch; this cert proves the OLD plastic was used.",
     "found_value": OLD, "expected_value": NEW},
    {"id": "E03", "severity": "critical", "category": "failed_acceptance_criterion", "file": FILES["dim"],
     "where": "Sheet 'Dimensional Results', row balloon 1 'Outer diameter', column S3",
     "what": "Outer diameter sample S3 = 38.27 mm is above the maximum of 38.20 (38.00 ±0.20), yet the row is marked ACCEPT.",
     "why": "A CTQ dimension is out of tolerance and was accepted anyway; a cap this size may not seal the bottle.",
     "found_value": "38.27 / ACCEPT", "expected_value": "<= 38.20 or REJECT"},
    {"id": "E04", "severity": "major", "category": "data_mismatch", "file": FILES["dim"],
     "where": f"Row 2 (inspected 2026-10-20 with CAL-07) vs {FILES['cal']} (CAL-07 calibration due 2026-10-01)",
     "what": "The parts were measured on 2026-10-20 with caliper CAL-07, but its calibration expired on 2026-10-01.",
     "why": "Measurements from an out-of-calibration gage are not valid evidence.",
     "found_value": "Inspected 2026-10-20, cal due 2026-10-01", "expected_value": "Calibration current at inspection"},
    {"id": "E05", "severity": "critical", "category": "missing_document", "file": FILES["check"],
     "where": f"Sheet 'Checklist', row 'Initial Process Studies (Capability)' ({FILES['cap']}); also in the cover letter enclosures",
     "what": "The capability study is marked Required = Y and Submitted = Y, but the file is not in the packet.",
     "why": "There is no proof the process makes good caps consistently.",
     "found_value": "File not present", "expected_value": f"{FILES['cap']} in packet"},
    {"id": "E06", "severity": "major", "category": "failed_acceptance_criterion", "file": FILES["torque"],
     "where": "Page 1, results table, sample 4",
     "what": "Sample 4 removal torque is 23.1 in-lb, above the 20.0 maximum, but it is marked PASS and the conclusion says all 10 caps pass.",
     "why": "A cap that needs too much force may be too hard for older patients to open.",
     "found_value": "23.1 in-lb / PASS", "expected_value": "<= 20.0 in-lb or FAIL"},
    {"id": "E07", "severity": "major", "category": "missing_approval", "file": FILES["torque"],
     "where": "Page 1, Approvals table, row 'Approved by (Quality Assurance)'",
     "what": "The QA approval row of the torque test report is blank (no name, signature or date).",
     "why": "An unapproved test report is not an effective record.",
     "found_value": "blank", "expected_value": "QA name, signature, date"},
]


def build(folder: Path, broken: bool) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    listed = ["PPAP Checklist", f"Drawing {PN} Rev B", "Control Plan", "Dimensional Results",
              "Capability Study", f"Material Certification (Lot {LOT})",
              "Calibration Certificate CAL-07", "Calibration Certificate TQ-03", "Removal Torque Test Report TR-0410"]
    cover_letter(folder / FILES["cover"], listed)
    checklist(folder / FILES["check"])
    drawing(folder / FILES["draw"])
    control_plan(folder / FILES["cp"], "5520-0401" if broken else PN)
    dimensional(folder / FILES["dim"], 38.27 if broken else 38.12)
    material_cert(folder / FILES["cert"], OLD if broken else NEW)
    calibration_cert(folder / FILES["cal"], "CAL-07", "Digital caliper, 0-150 mm",
                     ("2025-10-01", "2026-10-01") if broken else ("2026-09-15", "2027-09-15"), "LML-26-3390")
    calibration_cert(folder / FILES["caltq"], "TQ-03", "Cap torque tester, 0-50 in-lb",
                     ("2026-03-01", "2027-03-01"), "LML-26-1172")
    torque_report(folder / FILES["torque"], 23.1 if broken else 16.8, qa_signed=not broken)
    if not broken:
        capability(folder / FILES["cap"])


def main() -> None:
    a, b = HERE / "PKT-5520-A", HERE / "PKT-5520-B"
    build(a, broken=True)
    build(b, broken=False)
    keys = {a: {"packet": a.name, "expected_verdict": "NOT READY", "planted_errors": ERRORS},
            b: {"packet": b.name, "expected_verdict": "READY", "planted_errors": []}}
    for folder, key in keys.items():
        out = HERE / f"answer_key_{folder.name}.json"
        out.write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        assert not any(p.name.startswith(("answer_key", "ANSWER_KEY")) for p in folder.iterdir())
        print(f"wrote {folder.name}: {len(list(folder.iterdir()))} files, key {out.name} "
              f"({len(key['planted_errors'])} planted errors, expected {key['expected_verdict']})")


if __name__ == "__main__":
    main()
