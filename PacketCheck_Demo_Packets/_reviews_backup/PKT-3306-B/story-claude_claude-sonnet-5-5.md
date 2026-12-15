# Packet review: PKT-3306-B

## Verdict: NOT READY

The review is complete, but two major issues are still open. The passivation cert (12_Passivation_Cert.pdf) is unsigned and has no lot number, so it cannot be tied to any part lot (I04). The mill cert (11_Material_Cert_Heat_K44718.pdf) has no mill identity or signer, shows only four elements, and has no link to the part lots (I05). The technical evidence supports the Cell 4 change: bore Cpk is 1.67, Ra Cpk is 1.60, the OQ passed on 90 parts and the equipment was in calibration. The remaining items are minor documentation fixes, including the missing WI-3306-30 Rev C, the unsigned records and the OQ data gap. The supplier must fix the two cert issues before approval..

Open issues: 0 critical, 2 major, 6 minor; 0 closed. Reviewed 16 file(s) with claude:claude-sonnet-5-5; updated 2026-12-01T10:11:29.

*Decision support only: a person makes the approval decision.*

## What's going on

Proseware Machining submitted PPAP Level 3 package PKT-3306-B to Litware Medical for bracket 3306-1180 (Pump Mount) under change request CR-2026-1122. All 16 documents are now read. The last batch added the OQ protocol OQ-3306-02 Rev A, the OQ report OQR-3306-02 Rev A, the calibration records and the Cell 4 training records. One referenced document, WI-3306-30 Rev C, is still not in the packet.

## What part is changing

Two things change. (1) Machining moves from manual 3-axis mill M-12 to automated 5-axis Cell 4 (5X-200) with hydraulic fixture HF-3306. (2) Drawing 3306-1180 goes from Rev B to Rev C. Rev C makes the bore (8.000 +0.015/-0.000) a CTQ and tightens the bore finish from Ra 1.6 um to Ra 0.8 um max. Material (316L bar) and passivation (ASTM A967 after machining) are stated as unchanged.

## What's driving the change

The cover letter says the change is 'to add capacity and improve bore consistency'. The PSW reason is a change to the manufacturing process (new 5-axis cell). Drawing Rev C cites CR-2026-1122 for the CTQ designation and the tighter finish. The OQ documents do not explain why the bore became CTQ or why Ra was tightened, so that reason is still unexplained.

## Does the change make sense?

The evidence now fits the change, with gaps in the records. The OQ protocol covers Cell 4 at low, nominal and high settings with 30 parts each (90 parts) and requires bore Ra 0.8 max. The OQ report (executed 2026-10-14 and 2026-10-15) says all 90 parts conform, with bore Ra max of 0.66, 0.58 and 0.71. It is signed by preparer, reviewer and QA (2026-10-20 to 2026-10-22). Earlier results also support the change: all six characteristics pass in the dimensional results, and bore Cpk is 1.67 and Ra Cpk 1.60 on Cell 4. The calibration records show CMM-04 (due 2027-03-01), BG-11 (due 2027-01-15) and PR-07 (due 2027-04-30) all in tolerance on the OQ dates and on the MSA date 2026-09-08. Two operators were trained on 2026-09-10 to WI-3306-30 Rev C, before the capability run. Weak points: the OQ report gives no limits or measured values for the dimensions, only 'All conform'. The OQ protocol, calibration records and training records lack approvals or traceability. WI-3306-30 Rev C is missing. The passivation cert (I04) and mill cert (I05) are still weak, and neither can be tied to the OQ parts built in October. No MSA for PR-07 is visible.

## Deliverables

**Received (16):** 01_Cover_Letter_CR-2026-1122.docx (cover_letter), 02_PSW_3306-1180.pdf (psw), 03_PPAP_Checklist.xlsx (ppap_checklist), 04_Drawing_3306-1180_RevC.pdf (drawing), 05_Process_Flow_3306-1180.pdf (process_flow), 06_PFMEA_3306-1180.xlsx (pfmea), 07_Control_Plan_3306-1180.xlsx (control_plan), 08_MSA_GRR_BG-11.pdf (msa), 09_Dimensional_Results.xlsx (dimensional_results), 10_Capability_Study.pdf (capability_study), 11_Material_Cert_Heat_K44718.pdf (material_cert), 12_Passivation_Cert.pdf (material_cert), 13_OQ_Protocol_OQ-3306-02.pdf (oq_protocol), 14_OQ_Report_OQR-3306-02.pdf (oq_report), 15_Calibration_Records.pdf (calibration), 16_Training_Records_Cell4.pdf (training)

**Referenced but missing:**

- WI-3306-30 Rev C (referenced; requested, no answer yet); cited in 16_Training_Records_Cell4.pdf

## Issues

