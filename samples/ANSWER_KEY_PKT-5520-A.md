# Class demo packet: PKT-5520-A (and its clean twin PKT-5520-B)

Keep this file **outside** the packet folders, and never show it to the model. All data is fictional.

## What the packet is about (say this first)
**Northwind Closures** makes a **child-resistant pill-bottle cap** (part **5520-0410**) for **Contoso Medical**. The plastic it's made of, polypropylene **PP-110**, was discontinued, so the supplier switches to **PP-120** and sends this packet to prove the cap is still just as good. The drawing went from Rev A to Rev B to change the material callout. Nothing else is supposed to change.

The cap has to do two things: **fit the bottle** (outer diameter 38.00 ±0.20 mm) and **be hard for a child to open but easy for an adult** (removal torque 10.0 to 20.0 in-lb).

| File | What it is |
|---|---|
| 01_Cover_Letter_CR-2026-0911.docx | "Here's our change, here's what we're sending" |
| 02_PPAP_Checklist.xlsx | the list of documents that should be in the packet |
| 03_Drawing_5520-0410_RevB.pdf | the rules: sizes, tolerances, material PP-120 |
| 04_Control_Plan_5520-0410.xlsx | how they'll check every cap in production |
| 05_Dimensional_Results.xlsx | 5 caps measured with caliper CAL-07 |
| 06_Material_Cert_Lot_L-4471.pdf | the plastic maker's certificate for the lot used |
| 07_Calibration_Cert_CAL-07.pdf | proof the caliper was accurate |
| 08_Calibration_Cert_TQ-03.pdf | proof the torque tester was accurate |
| 09_Torque_Test_Report_TR-0410.pdf | how hard it is to twist 10 caps open |

## The 7 planted errors (PKT-5520-A) → expected verdict: NOT READY

| # | Severity | Where | What's wrong, in one sentence | Who should catch it |
|---|---|---|---|---|
| E01 | major | 04 Control Plan, header | Part number **5520-0401**, last two digits swapped (should be 5520-0410) | code |
| E02 | **critical** | 06 Material Cert | The cert says **PP-110**, the OLD plastic. The whole change was supposed to be PP-120. | code |
| E03 | **critical** | 05 Dimensional Results, outer diameter, S3 | **38.27 mm** is over the 38.20 max, but it's marked **ACCEPT** | code |
| E04 | major | 05 Dimensional Results + 07 Calibration Cert CAL-07 | Caps measured **2026-10-20** with caliper CAL-07, whose calibration **expired 2026-10-01** | code |
| E05 | **critical** | 02 Checklist + cover letter | The **capability study** is listed as sent, but it's **not in the folder** | code |
| E06 | major | 09 Torque Test, sample 4 | **23.1 in-lb** is over the 20.0 max (too hard for an older patient to open), but it's marked **PASS**, and the conclusion says all caps pass | AI |
| E07 | major | 09 Torque Test, approvals | The **QA approval line is blank** | AI |

**PKT-5520-B** is the same packet with all 7 fixed (and the capability study included, 10 files). Expected verdict: **READY**.

## Things that are correct (should NOT be flagged)
- The cover letter and drawing revision history mention PP-110 on purpose, to describe the change.
- TQ-03 is calibrated until 2027-03-01, so the torque test (2026-10-22) is fine.
- Process flow, PFMEA, MSA and appearance are marked "N / N/A" in the checklist, with a reason.

## Demo script (about 4 minutes)
1. **The story** (30 s): "A pill-bottle cap. The plastic changed. The supplier sent 9 documents to prove it's still good. I hid 7 mistakes in them."
2. **Run it** (2–3 min live): drag the 9 files of `PKT-5520-A` into the app, under a new name such as `CAP-DEMO`, so it reads everything fresh. While it runs, point at the progress: reading → fact cards → cross-check → story.
3. **The verdict:** NOT READY. Open 2 issues:
   - **E02, the wrong plastic.** Found by code: the cert says PP-110, the drawing says PP-120. Critical.
   - **E06, the torque.** Found by the AI: 23.1 is over 20.0 but marked PASS. No code rule covers this. It's a reading job.

   Show the quote and the green **quote checked** mark on each.
4. **Missing document:** the app asks for the capability study. That's E05.
5. **Ask it a question:** "What was the highest removal torque in the test report?" It should answer 23.1 in-lb (sample 4) and cite the quote.
6. **Backup:** if the Wi-Fi or the API fails, open the saved review of `PKT-5520-A` from the start screen (no model calls needed).

Rebuild both packets and keys: `.venv/bin/python samples/make_class_packet.py` (Windows: `.venv\Scripts\python samples\make_class_packet.py`).
