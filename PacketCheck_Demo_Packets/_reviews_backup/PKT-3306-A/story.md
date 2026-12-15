# Packet review: PKT-3306-A

## Verdict: NOT READY

The review is complete and the packet is not ready for approval. Open critical issues: thickness 6.412 marked PASS (I01) and BG-11 gage R&R of 24.6% marked PASS against a limit of under 10% (I08). Open major issues include the OQ report approved before execution, PR-07 calibration expired before the OQ, OQ bore results on the failed BG-11, the passivation cert to ASTM A380 and unsigned, and the PSW at Rev B (I04). They also include the control plan at Ra 1.6 (I09), the PFMEA on M-12 (I10), the capability study on 3306-1108 (I03) and on unqualified gages (I12), no PR-07 gage R&R (I11), and the missing Training Records (I05).

Open issues: 2 critical, 12 major, 5 minor; 0 closed. Reviewed 15 file(s) with claude:claude-sonnet-5-5; updated 2026-12-01T10:12:04.

*Decision support only: a person makes the approval decision.*

## What's going on

Proseware Machining (Priya Nair, Quality Manager) submitted PPAP Level 3 package PKT-3306-A to Litware Medical under CR-2026-1122 for bracket 3306-1180. All 15 packet documents are now read: the cover letter, PSW, checklist, Rev C drawing, process flow, PFMEA, control plan, BG-11 gage R&R, dimensional results, capability study, material cert, OQ protocol, OQ report, calibration records and passivation cert. Only the Cell 4 Training Records (16_Training_Records_Cell4.pdf) are missing. This is the last batch.

## What part is changing

Machining moves from manual 3-axis mill M-12 to automated 5-axis Cell 4 (5X-200) with hydraulic fixture HF-3306. Drawing 3306-1180 goes from Rev B to Rev C. Rev C makes bore diameter 8.000 +0.015/-0.000 a CTQ and tightens bore finish from Ra 1.6 um to Ra 0.8 um max. The process flow, dimensional results, OQ protocol and OQ report use the new cell and Ra 0.8. The PFMEA still names M-12 and the control plan still has Ra 1.6. Material (316L) and passivation are stated as unchanged.

## What's driving the change

The stated reasons are added capacity and better bore consistency. CR-2026-1122 controls the drawing change. The PSW gives the reason as a change to the manufacturing process (new 5-axis cell). Nothing in the last batch changes this.

## Does the change make sense?

The reason is plausible, and the evidence set is now complete apart from training records, but it is not acceptable. The OQ report shows three runs of 30 parts, all conforming, with bore Ra max 0.66, 0.58 and 0.71 against the 0.8 limit. However, the QA approval is dated 2026-10-12, before the runs on 2026-10-14/15. The OQ was measured on BG-11 (24.6% GR&R) and PR-07, and PR-07's calibration expired 2026-09-30, before the OQ. The OQ states no acceptance limits and no raw data, so 'All conform' cannot be verified. Passivation is certified to ASTM A380, not A967, and the cert is unsigned with no lot traceability. CMM-04 (due 2027-03-01) and BG-11 (due 2027-01-15) are in calibration. Earlier problems remain: thickness 6.412 marked PASS, capability study on part number 3306-1108, PSW at Rev B, control plan at Ra 1.6, PFMEA on M-12, and no PR-07 gage R&R. The material cert matches 316L but lacks certifier and mechanical data. IQ/PQ records are still not shown.

## Deliverables

**Received (15):** 01_Cover_Letter_CR-2026-1122.docx (cover_letter), 02_PSW_3306-1180.pdf (psw), 03_PPAP_Checklist.xlsx (ppap_checklist), 04_Drawing_3306-1180_RevC.pdf (drawing), 05_Process_Flow_3306-1180.pdf (process_flow), 06_PFMEA_3306-1180.xlsx (pfmea), 07_Control_Plan_3306-1180.xlsx (control_plan), 08_MSA_GRR_BG-11.pdf (msa), 09_Dimensional_Results.xlsx (dimensional_results), 10_Capability_Study.pdf (capability_study), 11_Material_Cert_Heat_K44718.pdf (material_cert), 13_OQ_Protocol_OQ-3306-02.pdf (oq_protocol), 14_OQ_Report_OQR-3306-02.pdf (oq_report), 15_Calibration_Records.pdf (calibration), 12_Passivation_Cert.pdf (test_report)

