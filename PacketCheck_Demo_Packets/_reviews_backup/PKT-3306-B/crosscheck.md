# Cross-check: PKT-3306-B

Plain-Python comparisons across documents (no AI). Fact cards from claude:claude-sonnet-5-5. Created 2026-12-01T10:09:43.

**Design record used as reference:** 04_Drawing_3306-1180_RevC.pdf: part number 3306-1180, Rev C, material 316L

**Findings:** 1 minor

| ID | Severity | Check | What |
|---|---|---|---|
| X01 | MINOR | deliverables | WI-3306-30 Rev C is cited by 16_Training_Records_Cell4.pdf, but it is not in the packet. Waiting for the reviewer's answer (run `requests`). |

## Details

### X01 · MINOR · deliverables (missing_document)
- **What:** WI-3306-30 Rev C is cited by 16_Training_Records_Cell4.pdf, but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** Another document relies on it, so that part of the packet can't be confirmed without it.
- **Basis:** document text
- **Evidence:**
  - `16_Training_Records_Cell4.pdf`, page 1: "WI-3306-30 Rev C"

## Checks run

| Check | Status | Findings | Notes |
|---|---|---|---|
| part_numbers | ran | 0 | reference part number 3306-1180; looked for same-shaped numbers in 16 files |
| revision | ran | 0 | design record 3306-1180 Rev C; change-describing documents skipped |
| material | ran | 0 | required material 316L |
| specs | ran | 0 | 4 drawing characteristics. 07_Control_Plan_3306-1180.xlsx: 4/4 characteristics; 09_Dimensional_Results.xlsx: 4/4 characteristics |
| measurements | ran | 0 | 3 measured rows checked against drawing limits |
| capability | ran | 0 | 4 Cpk/Ppk values vs. requirement 1.33 |
| calibration | ran | 0 | BG-11 due 2027-03-01; CMM-04 due 2027-03-01; PR-07 due 2027-03-01 |
| dates | ran | 0 | submission date 2026-11-02 |
| deliverables | ran | 1 | 56 references checked against 16 files; 1 too vague to resolve |
| pfmea_coverage | ran | 0 | flow steps [10, 20, 30, 40, 50, 60, 70, 80, 90]; PFMEA steps [10, 20, 30, 40, 50, 60, 70, 80, 90] |
