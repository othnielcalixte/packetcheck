# PacketCheck Demo Packets (fictional, safe for class)

| Folder | What it is | Expected result |
|---|---|---|
| `packets/PKT-3306-A/` | 15-file PPAP change packet with **10 planted errors** | **NOT READY** |
| `packets/PKT-3306-B/` | The same packet with every error fixed (16 files) | **READY** |
| `answer_keys/` | `ANSWER_KEY_PKT-3306-A.md` to show the class; JSON keys for `score.py` (same format as RC-DEMO-7741) | |

PacketCheck was never tuned on this packet. The part, supplier, change type and error details are all new, so a good result shows it works on documents it has never seen.

## Setup
1. Copy `packets/PKT-3306-A` and `packets/PKT-3306-B` into your project's `samples/` folder.
2. Copy the answer-key files into `samples/` **next to** the packets, never inside them. The tool must not see the key.

## Before class
Run both packets once at home. Results are cached, so re-running them live is instant and free, and the demo still works if the Wi-Fi drops.

## Demo flow (about 5 minutes)
1. **The problem:** "This is 15 documents. Reviewing them by hand takes hours, and a chatbot can only take a few at a time."
2. **Run PacketCheck on PKT-3306-A** and show the verdict: **NOT READY**.
3. **Pick 2–3 findings** and show what, where and why. Good picks:
   - **F02:** the control plan allows Ra 1.6, but the drawing requires Ra 0.8. It takes two documents to catch.
   - **F08:** QA approved the report two days before the test was run.
   - **F06:** the part number has two digits swapped in one document.
4. **Open the answer key** and run `score.py` to show caught vs. missed vs. false alarms.
5. **Run PKT-3306-B (clean):** the verdict is **READY**. It doesn't just flag everything.
6. **Quote check:** every finding quotes the source, and the quotes are verified against the actual file text.

## Rebuild
`python make_demo_packet.py` (needs reportlab, python-docx and openpyxl) recreates both packets and keys in `out/`.