**Referenced but missing:**

- Training Records - Cell 4 operators (16_Training_Records_Cell4.pdf) (required; requested, no answer yet); cited in 03_PPAP_Checklist.xlsx
- Training Records - Cell 4 operators (enclosed; requested, no answer yet); cited in 01_Cover_Letter_CR-2026-1122.docx
- 16_Training_Records_Cell4.pdf (referenced; requested, no answer yet); cited in 03_PPAP_Checklist.xlsx

## Issues

| ID | Status | Severity | Issue | Where | Source |
|---|---|---|---|---|---|
| I01 | open | CRITICAL | Out-of-tolerance result: 09_Dimensional_Results.xlsx | 09_Dimensional_Results.xlsx: sheet Dimensional Results, R9; 04_Drawing_3306-1180_RevC.pdf: page 1 | cross-check |
| I08 | open | CRITICAL | BG-11 gage R&R 24.6% fails <10% but marked PASS | 08_MSA_GRR_BG-11.pdf: page 1 | review |
| I03 | open | MAJOR | Part number problem: 10_Capability_Study.pdf | 10_Capability_Study.pdf: page 1; 04_Drawing_3306-1180_RevC.pdf: page 1 | cross-check |
| I04 | open | MAJOR | Wrong revision referenced: 02_PSW_3306-1180.pdf | 02_PSW_3306-1180.pdf: page 1 | cross-check |
| I05 | open | MAJOR | Missing document: 01_Cover_Letter_CR-2026-1122.docx | 01_Cover_Letter_CR-2026-1122.docx: section: Enclosed deliverables | cross-check |
| I09 | open | MAJOR | Control plan bore Ra limit still Ra 1.6, not Rev C 0.8 | 07_Control_Plan_3306-1180.xlsx: sheet Control Plan, R8 | review |
| I10 | open | MAJOR | PFMEA still describes 3-axis mill M-12 | 06_PFMEA_3306-1180.xlsx: sheet PFMEA Rev C, R6 | review |
| I11 | open | MAJOR | No gage R&R for profilometer PR-07 (bore Ra) | 05_Process_Flow_3306-1180.pdf: page 1 | review |
| I12 | open | MAJOR | Bore and Ra capability rest on unqualified gages | 10_Capability_Study.pdf: page 1 | review |
| I14 | open | MAJOR | OQ report approved before OQ execution | 14_OQ_Report_OQR-3306-02.pdf: page 2 | review |
| I15 | open | MAJOR | PR-07 calibration expired before OQ runs | 15_Calibration_Records.pdf: page 1 | review |
| I16 | open | MAJOR | OQ bore results measured on failed gage BG-11 | 14_OQ_Report_OQR-3306-02.pdf: page 1 | review |
| I17 | open | MAJOR | Passivation certified to ASTM A380, not A967 | 12_Passivation_Cert.pdf: page 1 | review |
| I18 | open | MAJOR | Passivation cert unsigned, no certifier or lot link | 12_Passivation_Cert.pdf: page 1 | review |
| I02 | open | MINOR | Missing document: 03_PPAP_Checklist.xlsx | 03_PPAP_Checklist.xlsx: sheet Checklist, R17 | cross-check |
| I06 | open | MINOR | No IQ/PQ records for new Cell 4 equipment | 01_Cover_Letter_CR-2026-1122.docx: section: Enclosed deliverables | review |
| I07 | open | MINOR | Cover letter and checklist lack signatures | 01_Cover_Letter_CR-2026-1122.docx: section: Enclosed deliverables | review |
| I13 | open | MINOR | Material cert lacks certifier, mill ID and mechanical data | 11_Material_Cert_Heat_K44718.pdf: page 1 | review |
| I19 | open | MINOR | OQ report states no acceptance limits or data | 14_OQ_Report_OQR-3306-02.pdf: page 1 | review |

