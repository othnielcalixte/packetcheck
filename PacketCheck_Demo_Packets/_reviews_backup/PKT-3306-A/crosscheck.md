# Cross-check: PKT-3306-A

Plain-Python comparisons across documents (no AI). Fact cards from claude:claude-sonnet-5-5. Created 2026-12-01T10:12:04.

**Design record used as reference:** 04_Drawing_3306-1180_RevC.pdf: part number 3306-1180, Rev C, material 316L

**Findings:** 2 critical, 3 major, 1 minor

| ID | Severity | Check | What |
|---|---|---|---|
| X01 | CRITICAL | measurements | 09_Dimensional_Results.xlsx: Thickness S2 = 6.412 is outside 6.3 to 6.4, yet the row is marked PASS. |
| X02 | CRITICAL | deliverables | Training Records - Cell 4 operators (16_Training_Records_Cell4.pdf) is listed in the checklist (Required Y, Submitted Y), but it is not in the packet. Waiting for the reviewer's answer (run `requests`). |
| X03 | MAJOR | part_numbers | 10_Capability_Study.pdf gives part number 3306-1108; the design record uses 3306-1180 (two characters swapped). |
| X04 | MAJOR | revision | 02_PSW_3306-1180.pdf refers to 3306-1180 Rev B; the design record is Rev C. |
| X05 | MAJOR | deliverables | Training Records - Cell 4 operators is listed in the cover letter enclosures, but it is not in the packet. Waiting for the reviewer's answer (run `requests`). |
| X06 | MINOR | deliverables | 16_Training_Records_Cell4.pdf is cited by 03_PPAP_Checklist.xlsx, but it is not in the packet. Waiting for the reviewer's answer (run `requests`). |

## Details

### X01 · CRITICAL · measurements (failed_acceptance_criterion)
- **What:** 09_Dimensional_Results.xlsx: Thickness S2 = 6.412 is outside 6.3 to 6.4, yet the row is marked PASS.
- **Why:** A nonconforming measurement was dispositioned as acceptable. 
- **Basis:** document text
- **Evidence:**
  - `09_Dimensional_Results.xlsx`, sheet Dimensional Results, R9: "6 \| Thickness \| 6.35 ±0.05 \| CMM-04 \| 6.36 \| 6.412 \| 6.34 \| 6.35 \| 6.37 \| PASS"
  - `04_Drawing_3306-1180_RevC.pdf`, page 1: "Thickness 6.35 ±0.05"

### X02 · CRITICAL · deliverables (missing_document)
- **What:** Training Records - Cell 4 operators (16_Training_Records_Cell4.pdf) is listed in the checklist (Required Y, Submitted Y), but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** A required deliverable is missing, so the evidence it should provide can't be reviewed.
- **Basis:** document text
- **Evidence:**
  - `03_PPAP_Checklist.xlsx`, sheet Checklist, R17: "Training Records - Cell 4 operators \| Y \| Y \| 16_Training_Records_Cell4.pdf"

### X03 · MAJOR · part_numbers (data_mismatch)
- **What:** 10_Capability_Study.pdf gives part number 3306-1108; the design record uses 3306-1180 (two characters swapped).
- **Why:** A one-off variant of the part number looks like a typo: the document may not be tied to the part under review, which breaks traceability.
- **Basis:** document text
- **Evidence:**
  - `10_Capability_Study.pdf`, page 1: "3306-1108 (Bracket, Pump Mount)"
  - `04_Drawing_3306-1180_RevC.pdf`, page 1: "3306-1180"

### X04 · MAJOR · revision (revision_mismatch)
- **What:** 02_PSW_3306-1180.pdf refers to 3306-1180 Rev B; the design record is Rev C.
- **Why:** The record is tied to a different revision than the one submitted, so it's unclear whether it covers the changed design.
- **Basis:** fact card (quote verified)
- **Evidence:**
  - `02_PSW_3306-1180.pdf`, page 1: "Engineering drawing change level"

### X05 · MAJOR · deliverables (missing_document)
- **What:** Training Records - Cell 4 operators is listed in the cover letter enclosures, but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** The submission says it includes this document, but it isn't there.
- **Basis:** document text
- **Evidence:**
  - `01_Cover_Letter_CR-2026-1122.docx`, section: Enclosed deliverables: "- Training Records - Cell 4 operators"

### X06 · MINOR · deliverables (missing_document)
- **What:** 16_Training_Records_Cell4.pdf is cited by 03_PPAP_Checklist.xlsx, but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** Another document relies on it, so that part of the packet can't be confirmed without it.
- **Basis:** document text
- **Evidence:**
  - `03_PPAP_Checklist.xlsx`, sheet Checklist, R17: "Training Records - Cell 4 operators \| Y \| Y \| 16_Training_Records_Cell4.pdf"

## Checks run

| Check | Status | Findings | Notes |
|---|---|---|---|
| part_numbers | ran | 1 | reference part number 3306-1180; looked for same-shaped numbers in 15 files |
| revision | ran | 1 | design record 3306-1180 Rev C; change-describing documents skipped |
| material | ran | 0 | required material 316L |
| specs | ran | 0 | 4 drawing characteristics. 07_Control_Plan_3306-1180.xlsx: 4/4 characteristics; 09_Dimensional_Results.xlsx: 4/4 characteristics |
| measurements | ran | 1 | 3 measured rows checked against drawing limits |
| capability | ran | 0 | 4 Cpk/Ppk values vs. requirement 1.33 |
| calibration | ran | 0 | 15_Calibration_Records.pdf: no equipment ID or due date on its card |
| dates | ran | 0 | submission date 2026-11-02 |
| deliverables | ran | 3 | 53 references checked against 15 files; 1 too vague to resolve |
| pfmea_coverage | ran | 0 | flow steps [10, 20, 30, 40, 50, 60, 70, 80, 90]; PFMEA steps [10, 20, 30, 40, 50, 60, 70, 80, 90] |
