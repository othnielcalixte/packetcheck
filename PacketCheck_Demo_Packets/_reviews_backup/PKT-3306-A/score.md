# Score: PKT-3306-A

Story issues compared to `answer_key_PKT-3306-A.json` (plain Python, no AI). 2026-12-01T10:11:49.

| Model | Caught | Severity right | Missed | Extra — review | Verdict |
|---|---|---|---|---|---|
| claude:claude-sonnet-5-5 | **10/10** | 9/10 | 0 | 9 | NOT READY ✓ |

## claude:claude-sonnet-5-5

Story: `story-claude_claude-sonnet-5-5.json` (updated 2026-12-01T10:11:33)

| Error | Result | Story issue | Found by | Severity (key → story) | Matched on |
|---|---|---|---|---|---|
| F01 | CAUGHT | I04 Wrong revision referenced: 02_PSW_3306-1180.pdf | cross-check | major → major | values REV C (1/1) |
| F02 | CAUGHT | I09 Control plan bore Ra limit still Ra 1.6, not Rev C 0.8 | model | major → major | values 0.8, 1.6, REV C (3/3) |
| F03 | CAUGHT | I10 PFMEA still describes 3-axis mill M-12 | model | major → major | values HF-3306, M-12, PFMEA, STEP 30 (4/4) |
| F04 | CAUGHT | I08 BG-11 gage R&R 24.6% fails <10% but marked PASS | model | critical → critical | values 24.6, PASS (2/2) |
| F05 | CAUGHT | I01 Out-of-tolerance result: 09_Dimensional_Results.xlsx | cross-check | critical → critical | values 0.05, 6.35, 6.4, 6.412, PASS (5/5) |
| F06 | CAUGHT | I03 Part number problem: 10_Capability_Study.pdf | cross-check | major → major | values 3306-1108, 3306-1180 (2/2) |
| F07 | CAUGHT | I17 Passivation certified to ASTM A380, not A967 | model | major → major | values ASTM (1/2) |
| F08 | CAUGHT | I14 OQ report approved before OQ execution | model | major → major | values 2026-10-12, 2026-10-14, 2026-10-20, BEFORE (4/4) |
| F09 | CAUGHT | I15 PR-07 calibration expired before OQ runs | model | major → major | values 2026-09-30, 2026-10-14, PR-07 (3/3) |
| F10 | CAUGHT | I02 Missing document: 03_PPAP_Checklist.xlsx | cross-check | critical → minor ⚠ | 4/7 key words |

**Extra — review (9):** story issues that match no planted error. Not necessarily wrong: the key lists only what was planted.

- I05 [major, open, cross-check] Missing document: 01_Cover_Letter_CR-2026-1122.docx
- I06 [minor, open, model] No IQ/PQ records for new Cell 4 equipment
- I07 [minor, open, model] Cover letter and checklist lack signatures
- I11 [major, open, model] No gage R&R for profilometer PR-07 (bore Ra)
- I12 [major, open, model] Bore and Ra capability rest on unqualified gages
- I13 [minor, open, model] Material cert lacks certifier, mill ID and mechanical data
- I16 [major, open, model] OQ bore results measured on failed gage BG-11
- I18 [major, open, model] Passivation cert unsigned, no certifier or lot link
- I19 [minor, open, model] OQ report states no acceptance limits or data