### I01 · OPEN · CRITICAL · Out-of-tolerance result: 09_Dimensional_Results.xlsx
- **What:** 09_Dimensional_Results.xlsx: Thickness S2 = 6.412 is outside 6.3 to 6.4, yet the row is marked PASS.
- **Why:** A nonconforming measurement was dispositioned as acceptable. 
- **Evidence:** `09_Dimensional_Results.xlsx`, sheet Dimensional Results, R9: "6 \| Thickness \| 6.35 ±0.05 \| CMM-04 \| 6.36 \| 6.412 \| 6.34 \| 6.35 \| 6.37 \| PASS"
- **Evidence:** `04_Drawing_3306-1180_RevC.pdf`, page 1: "Thickness 6.35 ±0.05"
- **History:** 2026-12-01: found by the cross-check (X01)

### I08 · OPEN · CRITICAL · BG-11 gage R&R 24.6% fails <10% but marked PASS
- **What:** The gage R&R for BG-11 on the CTQ bore (8.000 +0.015/-0.000) reports %GR&R of 24.6% of tolerance and marks it PASS. The stated criterion is under 10% for CTQ characteristics. The conclusion says BG-11 is acceptable. ndc is 6.
- **Why:** The gage fails its own criterion. The CTQ bore results and capability data measured with BG-11 are unreliable until the gage is fixed or replaced and the study is repeated.
- **Evidence:** `08_MSA_GRR_BG-11.pdf`, page 1: "%GR&R (of tolerance) 24.6% PASS" (quote OK)
- **History:** batch 2: opened

### I03 · OPEN · MAJOR · Part number problem: 10_Capability_Study.pdf
- **What:** 10_Capability_Study.pdf gives part number 3306-1108; the design record uses 3306-1180 (two characters swapped).
- **Why:** A one-off variant of the part number looks like a typo: the document may not be tied to the part under review, which breaks traceability.
- **Evidence:** `10_Capability_Study.pdf`, page 1: "3306-1108 (Bracket, Pump Mount)"
- **Evidence:** `04_Drawing_3306-1180_RevC.pdf`, page 1: "3306-1180"
- **History:** 2026-12-01: found by the cross-check (X03)

### I04 · OPEN · MAJOR · Wrong revision referenced: 02_PSW_3306-1180.pdf
- **What:** 02_PSW_3306-1180.pdf refers to 3306-1180 Rev B; the design record is Rev C.
- **Why:** The record is tied to a different revision than the one submitted, so it's unclear whether it covers the changed design.
- **Evidence:** `02_PSW_3306-1180.pdf`, page 1: "Engineering drawing change level"
- **History:** 2026-12-01: found by the cross-check (X04)

### I05 · OPEN · MAJOR · Missing document: 01_Cover_Letter_CR-2026-1122.docx
- **What:** Training Records - Cell 4 operators is listed in the cover letter enclosures, but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** The submission says it includes this document, but it isn't there.
- **Evidence:** `01_Cover_Letter_CR-2026-1122.docx`, section: Enclosed deliverables: "- Training Records - Cell 4 operators"
- **History:** 2026-12-01: found by the cross-check (X05)

### I09 · OPEN · MAJOR · Control plan bore Ra limit still Ra 1.6, not Rev C 0.8
- **What:** Control plan CP-3306-1180 Rev C lists bore surface finish as Ra 1.6 um max. Drawing Rev C tightens it to Ra 0.8 um max and makes it a CTQ.
- **Why:** The control plan would accept bore finish up to twice the Rev C limit. It is not aligned with the drawing and cannot be accepted as-is.
- **Evidence:** `07_Control_Plan_3306-1180.xlsx`, sheet Control Plan, R8: "5. Bore surface finish Ra (um) \| 1.6 max" (quote OK)
- **History:** batch 2: opened

### I10 · OPEN · MAJOR · PFMEA still describes 3-axis mill M-12
- **What:** PFMEA Rev C step 30 names 3-axis mill M-12 and a manual vise fixture. The process flow and the change both use 5-axis Cell 4 (5X-200) with hydraulic fixture HF-3306.
- **Why:** The PFMEA was not updated for the new equipment, so Cell 4 failure modes, occurrence and detection ratings are not assessed. The PFMEA and process flow disagree.
- **Evidence:** `06_PFMEA_3306-1180.xlsx`, sheet PFMEA Rev C, R6: "30 CNC machining - 3-axis mill M-12, manual vise fixture" (quote OK)
- **History:** batch 2: opened

