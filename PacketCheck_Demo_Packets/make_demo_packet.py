"""
Demo packets for PacketCheck (fictional data, safe for class).

  PKT-3306-A   process-change PPAP with 10 planted errors   -> expected NOT READY
  PKT-3306-B   the same packet with every error fixed       -> expected READY

Folder names are neutral on purpose so the model can't guess the answer from them.
Answer keys are written OUTSIDE the packet folders.
"""
import json
import shutil
from pathlib import Path

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).parent / "out"
BANNER = "SYNTHETIC TEST DOCUMENT - FICTIONAL DATA - NOT A REAL RECORD"
CUSTOMER, SUPPLIER = "Litware Medical", "Proseware Machining"
PN, DESC, CR = "3306-1180", "Bracket, Pump Mount", "CR-2026-1122"

# balloon, name, nominal, lower tol, upper tol, kind ('bi' = +/-, 'max' = one-sided), CTQ, gauge
CHARS = [
    (1, "Overall length", 64.00, -0.10, 0.10, "bi", False, "CMM-04"),
    (2, "Bore diameter", 8.000, 0.000, 0.015, "bi", True, "BG-11"),
    (3, "Hole spacing", 25.00, -0.05, 0.05, "bi", False, "CMM-04"),
    (4, "Flatness", 0.0, 0.0, 0.02, "max", False, "CMM-04"),
    (5, "Bore surface finish Ra (um)", 0.0, 0.0, 0.8, "max", True, "PR-07"),
    (6, "Thickness", 6.35, -0.05, 0.05, "bi", False, "CMM-04"),
]

styles = getSampleStyleSheet()
H1, H2, BODY = styles["Heading1"], styles["Heading2"], styles["BodyText"]
SMALL = styles["BodyText"].clone("small", fontSize=8, textColor=colors.red)
GRID = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F1")),
                   ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                   ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")])


def spec(nom, lo, hi, kind, decimals=2):
    if kind == "max":
        return f"{hi} max"
    if abs(lo) == abs(hi):
        return f"{nom:.{decimals}f} ±{hi:.{decimals}f}"
    return f"{nom:.3f} +{hi:.3f} / -{abs(lo):.3f}"