| ID | Status | Severity | Issue | Where | Source |
|---|---|---|---|---|---|
| I04 | open | MAJOR | Passivation cert unsigned, no lot number | 12_Passivation_Cert.pdf: page 1 | review |
| I05 | open | MAJOR | Mill cert lacks mill identity and signer | 11_Material_Cert_Heat_K44718.pdf: page 1 | review |
| I01 | open | MINOR | Missing document: 16_Training_Records_Cell4.pdf | 16_Training_Records_Cell4.pdf: page 1 | cross-check |
| I02 | open | MINOR | Cover letter and checklist lack signature/approval | 01_Cover_Letter_CR-2026-1122.docx: section Enclosed deliverables | review |
| I03 | open | MINOR | BG-11 MSA is summary only, no raw data | 08_MSA_GRR_BG-11.pdf: page 1 | review |
| I06 | open | MINOR | Capability study unsigned, no limits stated | 10_Capability_Study.pdf: page 1 | review |
| I07 | open | MINOR | OQ report gives no limits or measured values | 14_OQ_Report_OQR-3306-02.pdf: page 1 | review |
| I08 | open | MINOR | OQ protocol, calibration and training records lack approvals | 13_OQ_Protocol_OQ-3306-02.pdf: page 1 | review |

### I04 · OPEN · MAJOR · Passivation cert unsigned, no lot number
- **What:** The Certificate of Passivation for 400 parts of 3306-1180 (processed 2026-09-20, ASTM A967 Nitric 2) has no signature, approver, approval date, lot number, certificate number or part revision. It is issued by Proseware Machining itself. The process date is before the capability run (2026-09-24 to 26), so it is unclear which parts it covers.
- **Why:** An unauthenticated, untraceable cert is not objective evidence that the machined 316L parts were passivated. Passivation is the claimed unchanged post-machining step. It cannot be accepted as-is.
- **Evidence:** `12_Passivation_Cert.pdf`, page 1: "Certificate of Passivation" (quote OK)
- **History:** batch 3: opened

### I05 · OPEN · MAJOR · Mill cert lacks mill identity and signer
- **What:** The 316L mill test certificate for heat K44718 (2026-08-30) names no mill, certifier or signature. It reports only C, Cr, Ni and Mo, with no Mn, Si, P, S or mechanical properties. It has no link to the part lots in the packet.
- **Why:** A conformance statement from an unnamed source cannot be authenticated. Material traceability to the 3306-1180 parts is the core evidence that the material is unchanged.
- **Evidence:** `11_Material_Cert_Heat_K44718.pdf`, page 1: "We certify the material conforms to ASTM A276 316L." (quote OK)
- **History:** batch 3: opened

### I01 · OPEN · MINOR · Missing document: 16_Training_Records_Cell4.pdf
- **What:** WI-3306-30 Rev C is cited by 16_Training_Records_Cell4.pdf, but it is not in the packet. Waiting for the reviewer's answer (run `requests`).
- **Why:** Another document relies on it, so that part of the packet can't be confirmed without it.
- **Evidence:** `16_Training_Records_Cell4.pdf`, page 1: "WI-3306-30 Rev C"
- **History:** 2026-12-01: found by the cross-check (X01)

### I02 · OPEN · MINOR · Cover letter and checklist lack signature/approval
- **What:** The cover letter ends with a typed name and title only, with no signature or date. The PPAP checklist has a blank approval/signature block and no dates. The PSW itself is signed and dated 2026-11-02.
- **Why:** The submission and the checklist of what was submitted are not formally attested. This is a documentation fix and does not block approval on its own.
- **Evidence:** `01_Cover_Letter_CR-2026-1122.docx`, section Enclosed deliverables: "Priya Nair, Quality Manager, Proseware Machining" (quote OK)
- **History:** batch 1: opened

### I03 · OPEN · MINOR · BG-11 MSA is summary only, no raw data
- **What:** The MSA reports only %GR&R of tolerance 7.8% and ndc 6 for the CTQ bore gauge BG-11. It gives no raw data, no variance breakdown and no BG-11 calibration status or due date. The study also has no appraiser names, reviewer or approval, and no date beyond the study date 2026-09-08.
- **Why:** The CTQ bore depends on this gauge. The 7.8% result cannot be verified or checked against calibration without the underlying data and an approval.
- **Evidence:** `08_MSA_GRR_BG-11.pdf`, page 1: "%GR&R (of tolerance) 7.8% PASS" (quote OK)
- **History:** batch 2: opened

### I06 · OPEN · MINOR · Capability study unsigned, no limits stated
- **What:** CAP-3306-1180 Rev A gives no specification limits or nominals, and no preparer, approver or date signature. Flatness is not included. I verified the five Cpk values against the drawing tolerances, and they match (bore 1.67, Ra 1.60).
- **Why:** Without limits and sign-off, the study cannot be checked from the document alone and has no accountable owner. The fix is documentation only.
- **Evidence:** `10_Capability_Study.pdf`, page 1: "Conclusion: all characteristics meet Cpk >= 1.33." (quote OK)
- **History:** batch 3: opened