### I11 · OPEN · MAJOR · No gage R&R for profilometer PR-07 (bore Ra)
- **What:** Bore finish is now a CTQ at Ra 0.8 um max and is checked with profilometer PR-07. The only MSA in the packet covers the BG-11 bore gauge. No gage R&R for PR-07 was found in the files read so far.
- **Why:** Measurement capability for the new CTQ finish is not shown. Ra conformance cannot be accepted without it.
- **Evidence:** `05_Process_Flow_3306-1180.pdf`, page 1: "Bore surface finish check (profilometer PR-07)" (quote OK)
- **History:** batch 2: opened

### I12 · OPEN · MAJOR · Bore and Ra capability rest on unqualified gages
- **What:** Capability study reports bore diameter Cpk 1.67 and bore Ra Cpk 1.60. The study uses BG-11 (gage R&R 24.6% against a limit of under 10%) and PR-07 (no gage R&R in the packet). A Cpk from a measurement system this poor does not demonstrate CTQ capability.
- **Why:** Cpk >= 1.33 on the CTQ bore is core PPAP evidence. It cannot be accepted until the measurement systems are qualified and the study is repeated.
- **Evidence:** `10_Capability_Study.pdf`, page 1: "Bore diameter" (quote OK)
- **History:** batch 3: opened

### I14 · OPEN · MAJOR · OQ report approved before OQ execution
- **What:** QA approval by R. Haddad is dated 2026-10-12. The OQ runs were on 2026-10-14 and 2026-10-15. The preparer signed 2026-10-20 and the reviewer 2026-10-21, so QA approved before the work was done and before review.
- **Why:** The approval predates the data and the review. The qualification record's validity and data integrity cannot be accepted until the date is explained or corrected.
- **Evidence:** `14_OQ_Report_OQR-3306-02.pdf`, page 2: "R. Haddad R. Haddad 2026-10-12" (quote OK)
- **History:** batch 4: opened

### I15 · OPEN · MAJOR · PR-07 calibration expired before OQ runs
- **What:** PR-07 was due for calibration on 2026-09-30. The OQ was executed on 2026-10-14 and 2026-10-15, with bore finish measured on the profilometer. All OQ Ra results (0.66, 0.58, 0.71) were therefore taken on an out-of-calibration instrument.
- **Why:** Bore Ra is now a CTQ (Ra 0.8 max). Results from an expired instrument cannot demonstrate that the CTQ is met.
- **Evidence:** `15_Calibration_Records.pdf`, page 1: "PR-07 Surface profilometer 2025-09-30 2026-09-30 In tolerance" (quote OK)
- **History:** batch 4: opened

### I16 · OPEN · MAJOR · OQ bore results measured on failed gage BG-11
- **What:** The OQ report lists BG-11 among the measurement equipment. BG-11 has a gage R&R of 24.6% of tolerance against a limit of under 10% for CTQs (I08). PR-07 has no gage R&R. The OQ conclusion on the CTQ bore and Ra therefore rests on unqualified gages.
- **Why:** The OQ cannot confirm the new process meets the CTQ bore diameter until measured with an accepted gage.
- **Evidence:** `14_OQ_Report_OQR-3306-02.pdf`, page 1: "Measurements on CMM-04, BG-11" (quote OK)
- **History:** batch 4: opened

### I17 · OPEN · MAJOR · Passivation certified to ASTM A380, not A967
- **What:** The passivation certificate cites ASTM A380. The packet states passivation to ASTM A967 is unchanged. A380 is a cleaning and descaling practice, not the passivation acceptance standard.
- **Why:** The special process may not be shown to meet the specified requirement. The cert may not support the claim that passivation is unchanged.
- **Evidence:** `12_Passivation_Cert.pdf`, page 1: "ASTM A380" (quote OK)
- **History:** batch 4: opened

### I18 · OPEN · MAJOR · Passivation cert unsigned, no certifier or lot link
- **What:** The certificate has no signature, certifier, approval block or authorizing date. It gives no lot or heat number, no part revision and no passivation method. It covers 400 pieces processed 2026-09-20, which is before the OQ runs of 2026-10-14/15.
- **Why:** A special process certificate with no responsible party and no traceability to the lot or parts cannot be accepted as evidence.
- **Evidence:** `12_Passivation_Cert.pdf`, page 1: "Parts were cleaned, passivated and tested (water immersion, 24 h) with no rust observed." (quote OK)
- **History:** batch 4: opened

