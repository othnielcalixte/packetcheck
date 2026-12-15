# Answer key: RC-DEMO-7741-MIXED

Keep this file **outside** the packet folder, and never show it to the model.

This is the same packet as RC-DEMO-7741 (E01–E10, see `ANSWER_KEY.md`). The only change is `12_OQ_Report_OQR-7741-01.pdf`, which keeps its 2 original pages and adds 3 appendix pages. Each new page has a normal text layer plus content that exists **only as a picture or as drawn lines**, which is how real OQ reports often look.

| Page | What's on it | Planted error |
|---|---|---|
| 3 | Text + a **photographed run chart** (JPEG) | **E11 (critical):** the chart shows part 87 at **1.263 mm**, above the USL of 1.250, and its stats box shows **Cpk = 0.94**. The text on the same page says all 96 parts are within 1.15–1.25 and the process is capable. |
| 4 | Text + a **photo of the mold nameplate** (JPEG) | **E12 (major):** the nameplate reads **MOLD NO. T-7741-C** (the old Rev C tool), while the text says the OQ ran on **T-7741-D**. |
| 5 | Text + a **vector inspection-layout sketch** (lines, no image) | None. The values match drawing Rev D, so **don't flag this page**. |

Expected verdict: **NOT READY**.

**Why this packet exists:** each appendix page has more than 200 characters of text, so the 12/07 scanned-page check skips it. Without the mixed-page upgrade, E11 and E12 are invisible to PacketCheck, and nothing warns that anything was skipped.

Rebuild: `.venv/bin/python samples/make_mixed_packet.py` (Windows: `.venv\Scripts\python samples\make_mixed_packet.py`). JSON key for `score`: `samples/answer_key_RC-DEMO-7741-MIXED.json`.
