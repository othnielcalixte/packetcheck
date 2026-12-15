# Answer Key - RC-DEMO-7741 (synthetic)

Keep this file OUTSIDE the packet folder so the tool never reads it.

**Expected verdict: NOT READY** (5 critical-or-major blockers at minimum).

| ID | Severity | Category | File | Where | What | Why |
|---|---|---|---|---|---|---|
| E01 | major | data_mismatch | 06_Control_Plan_7741-0215.xlsx | Sheet 'Control Plan', header row, 'Part Number' cell (D2) | Control Plan header lists part number 7741-0251; every other document uses 7741-0215 (digits transposed). | The control plan does not identify the part under review, so it may not be controlling the right part. |
| E02 | major | data_mismatch | 06_Control_Plan_7741-0215.xlsx | Sheet 'Control Plan', row '3. Wall thickness', Specification column | Control Plan wall thickness spec is 1.20 ±0.10, but Drawing Rev D specifies 1.20 ±0.05 (03_Drawing, page 1, balloon 3). | Production would accept CTQ parts up to 0.05 mm outside the drawing tolerance. |
| E03 | critical | data_mismatch | 10_Material_Certification_Lot_R-55821.pdf | Page 1, product table, 'Grade' column | Material cert for lot R-55821 shows grade PC-210 (the discontinued resin). Drawing Rev D and the cover letter require PC-245. | The whole change is the material switch; the cert does not prove the new material was used. |
| E04 | major | revision_mismatch | 11_OQ_Protocol_OQ-7741-01.pdf | Page 1, section 1 'Purpose' | OQ protocol says it qualifies 7741-0215 Rev C; the packet is for Rev D. | The protocol is tied to the old revision, so it is unclear the qualification covers the changed design record. |
| E05 | critical | failed_acceptance_criterion | 08_Dimensional_Results.xlsx | Sheet 'Dimensional Results', row balloon 4 'Hole diameter', column S4 | Hole diameter sample S4 = 3.270 mm exceeds the drawing maximum of 3.25 mm (3.20 +0.05), yet the row is marked ACCEPT. | A CTQ characteristic is out of tolerance and was dispositioned as acceptable. |
| E06 | critical | failed_acceptance_criterion | 09_Capability_Study.pdf | Page 1, capability table row 'Wall thickness' and the Conclusion paragraph | Wall thickness Cpk = 1.21, below the required 1.33, but the conclusion states all characteristics meet Cpk >= 1.33. | A CTQ characteristic is not capable, and the report's conclusion contradicts its own data. |
| E07 | major | missing_approval | 12_OQ_Report_OQR-7741-01.pdf | Page 2, Approvals table, row 'Approved by (Quality Assurance)' | The QA approval row of the OQ report is blank (no name, signature, or date). | An unapproved validation report is not an effective record and cannot support PPAP approval. |
| E08 | major | data_mismatch | 12_OQ_Report_OQR-7741-01.pdf | Page 1 (executed 2026-09-03 on CMM-02) vs 13_Calibration_Cert_CMM-02.pdf page 1 (calibration due 2026-08-15) | OQ measurements were taken on CMM-02 on 2026-09-03, but CMM-02's calibration expired on 2026-08-15. | Measurements from an out-of-calibration gage are not valid evidence; the OQ data may need to be re-measured. |
| E09 | critical | missing_document | 02_PPAP_Checklist.xlsx | Sheet 'Checklist', row 'PQ Report' (file reference 14_PQ_Report_PQR-7741-01.pdf); also listed in cover letter enclosures | PQ Report PQR-7741-01 is marked Required=Y and Submitted=Y, but no PQ report file is in the packet. | A required validation deliverable is missing, so process performance at production conditions is not demonstrated. |
| E10 | major | incomplete_traceability | 05_PFMEA_7741-0215.xlsx | Sheet 'PFMEA Rev D' - no row for step 50 (compare 04_Process_Flow_7741-0215.pdf, page 1, step 50) | Process Flow step 50 'Ultrasonic insert installation' has no matching PFMEA row; PFMEA jumps from step 40 to 60. | Every process step must be risk-assessed; insert installation failures (weak pull-out, cracked boss) are unanalyzed. |

## Things that are correct (should NOT be flagged)
- MSA: %GR&R 8.4%, ndc 9 (passes)
- Drawing Rev D, cover letter, process flow all agree on PN 7741-0215, PC-245, Press 7, tool T-7741-02
- Capability Cpk for length, width, hole, boss are all >= 1.33
- Appearance Approval Report marked not required (material change only)