### I02 · OPEN · MINOR · Missing document: 03_PPAP_Checklist.xlsx
- **What:** 16_Training_Records_Cell4.pdf is cited by 03_PPAP_Checklist.xlsx, but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** Another document relies on it, so that part of the packet can't be confirmed without it.
- **Evidence:** `03_PPAP_Checklist.xlsx`, sheet Checklist, R17: "Training Records - Cell 4 operators \| Y \| Y \| 16_Training_Records_Cell4.pdf"
- **History:** 2026-12-01: found by the cross-check (X06)

### I06 · OPEN · MINOR · No IQ/PQ records for new Cell 4 equipment
- **What:** The cover letter lists an OQ protocol and report only. It lists no IQ record and no PQ protocol or report, although production moves to a new automated 5-axis cell.
- **Why:** Qualification of Cell 4 may be incomplete. Confirm against the packet requirements whether IQ and PQ evidence is needed, and where it is.
- **Evidence:** `01_Cover_Letter_CR-2026-1122.docx`, section: Enclosed deliverables: "OQ Protocol OQ-3306-02" (quote OK)
- **History:** batch 1: opened

### I07 · OPEN · MINOR · Cover letter and checklist lack signatures
- **What:** The cover letter has a typed name for Priya Nair only, with no handwritten or electronic signature. The PPAP checklist has a blank approval/signature block and no dates.
- **Why:** The sender's endorsement and the checklist review are not traceable to an accountable person or date. This is documentation quality and not blocking on its own.
- **Evidence:** `01_Cover_Letter_CR-2026-1122.docx`, section: Enclosed deliverables: "Priya Nair, Quality Manager, Proseware Machining" (quote OK)
- **History:** batch 1: opened

### I13 · OPEN · MINOR · Material cert lacks certifier, mill ID and mechanical data
- **What:** Mill test certificate for heat K44718 (316L, ASTM A276, 2026-08-30) has no signature, certifier name or mill identification. It lists only C, Cr, Ni and Mo, with no mechanical properties.
- **Why:** Material traceability and conformance need an identified certifying source. Without one, the cert may not be accepted as objective evidence.
- **Evidence:** `11_Material_Cert_Heat_K44718.pdf`, page 1: "We certify the material conforms to ASTM A276 316L." (quote OK)
- **History:** batch 3: opened

### I19 · OPEN · MINOR · OQ report states no acceptance limits or data
- **What:** The OQ report says 'All conform' and reports only Ra max per run. It gives no Ra limit, no dimensional criteria and no per-characteristic data, so the conclusion cannot be checked from the report.
- **Why:** Reviewers cannot confirm the results meet the criteria without stated limits and actual data.
- **Evidence:** `14_OQ_Report_OQR-3306-02.pdf`, page 1: "Bore finish (Ra max found)" (quote OK)
- **History:** batch 4: opened

## Questions for the supplier