def build(name: str, clean: bool):
    pkt = OUT / name
    if pkt.exists():
        shutil.rmtree(pkt)
    pkt.mkdir(parents=True)
    key = []

    def plant(eid, severity, category, file, where, what, why, found, expected):
        if not clean:
            key.append(dict(id=eid, severity=severity, category=category, file=file, where=where,
                            what=what, why=why, found_value=found, expected_value=expected))

    def pdf(fname, story):
        def stamp(c, d):
            c.saveState(); c.setFont("Helvetica", 7); c.setFillColor(colors.red)
            c.drawString(0.6 * inch, 0.4 * inch, BANNER)
            c.drawRightString(letter[0] - 0.6 * inch, 0.4 * inch, f"Page {d.page}")
            c.restoreState()
        SimpleDocTemplate(str(pkt / fname), pagesize=letter, topMargin=0.6 * inch, bottomMargin=0.7 * inch,
                          leftMargin=0.6 * inch, rightMargin=0.6 * inch).build(story, onFirstPage=stamp,
                                                                              onLaterPages=stamp)

    def tbl(rows, widths=None):
        t = Table(rows, colWidths=widths, repeatRows=1); t.setStyle(GRID); return t

    def header(title, docno, rev, pn=PN):
        return [Paragraph(BANNER, SMALL), Paragraph(title, H1),
                tbl([["Document", "Doc No.", "Rev", "Part Number", "Supplier"],
                     [title, docno, rev, f"{pn} ({DESC})", SUPPLIER]]), Spacer(1, 10)]

    def xlsx(fname, sheet, info_row, head, rows):
        """Row 1 banner, row 2 info, row 3 headers, data from row 4. Returns first data row number."""
        wb = Workbook(); ws = wb.active; ws.title = sheet
        ws.append([BANNER]); ws["A1"].font = Font(color="FF0000", bold=True)
        ws.append(info_row); ws.append(head)
        for c in ws[3]:
            c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="DCE6F1")
        for r in rows:
            ws.append(r)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col[1:]) + 2, 55)
        wb.save(pkt / fname)

    # ------------------------------------------------------------ 01 cover letter (docx)
    d = Document(); d.styles["Normal"].font.name = "Calibri"; d.styles["Normal"].font.size = Pt(11)
    d.add_paragraph(BANNER).runs[0].bold = True
    d.add_heading(f"PPAP Submission Cover Letter - {CR}", 1)
    for line in [f"To: Supplier Quality Engineering, {CUSTOMER}", f"From: Quality, {SUPPLIER}",
                 "Date: 2026-11-02", f"Subject: PPAP Level 3 for {PN} {DESC}, drawing Rev B to Rev C"]:
        d.add_paragraph(line)
    d.add_heading("Summary of change", 2)
    d.add_paragraph(
        f"Under change request {CR}, machining of {PN} is moving from the manual 3-axis mill M-12 to the "
        "automated 5-axis machining Cell 4 (5X-200) to add capacity and improve bore consistency. "
        f"With this change, drawing {PN} is revised from Rev B to Rev C: the bore diameter is designated "
        "CTQ and the bore surface finish requirement is tightened from Ra 1.6 um to Ra 0.8 um. Material "
        "(316L stainless steel bar) and passivation (ASTM A967) are unchanged.")
    d.add_heading("Enclosed deliverables", 2)
    for e in ["Part Submission Warrant", "PPAP Checklist", f"Drawing {PN} Rev C", "Process Flow Diagram",
              "PFMEA", "Control Plan", "MSA - Bore gauge BG-11", "Dimensional Results", "Capability Study",
              "Material Certification (Heat K44718)", "Passivation Certificate", "OQ Protocol OQ-3306-02",
              "OQ Report OQR-3306-02", "Calibration Records", "Training Records - Cell 4 operators"]:
        d.add_paragraph(e, style="List Bullet")
    d.add_paragraph("Please contact the undersigned with any questions. - Priya Nair, Quality Manager, Proseware Machining")
    d.save(pkt / "01_Cover_Letter_CR-2026-1122.docx")

    # ------------------------------------------------------------ 02 PSW (pdf)
    s = [Paragraph(BANNER, SMALL), Paragraph("Part Submission Warrant", H1),
         tbl([["Field", "Entry"],
              ["Part name", DESC], ["Customer part number", PN],
              ["Engineering drawing change level", "C" if clean else "B"],
              ["Drawing date", "2026-08-18"], ["Submission level", "Level 3"],
              ["Reason for submission", "Change to optional construction / manufacturing process (new 5-axis cell)"],
              ["Organization", SUPPLIER], ["Customer", CUSTOMER]], [2.4 * inch, 4.6 * inch]),
         Spacer(1, 10), Paragraph("Declaration", H2),
         Paragraph("I affirm that the samples represented by this warrant are representative of our parts, were made "
                   "by a process that meets all PPAP requirements, and that all results conform to the drawing.", BODY),
         Spacer(1, 6), tbl([["Authorized signature", "Title", "Date"], ["Priya Nair", "Quality Manager", "2026-11-02"]])]
    pdf("02_PSW_3306-1180.pdf", s)
    plant("F01", "major", "revision_mismatch", "02_PSW_3306-1180.pdf",
          "Page 1, PSW table, row 'Engineering drawing change level'",
          "The PSW declares engineering change level B, but this submission is for drawing Rev C.",
          "The warrant certifies the parts against the old drawing revision, so it does not cover the approved design.",
          "B", "C")

    # ------------------------------------------------------------ 03 checklist (xlsx)
    files = [("Part Submission Warrant", "02_PSW_3306-1180.pdf"),
             ("Design Record (Drawing)", "04_Drawing_3306-1180_RevC.pdf"),
             ("Process Flow Diagram", "05_Process_Flow_3306-1180.pdf"), ("PFMEA", "06_PFMEA_3306-1180.xlsx"),
             ("Control Plan", "07_Control_Plan_3306-1180.xlsx"), ("MSA Studies", "08_MSA_GRR_BG-11.pdf"),
             ("Dimensional Results", "09_Dimensional_Results.xlsx"),
             ("Initial Process Studies (Capability)", "10_Capability_Study.pdf"),
             ("Material Certification", "11_Material_Cert_Heat_K44718.pdf"),
             ("Passivation Certificate", "12_Passivation_Cert.pdf"),
             ("OQ Protocol", "13_OQ_Protocol_OQ-3306-02.pdf"), ("OQ Report", "14_OQ_Report_OQR-3306-02.pdf"),
             ("Calibration Records", "15_Calibration_Records.pdf"),
             ("Training Records - Cell 4 operators", "16_Training_Records_Cell4.pdf")]
    rows = [[el, "Y", "Y", f, ""] for el, f in files]
    rows.append(["Appearance Approval Report", "N", "N/A", "", "No appearance requirement"])
    xlsx("03_PPAP_Checklist.xlsx", "Checklist", [f"PPAP Checklist - {PN} Rev C - {CR}"],
         ["PPAP Element", "Required", "Submitted", "File Reference", "Notes"], rows)
    training_row = 4 + [f for _, f in files].index("16_Training_Records_Cell4.pdf")

    # ------------------------------------------------------------ 04 drawing (pdf)
    s = header("Engineering Drawing", PN, "C")
    s += [Paragraph("Characteristics", H2),
          tbl([["Balloon", "Characteristic", "Requirement (mm unless noted)", "CTQ"]] +
              [[b, n, spec(nom, lo, hi, k, 3 if n == "Bore diameter" else 2), "Yes" if ctq else ""]
               for b, n, nom, lo, hi, k, ctq, _ in CHARS]),
          Spacer(1, 8), Paragraph("Notes", H2)]
    for n in ["1. MATERIAL: 316L STAINLESS STEEL BAR PER ASTM A276.",
              "2. PASSIVATE PER ASTM A967 AFTER MACHINING.",
              "3. CTQ CHARACTERISTICS REQUIRE CPK >= 1.33 AND GAGE R&R < 10% OF TOLERANCE.",
              "4. BREAK ALL SHARP EDGES 0.2 MAX."]:
        s.append(Paragraph(n, BODY))
    s += [Spacer(1, 8), Paragraph("Revision History", H2),
          tbl([["Rev", "Description", "Date"], ["B", "Added edge break note", "2023-05-02"],
               ["C", f"{CR}: bore designated CTQ; bore finish Ra 1.6 to Ra 0.8", "2026-08-18"]])]
    pdf("04_Drawing_3306-1180_RevC.pdf", s)

    # ------------------------------------------------------------ 05 process flow (pdf)
    flow = [("10", "Receive 316L bar stock; verify material certification"), ("20", "Saw cut blanks"),
            ("30", "CNC machining on 5-axis Cell 4 (5X-200), hydraulic fixture HF-3306"),
            ("40", "Deburr and edge break"), ("50", "Passivation (outside process, ASTM A967)"),
            ("60", "Dimensional inspection (CMM-04, bore gauge BG-11)"),
            ("70", "Bore surface finish check (profilometer PR-07)"),
            ("80", "Clean and package"), ("90", "Ship")]
    s = header("Process Flow Diagram", "PFD-3306-1180", "C")
    s.append(tbl([["Step", "Operation"]] + [list(x) for x in flow], [0.7 * inch, 6.0 * inch]))
    pdf("05_Process_Flow_3306-1180.pdf", s)

    # ------------------------------------------------------------ 06 PFMEA (xlsx)
    step30 = ("30 CNC machining - 5-axis Cell 4 (5X-200), hydraulic fixture HF-3306" if clean
              else "30 CNC machining - 3-axis mill M-12, manual vise fixture")
    pf = [["10 Receive bar stock", "Wrong material", "Corrosion / biocompat risk", 9, "Supplier mix-up", 2, "Cert review", 3, 54],
          ["20 Saw cut", "Blank too short", "Scrap", 3, "Stop setting", 3, "First-piece check", 3, 27],
          [step30, "Bore oversize", "Pump misalignment", 8, "Tool wear", 3, "BG-11 check per Control Plan", 3, 72],
          ["40 Deburr", "Sharp edge left", "Handling injury", 6, "Missed edge", 3, "Visual", 5, 90],
          ["50 Passivation", "Incomplete passivation", "Corrosion", 8, "Bath chemistry", 2, "Supplier cert per ASTM A967", 4, 64],
          ["60 Dimensional inspection", "Escape of OOT part", "Nonconforming part shipped", 8, "Gauge error", 2, "MSA, calibration", 3, 48],
          ["70 Surface finish check", "Rough bore not detected", "Seal wear", 7, "Profilometer error", 2, "Calibration", 3, 42],
          ["80 Clean and package", "Contamination", "Customer rejection", 5, "Dirty bags", 2, "Visual", 4, 40],
          ["90 Ship", "Wrong part shipped", "Line stop at customer", 6, "Label mix-up", 2, "Label scan", 3, 36]]
    xlsx("06_PFMEA_3306-1180.xlsx", "PFMEA Rev C", [f"PFMEA - {PN} - Rev C"],
         ["Process Step", "Failure Mode", "Effect", "S", "Cause", "O", "Current Controls", "D", "RPN"], pf)
    plant("F03", "major", "data_mismatch", "06_PFMEA_3306-1180.xlsx",
          "Sheet 'PFMEA Rev C', R6 (process step 30)",
          "PFMEA step 30 still analyzes the old process (3-axis mill M-12, manual vise). The Process Flow and "
          "cover letter say step 30 is now the 5-axis Cell 4 (5X-200) with fixture HF-3306.",
          "The new machining process, which is the whole point of the change, has not been risk-assessed.",
          "3-axis mill M-12", "5-axis Cell 4 (5X-200)")

    # ------------------------------------------------------------ 07 control plan (xlsx)
    cp = []
    for b, n, nom, lo, hi, k, ctq, gauge in CHARS:
        sp = spec(nom, lo, hi, k, 3 if n == "Bore diameter" else 2)
        if n.startswith("Bore surface") and not clean:
            sp = "1.6 max"
        cp.append([f"{b}. {n}", sp, gauge, 5, "Per shift" if not ctq else "Every 10 parts", "Contain, notify Quality"])
    cp.append(["Passivation", "ASTM A967", "Cert review", "Each lot", "Each lot", "Reject lot"])
    xlsx("07_Control_Plan_3306-1180.xlsx", "Control Plan",
         ["Control Plan No.", "CP-3306-1180", "Part Number", PN, "Rev", "C"],
         ["Characteristic", "Specification", "Method / Gauge", "Sample Size", "Frequency", "Reaction Plan"], cp)
    plant("F02", "major", "data_mismatch", "07_Control_Plan_3306-1180.xlsx",
          "Sheet 'Control Plan', R8 ('5. Bore surface finish Ra'), Specification column",
          "The Control Plan checks bore surface finish to Ra 1.6 max. Drawing Rev C (page 1, balloon 5) requires Ra 0.8 max.",
          "Production would accept bores twice as rough as the new drawing allows, which is the exact requirement this change tightened.",
          "1.6 max", "0.8 max")

    # ------------------------------------------------------------ 08 MSA (pdf)
    grr = "7.8%" if clean else "24.6%"
    s = header("Gage R&R Study", "MSA-BG-11-2026", "A")
    s += [Paragraph("Gauge: BG-11 air bore gauge. Characteristic: Bore diameter 8.000 +0.015/-0.000 (CTQ). "
                    "Study date: 2026-09-08. 3 appraisers x 10 parts x 3 trials.", BODY),
          Paragraph("Acceptance criterion (drawing note 3): %GR&R must be less than 10% of tolerance for CTQ characteristics.", BODY),
          Spacer(1, 6),
          tbl([["Metric", "Result", "Status"], ["%GR&R (of tolerance)", grr, "PASS"],
               ["Number of distinct categories (ndc)", "6", "PASS"]]),
          Spacer(1, 6), Paragraph("Conclusion: BG-11 is acceptable for measuring the bore diameter.", BODY)]
    pdf("08_MSA_GRR_BG-11.pdf", s)
    plant("F04", "critical", "failed_acceptance_criterion", "08_MSA_GRR_BG-11.pdf",
          "Page 1, results table row '%GR&R (of tolerance)' and the Conclusion",
          "%GR&R is 24.6%, but the study's own criterion is < 10% for CTQ characteristics. It is still marked PASS and concluded acceptable.",
          "The bore gauge is not proven capable, so every bore measurement in the packet (dimensional, capability, OQ) is questionable.",
          "24.6% PASS", "< 10%")

    # ------------------------------------------------------------ 09 dimensional results (xlsx)
    samples = {"Overall length": [64.02, 63.98, 64.01, 64.00, 63.99],
               "Bore diameter": [8.006, 8.009, 8.007, 8.010, 8.008],
               "Hole spacing": [25.01, 24.99, 25.00, 25.02, 24.99],
               "Flatness": [0.011, 0.009, 0.013, 0.010, 0.012],
               "Bore surface finish Ra (um)": [0.52, 0.61, 0.48, 0.57, 0.55],
               "Thickness": [6.36, 6.392 if clean else 6.412, 6.34, 6.35, 6.37]}
    dim = []
    for b, n, nom, lo, hi, k, ctq, gauge in CHARS:
        req = spec(nom, lo, hi, k, 3 if n == "Bore diameter" else 2)
        dim.append([b, n, req, gauge] + samples[n] + ["PASS"])
    xlsx("09_Dimensional_Results.xlsx", "Dimensional Results",
         ["Drawing", f"{PN} Rev C", "Inspection date", "2026-09-22", "Inspector", "L. Moreno"],
         ["Balloon", "Characteristic", "Requirement", "Gauge", "S1", "S2", "S3", "S4", "S5", "Result"], dim)
    plant("F05", "critical", "failed_acceptance_criterion", "09_Dimensional_Results.xlsx",
          "Sheet 'Dimensional Results', R9 (balloon 6 'Thickness'), column S2",
          "Thickness sample S2 = 6.412 mm is above the 6.40 mm maximum (6.35 ±0.05), yet the row is marked PASS.",
          "An out-of-tolerance part was recorded as conforming.",
          "6.412 / PASS", "<= 6.40 or FAIL")

    # ------------------------------------------------------------ 10 capability (pdf)
    cap = [("Overall length", 64.004, 0.016, 63.90, 64.10), ("Bore diameter", 8.0075, 0.0015, 8.000, 8.015),
           ("Hole spacing", 24.998, 0.008, 24.95, 25.05), ("Thickness", 6.352, 0.010, 6.30, 6.40),
           ("Bore surface finish Ra (um), one-sided", 0.56, 0.050, None, 0.8)]
    cpk = lambda m, sd, lsl, usl: (usl - m) / (3 * sd) if lsl is None else min(usl - m, m - lsl) / (3 * sd)
    cap_rows = [[c, "125", f"{m:.4f}".rstrip("0"), f"{sd:.4f}", f"{cpk(m, sd, lsl, usl):.2f}"]
                for c, m, sd, lsl, usl in cap]
    s = header("Initial Process Capability Study", "CAP-3306-1180", "A", pn=PN if clean else "3306-1108")
    s += [Paragraph("Run 2026-09-24 to 2026-09-26 on 5-axis Cell 4 (5X-200). 25 subgroups of 5 (n = 125). "
                    "Measured with CMM-04, BG-11 and PR-07. Requirement: Cpk >= 1.33.", BODY), Spacer(1, 6),
          tbl([["Characteristic", "n", "Mean (mm)", "Std Dev (mm)", "Cpk"]] + cap_rows),
          Spacer(1, 6), Paragraph("Conclusion: all characteristics meet Cpk >= 1.33. The process is capable.", BODY)]
    pdf("10_Capability_Study.pdf", s)
    plant("F06", "major", "data_mismatch", "10_Capability_Study.pdf",
          "Page 1, document header table, 'Part Number' column",
          "The capability study is identified as part 3306-1108. Every other document uses 3306-1180 (last digits transposed).",
          "The study is not traceable to the part under review; it may belong to a different part.",
          "3306-1108", "3306-1180")

    # ------------------------------------------------------------ 11 material cert (pdf)
    s = [Paragraph(BANNER, SMALL), Paragraph("Mill Test Certificate", H1),
         tbl([["Product", "Specification", "Heat", "Size", "Date"],
              ["316L stainless steel bar", "ASTM A276", "K44718", "Dia 25 mm", "2026-08-30"]]), Spacer(1, 8),
         tbl([["Element", "Requirement (%)", "Result (%)"], ["C", "0.030 max", "0.021"], ["Cr", "16.0 - 18.0", "17.2"],
              ["Ni", "10.0 - 14.0", "12.1"], ["Mo", "2.0 - 3.0", "2.3"]]), Spacer(1, 6),
         Paragraph("We certify the material conforms to ASTM A276 316L.", BODY)]
    pdf("11_Material_Cert_Heat_K44718.pdf", s)

    # ------------------------------------------------------------ 12 passivation cert (pdf)
    std = "ASTM A967 (Nitric 2)" if clean else "ASTM A380"
    s = [Paragraph(BANNER, SMALL), Paragraph("Certificate of Passivation", H1),
         tbl([["Customer", "Part Number", "Quantity", "Process Date", "Specification"],
              [SUPPLIER, PN, "400", "2026-09-20", std]]), Spacer(1, 8),
         Paragraph("Parts were cleaned, passivated and tested (water immersion, 24 h) with no rust observed.", BODY)]
    pdf("12_Passivation_Cert.pdf", s)
    plant("F07", "major", "data_mismatch", "12_Passivation_Cert.pdf",
          "Page 1, certificate table, 'Specification' column",
          "Parts were passivated per ASTM A380. Drawing Rev C note 2 and the Control Plan require ASTM A967.",
          "The parts were processed to a different specification than the drawing calls for.",
          "ASTM A380", "ASTM A967")

    # ------------------------------------------------------------ 13 OQ protocol (pdf)
    s = header("Operational Qualification Protocol", "OQ-3306-02", "A")
    s += [Paragraph("1. Purpose", H2),
          Paragraph(f"Demonstrate that 5-axis Cell 4 (5X-200) produces {PN} Rev C parts conforming to the drawing "
                    "at the low, nominal and high limits of the machining window.", BODY),
          Paragraph("2. Equipment", H2),
          Paragraph("5X-200 (Cell 4); fixture HF-3306; CMM-04; bore gauge BG-11; profilometer PR-07. "
                    "All measuring equipment must be in calibration on the execution dates.", BODY),
          Paragraph("3. Runs", H2),
          tbl([["Run", "Spindle (rpm)", "Feed (mm/min)", "Parts"], ["Low", "6000", "400", "30"],
               ["Nominal", "8000", "600", "30"], ["High", "10000", "800", "30"]]),
          Paragraph("4. Acceptance criteria", H2),
          Paragraph("All 90 parts meet every drawing characteristic, including bore surface finish Ra 0.8 max.", BODY)]
    pdf("13_OQ_Protocol_OQ-3306-02.pdf", s)

    # ------------------------------------------------------------ 14 OQ report (pdf)
    qa_date = "2026-10-22" if clean else "2026-10-12"
    s = header("Operational Qualification Report", "OQR-3306-02", "A")
    s += [Paragraph("Executed per OQ-3306-02 on 2026-10-14 and 2026-10-15 on 5X-200 (Cell 4). Measurements on "
                    "CMM-04, BG-11 and profilometer PR-07.", BODY), Spacer(1, 6),
          tbl([["Run", "Parts", "Dimensional", "Bore finish (Ra max found)"], ["Low", "30", "All conform", "0.66"],
               ["Nominal", "30", "All conform", "0.58"], ["High", "30", "All conform", "0.71"]]),
          Spacer(1, 6), Paragraph("Conclusion: all OQ acceptance criteria were met.", BODY),
          PageBreak(), Paragraph("Approvals", H2),
          tbl([["Role", "Name", "Signature", "Date"],
               ["Prepared by (Manufacturing Engineering)", "T. Okoye", "T. Okoye", "2026-10-20"],
               ["Reviewed by (Engineering)", "S. Lindqvist", "S. Lindqvist", "2026-10-21"],
               ["Approved by (Quality Assurance)", "R. Haddad", "R. Haddad", qa_date]])]
    pdf("14_OQ_Report_OQR-3306-02.pdf", s)
    plant("F08", "major", "missing_approval", "14_OQ_Report_OQR-3306-02.pdf",
          "Page 2, Approvals table, row 'Approved by (Quality Assurance)'",
          "QA approval is dated 2026-10-12, two days BEFORE the OQ was executed (2026-10-14 to 10-15) and before it was prepared (2026-10-20).",
          "A report cannot be approved before the work exists; the approval record is not credible.",
          "2026-10-12", "on or after 2026-10-21")

    # ------------------------------------------------------------ 15 calibration (pdf)
    pr07 = ("2026-04-30", "2027-04-30") if clean else ("2025-09-30", "2026-09-30")
    s = [Paragraph(BANNER, SMALL), Paragraph("Calibration Records - Measuring Equipment", H1),
         tbl([["Asset ID", "Description", "Calibrated", "Due", "Result"],
              ["CMM-04", "Bridge CMM", "2026-03-01", "2027-03-01", "In tolerance"],
              ["BG-11", "Air bore gauge 8 mm", "2026-01-15", "2027-01-15", "In tolerance"],
              ["PR-07", "Surface profilometer", pr07[0], pr07[1], "In tolerance"]])]
    pdf("15_Calibration_Records.pdf", s)
    plant("F09", "major", "data_mismatch", "15_Calibration_Records.pdf",
          "Page 1, row 'PR-07' (due 2026-09-30) vs 14_OQ_Report_OQR-3306-02.pdf page 1 (PR-07 used 2026-10-14/15)",
          "Profilometer PR-07 was used for the OQ bore-finish results on 2026-10-14/15, but its calibration expired on 2026-09-30.",
          "The OQ surface-finish data (the newly tightened requirement) came from an out-of-calibration instrument.",
          "Due 2026-09-30, used 2026-10-14", "Calibration current on use date")

    # ------------------------------------------------------------ 16 training (clean only)
    if clean:
        s = [Paragraph(BANNER, SMALL), Paragraph("Training Records - Cell 4 Operators", H1),
             tbl([["Operator", "Training", "Work Instruction", "Date", "Trainer"],
                  ["J. Alvarez", "5-axis Cell 4 operation", "WI-3306-30 Rev C", "2026-09-10", "T. Okoye"],
                  ["K. Brooks", "5-axis Cell 4 operation", "WI-3306-30 Rev C", "2026-09-10", "T. Okoye"]])]
        pdf("16_Training_Records_Cell4.pdf", s)
    plant("F10", "critical", "missing_document", "03_PPAP_Checklist.xlsx",
          f"Sheet 'Checklist', R{training_row} 'Training Records - Cell 4 operators' (file 16_Training_Records_Cell4.pdf); also in cover letter enclosures",
          "Training records for the new Cell 4 operators are marked Required = Y and Submitted = Y, but the file is not in the packet.",
          "There is no evidence the operators running the new process were trained on it.",
          "File not present", "16_Training_Records_Cell4.pdf in packet")

    return pkt, key


if __name__ == "__main__":
    a_dir, a_key = build("PKT-3306-A", clean=False)
    b_dir, b_key = build("PKT-3306-B", clean=True)
    keys = {"PKT-3306-A": a_key, "PKT-3306-B": b_key}
    for name, key in keys.items():
        verdict = "NOT READY" if key else "READY"
        (OUT / f"answer_key_{name}.json").write_text(json.dumps(
            {"packet": name, "expected_verdict": verdict, "planted_errors": sorted(key, key=lambda k: k["id"])},
            indent=2, ensure_ascii=False), encoding="utf-8")
    print({k: len(v) for k, v in keys.items()}, [p.name for p in sorted(a_dir.iterdir())])
