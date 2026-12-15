# Answer Key: PKT-3306-A (synthetic demo packet)

**Scenario:** Proseware Machining is submitting a PPAP to Litware Medical for change request CR-2026-1122. Machining of part 3306-1180 *Bracket, Pump Mount* moves from a manual 3-axis mill to an automated 5-axis cell, and the drawing goes from Rev B to Rev C: the bore becomes CTQ and its surface finish tightens from Ra 1.6 to Ra 0.8.

**Expected verdict: NOT READY.** 10 planted errors: 3 critical, 7 major.

| # | Severity | What is wrong | Where | Why it matters |
|---|---|---|---|---|
| F01 | major | The PSW declares engineering change level B, but this submission is for drawing Rev C. | **02_PSW_3306-1180.pdf**, Page 1, PSW table, row 'Engineering drawing change level' | The warrant certifies the parts against the old drawing revision, so it does not cover the approved design. |
| F02 | major | The Control Plan checks bore surface finish to Ra 1.6 max. Drawing Rev C (page 1, balloon 5) requires Ra 0.8 max. | **07_Control_Plan_3306-1180.xlsx**, Sheet 'Control Plan', R8 ('5. Bore surface finish Ra'), Specification column | Production would accept bores twice as rough as the new drawing allows, which is the exact requirement this change tightened. |
| F03 | major | PFMEA step 30 still analyzes the old process (3-axis mill M-12, manual vise). The Process Flow and cover letter say step 30 is now the 5-axis Cell 4 (5X-200) with fixture HF-3306. | **06_PFMEA_3306-1180.xlsx**, Sheet 'PFMEA Rev C', R6 (process step 30) | The new machining process, which is the whole point of the change, has not been risk-assessed. |
| F04 | critical | %GR&R is 24.6%, but the study's own criterion is < 10% for CTQ characteristics. It is still marked PASS and concluded acceptable. | **08_MSA_GRR_BG-11.pdf**, Page 1, results table row '%GR&R (of tolerance)' and the Conclusion | The bore gauge is not proven capable, so every bore measurement in the packet (dimensional, capability, OQ) is questionable. |
| F05 | critical | Thickness sample S2 = 6.412 mm is above the 6.40 mm maximum (6.35 ±0.05), yet the row is marked PASS. | **09_Dimensional_Results.xlsx**, Sheet 'Dimensional Results', R9 (balloon 6 'Thickness'), column S2 | An out-of-tolerance part was recorded as conforming. |
| F06 | major | The capability study is identified as part 3306-1108. Every other document uses 3306-1180 (last digits transposed). | **10_Capability_Study.pdf**, Page 1, document header table, 'Part Number' column | The study is not traceable to the part under review; it may belong to a different part. |
| F07 | major | Parts were passivated per ASTM A380. Drawing Rev C note 2 and the Control Plan require ASTM A967. | **12_Passivation_Cert.pdf**, Page 1, certificate table, 'Specification' column | The parts were processed to a different specification than the drawing calls for. |
| F08 | major | QA approval is dated 2026-10-12, two days BEFORE the OQ was executed (2026-10-14 to 10-15) and before it was prepared (2026-10-20). | **14_OQ_Report_OQR-3306-02.pdf**, Page 2, Approvals table, row 'Approved by (Quality Assurance)' | A report cannot be approved before the work exists; the approval record is not credible. |
| F09 | major | Profilometer PR-07 was used for the OQ bore-finish results on 2026-10-14/15, but its calibration expired on 2026-09-30. | **15_Calibration_Records.pdf**, Page 1, row 'PR-07' (due 2026-09-30) vs 14_OQ_Report_OQR-3306-02.pdf page 1 (PR-07 used 2026-10-14/15) | The OQ surface-finish data (the newly tightened requirement) came from an out-of-calibration instrument. |
| F10 | critical | Training records for the new Cell 4 operators are marked Required = Y and Submitted = Y, but the file is not in the packet. | **03_PPAP_Checklist.xlsx**, Sheet 'Checklist', R17 'Training Records - Cell 4 operators' (file 16_Training_Records_Cell4.pdf); also in cover letter enclosures | There is no evidence the operators running the new process were trained on it. |

## Why these errors make a good demo
- **Six need two or more documents to catch** (F01, F02, F03, F06, F07, F09). Reading each file alone, a human or a chatbot misses them.
- **Three contradict themselves** (F04, F05, F08): the data says one thing and the PASS mark or the approval says another.
- **One is a missing file** (F10): the checklist says it was submitted, but it isn't in the packet.

## Correct items: should NOT be flagged
- Material cert: 316L per ASTM A276, chemistry in range
- Capability: every Cpk is 1.60 or higher, and each one matches its mean, standard deviation and limits
- OQ protocol: correctly references Rev C and the 5-axis cell
- CMM-04 and BG-11 calibrations are current on every use date
- Process flow, drawing, control plan (except F02) and cover letter agree on part number, cell and specs
- PFMEA covers every process-flow step (10–90)

## Twin packet PKT-3306-B
The same packet with all 10 errors fixed and the training records included. **Expected verdict: READY**, with no critical or major issues. It proves the tool doesn't just flag everything.