### I07 · OPEN · MINOR · OQ report gives no limits or measured values
- **What:** OQR-3306-02 reports 'All conform' for the 30-part low, nominal and high runs. It states no dimensional limits and no measured values. Only bore Ra max is given (0.66, 0.58, 0.71), and the 0.8 limit is not stated in the report. The conclusion cannot be checked from the report alone.
- **Why:** The OQ is the main validation for the move to Cell 4 and the new CTQ bore. Pass/fail on 90 parts cannot be confirmed without data, so the raw results are needed.
- **Evidence:** `14_OQ_Report_OQR-3306-02.pdf`, page 1: "Conclusion: all OQ acceptance criteria were met." (quote OK)
- **History:** batch 4: opened

### I08 · OPEN · MINOR · OQ protocol, calibration and training records lack approvals
- **What:** The OQ protocol has no author, reviewer or approver signature or date, so approval before the 2026-10-14 execution cannot be verified. The calibration records (15_Calibration_Records.pdf) show no lab, signer, certificate number or as-found/as-left values. The training records (16_Training_Records_Cell4.pdf) have typed names only, no signatures and no document number.
- **Why:** Records without approval or traceability may not be accepted as objective evidence. This is a documentation fix and is not blocking on its own.
- **Evidence:** `13_OQ_Protocol_OQ-3306-02.pdf`, page 1: "Operational Qualification Protocol" (quote OK)
- **History:** batch 4: opened

## Questions for the supplier

1. Please send WI-3306-30 Rev C, which is cited in 16_Training_Records_Cell4.pdf but is not in the packet.
2. Please provide a signed and dated 01_Cover_Letter_CR-2026-1122.docx and a signed and dated 03_PPAP_Checklist.xlsx, or confirm that the PSW signature is the only formal sign-off.
3. Please confirm whether 05_Process_Flow_3306-1180.pdf, 07_Control_Plan_3306-1180.xlsx and 08_MSA_GRR_BG-11.pdf have an approval, signature and date. None is shown. Please send approved copies if they exist.
4. Please send the raw data and variance breakdown for 08_MSA_GRR_BG-11.pdf (3 appraisers x 10 parts x 3 trials) and the appraiser names. The calibration record now shows BG-11 in calibration on the study date 2026-09-08.
5. Please confirm whether the MSA parts came from Cell 4 production.
6. Please provide gauge studies for PR-07 (Ra 0.8 max) and CMM-04, which the control plan, the results and the OQ use, or explain why they are not needed.
7. Please explain why drawing Rev C makes the bore a CTQ and tightens Ra from 1.6 to 0.8 um. The cover letter only says 'to add capacity and improve bore consistency'.
8. Please send a signed and dated 12_Passivation_Cert.pdf with a lot number, certificate number and part revision. Please state which parts (production lot, capability parts and the OQ parts run on 2026-10-14 and 2026-10-15) the 400 parts processed on 2026-09-20 cover.
9. Please send the original mill test report for heat K44718 with the mill name, signature and full ASTM A276 chemistry (Mn, Si, P, S) and mechanical properties. Please show how heat K44718 is traced to the parts built in the dimensional, capability and OQ runs.
10. Please send a signed version of 10_Capability_Study.pdf with the specification limits for each characteristic and the date and preparer. Please also say why flatness is not included.
11. Please confirm which machine and lot the 09_Dimensional_Results.xlsx samples came from (Cell 4?), and which gauges measured flatness and thickness. Thickness S2 reads 6.392 against an upper limit of 6.40. Please confirm it is a valid reading.
12. Please send the measured OQ data for the 90 parts in 14_OQ_Report_OQR-3306-02.pdf (each characteristic against its drawing limit, including the bore at 8.000 +0.015/-0.000), or state the limits used for 'All conform'.
13. Please provide the approved copy of 13_OQ_Protocol_OQ-3306-02.pdf with signatures and dates, and show it was approved before the 2026-10-14 execution.
14. Please send calibration certificates for CMM-04, BG-11 and PR-07 with certificate numbers, the calibrating lab or technician, and traceability to standards. 15_Calibration_Records.pdf shows none.
15. Please send a controlled and signed version of 16_Training_Records_Cell4.pdf with a document number and approval. Please confirm that J. Alvarez and K. Brooks are the only operators who ran the capability and OQ builds on Cell 4.

## How this review was built

- 2026-12-01T10:09 cross-check: opened I01
- 2026-12-01T10:10 batch 1 (01_Cover_Letter_CR-2026-1122.docx, 02_PSW_3306-1180.pdf, 03_PPAP_Checklist.xlsx, 04_Drawing_3306-1180_RevC.pdf): opened I02
- 2026-12-01T10:10 batch 2 (05_Process_Flow_3306-1180.pdf, 06_PFMEA_3306-1180.xlsx, 07_Control_Plan_3306-1180.xlsx, 08_MSA_GRR_BG-11.pdf): opened I03
- 2026-12-01T10:11 batch 3 (09_Dimensional_Results.xlsx, 10_Capability_Study.pdf, 11_Material_Cert_Heat_K44718.pdf, 12_Passivation_Cert.pdf): opened I04, opened I05, opened I06
- 2026-12-01T10:11 batch 4 (13_OQ_Protocol_OQ-3306-02.pdf, 14_OQ_Report_OQR-3306-02.pdf, 15_Calibration_Records.pdf, 16_Training_Records_Cell4.pdf): opened I07, opened I08