1. 16_Training_Records_Cell4.pdf is listed in the cover letter and in 03_PPAP_Checklist.xlsx (R17) but is not in the packet. Please provide the Training Records for the Cell 4 operators.
2. 02_PSW_3306-1180.pdf shows engineering drawing change level B. The submitted drawing is Rev C. Please correct and re-issue the PSW at Rev C.
3. 09_Dimensional_Results.xlsx (R9): Thickness S2 = 6.412 is outside 6.35 ±0.05 but marked PASS. Please explain, correct the record, and confirm the disposition of that part. Please also explain how 6.412 fits the thickness std dev of 0.0100 in 10_Capability_Study.pdf.
4. 10_Capability_Study.pdf shows part number 3306-1108. Please confirm whether the study was run on 3306-1180 and re-issue it with the correct part number.
5. 10_Capability_Study.pdf reports five characteristics, but 09_Dimensional_Results.xlsx also measures flatness (0.02 max). Please confirm whether flatness is a CTQ and, if so, add its capability.
6. Please repeat the bore diameter and bore Ra capability after BG-11 and PR-07 are shown to be acceptable by gage R&R. Please confirm the data in 10_Capability_Study.pdf came from the 25 subgroups run on Cell 4.
7. Please confirm whether IQ and PQ records exist for Cell 4 (5X-200). If so, provide them, as the cover letter lists only the OQ protocol and report.
8. Please sign the cover letter and provide an approver name and date on 03_PPAP_Checklist.xlsx. Please also add approval, date and author to 07_Control_Plan_3306-1180.xlsx, 08_MSA_GRR_BG-11.pdf and 05_Process_Flow_3306-1180.pdf. Please add certificate numbers and a calibrator signature to 15_Calibration_Records.pdf.
9. 13_OQ_Protocol_OQ-3306-02.pdf has no approval signatures or dates. Please provide the approved protocol and show it was approved before OQ execution.
10. 14_OQ_Report_OQR-3306-02.pdf (page 2): QA approval by R. Haddad is dated 2026-10-12, before OQ execution on 2026-10-14/15 and before the preparer (2026-10-20) and reviewer (2026-10-21). Please explain, and provide a correctly dated, approved report.
11. 14_OQ_Report_OQR-3306-02.pdf does not state the Ra limit or dimensional acceptance criteria, and gives no raw data. Please provide the criteria and the per-part results for the 90 parts.
12. 15_Calibration_Records.pdf: PR-07 was due 2026-09-30, before the OQ runs of 2026-10-14/15. Please provide the PR-07 calibration status for those dates and re-measure bore Ra with a calibrated profilometer if it was out of calibration.
13. 11_Material_Cert_Heat_K44718.pdf has no signature, certifier or mill identity. Please provide a signed mill cert that names the mill and includes mechanical properties. Please also show how heat K44718 is traced to the submitted parts.
14. 08_MSA_GRR_BG-11.pdf: %GR&R is 24.6% against a criterion of under 10% for CTQs, yet it is marked PASS. Please correct the conclusion, then improve or replace BG-11 and repeat the study. Please include raw data and appraiser names. Please also confirm which gage was used to measure bore diameter in the OQ.
15. 07_Control_Plan_3306-1180.xlsx (R8) lists bore Ra 1.6 max, but drawing Rev C requires Ra 0.8 max. Please revise the control plan and show the CTQ characteristics.
16. 06_PFMEA_3306-1180.xlsx (R6) still describes 3-axis mill M-12 with a manual vise. Please update the PFMEA for 5-axis Cell 4 and fixture HF-3306 and re-rate occurrence and detection.
17. Please provide a gage R&R study for profilometer PR-07 (bore Ra), or point to where it is in the packet.
18. 12_Passivation_Cert.pdf cites ASTM A380, but the packet states ASTM A967. Please confirm the governing specification and provide a cert to it that states the method (type), lot or heat number, and part revision.
19. 12_Passivation_Cert.pdf has no signature, certifier or approval date. Please provide a signed cert from the processor and show how the 400 pieces processed on 2026-09-20 relate to the PPAP and OQ parts.

## How this review was built

- 2026-12-01T10:09 cross-check: opened I01, opened I02, opened I03, opened I04, opened I05
- 2026-12-01T10:09 batch 1 (01_Cover_Letter_CR-2026-1122.docx, 02_PSW_3306-1180.pdf, 03_PPAP_Checklist.xlsx, 04_Drawing_3306-1180_RevC.pdf): opened I06, opened I07
- 2026-12-01T10:10 batch 2 (05_Process_Flow_3306-1180.pdf, 06_PFMEA_3306-1180.xlsx, 07_Control_Plan_3306-1180.xlsx, 08_MSA_GRR_BG-11.pdf): opened I08, opened I09, opened I10, opened I11
- 2026-12-01T10:10 batch 3 (09_Dimensional_Results.xlsx, 10_Capability_Study.pdf, 11_Material_Cert_Heat_K44718.pdf, 13_OQ_Protocol_OQ-3306-02.pdf): opened I12, opened I13
- 2026-12-01T10:11 batch 4 (14_OQ_Report_OQR-3306-02.pdf, 15_Calibration_Records.pdf, 12_Passivation_Cert.pdf): opened I14, opened I15, opened I16, opened I17, opened I18, opened I19
