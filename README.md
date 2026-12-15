# PacketCheck

Reviews a whole submission packet (PPAP, change package, and so on) and says whether it's ready for approval. For every problem it reports **what** is wrong, **where** it is (file + page / sheet + row / section), and **why** it matters.

It's decision support: a human makes the approval decision.

## How it works
| Step | What happens | Status |
|---|---|---|
| 1. Read | Every PDF / Word / Excel / text file is split into labeled units (`page 3`, `sheet Control Plan`, `section: Summary of change`). Files are cached by fingerprint, so new files are the only ones re-read. | **done** |
| 2. Fact cards | The model reads each document **alone** and returns structured JSON: doc type, number, revision, part numbers, specs, results, dates, signatures, references, plus concerns visible inside that document. | **done** |
| 3. Quote check | Every quote the model gives is searched for in the source text. Not found = **UNVERIFIED** (possible made-up citation). | **done** |
| 4. Cross-check | Plain Python lines up part numbers, revisions, materials, specs and dates across all cards and flags mismatches. | next |
| 5. Story | Your story-file process: what's changing, why, whether it makes sense, open/closed issues, deliverables received vs. missing, verdict. | next |
| 6. Front end | Streamlit: upload, pick profile (Open Review / PPAP), instructions box, story, issues table, ask-the-packet chat. | next |

## Setup at home (Mac + VS Code, Claude or Gemini)
1. Unzip, then in VS Code use **File > Open Folder** on the `packetcheck` folder that contains this README.
2. Open the terminal (**Ctrl + `**):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   ```
3. **Cmd+Shift+P > "Python: Select Interpreter"** > pick the one inside `.venv`.
4. Open `.env` and paste your Anthropic key into the Claude block. To use Gemini instead, comment out the Claude block and uncomment the Gemini block.
5. Check everything:
   ```bash
   python -m packetcheck doctor
   ```
If `pip install` fails with "building wheel" or Rust errors, your Python is newer than a package supports yet. Install Python 3.13 and redo step 2.

## Compare Claude vs Gemini
Each model keeps its own cache and report, so switching models in `.env` and back never pays twice for the same file:
- `reviews/<packet>/cards.md` is the latest run.
- `reviews/<packet>/cards-claude_claude-sonnet-5-5.md` and `cards-gemini_gemini-2.5-flash.md` are kept side by side.

## Setup at work (Windows, company AI API)
```powershell
cd C:\path\to\packetcheck
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
notepad .env        # comment out the Gemini block, fill in the WORK block from the company API guide
.venv\Scripts\python -m packetcheck doctor
```
If `doctor` fails, the error shows what the gateway rejected (URL, header, model name). Fix that line in `.env` and run it again.

Before running real documents at work, confirm the API is approved for supplier documents. Keep the `reviews/` output folder on the work laptop only.

## Use it
```bash
streamlit run app.py                                              # the app: upload, review, talk to it
python -m packetcheck read  samples/RC-DEMO-7741                 # text extraction only, no AI
python -m packetcheck read  samples/RC-DEMO-7741 --show 06_      # print what was extracted from one file
python -m packetcheck cards samples/RC-DEMO-7741                 # fact cards (uses the model)
python -m packetcheck cards samples/RC-DEMO-7741 --only 09_ --force   # redo one file
python -m packetcheck crosscheck samples/RC-DEMO-7741            # compare across documents (no AI, free)
python -m packetcheck requests samples/RC-DEMO-7741              # add missing documents or say why they're missing
python -m packetcheck review samples/RC-DEMO-7741                # everything: cards, cross-check, story, verdict
python -m packetcheck score samples/RC-DEMO-7741                 # compare stories to the answer key (no AI)
python -m packetcheck ask samples/RC-DEMO-7741 "Which documents are missing?"   # cited answer
python -m pytest -q                                               # offline tests
```
Results go to `reviews/<packet>/`: `cards.md` / `cards.json` (one card per document) and `crosscheck.md` / `crosscheck.json` (problems found by comparing documents), and `story.md` / `story.json` (the review: what's going on, the change, deliverables, issues, verdict, questions for the supplier).

To try everything with no key and no internet, set `PROVIDER=fake` in `.env`. The fake model doesn't understand anything, but it plants two mistakes per file so you can watch the quote check catch them.

## Test packet
`samples/RC-DEMO-7741/` is a fictional PPAP change packet with 10 planted errors. `samples/ANSWER_KEY.md` lists them. **Never** put the answer key inside a packet folder.

## Files
| File | Purpose |
|---|---|
| `packetcheck/reader.py` | file inventory, duplicate detection, page/sheet/section extraction, cache |
| `packetcheck/prompts.py` | all prompt text (bump `PROMPT_VERSION` after edits so cards rebuild) |
| `packetcheck/schemas.py` | Pydantic schemas for fact cards and cross-check findings |
| `packetcheck/llm.py` | LangChain model client: Claude / Gemini / OpenAI-compatible / Azure / Ollama / fake |
| `packetcheck/cards.py` | builds, merges, quote-checks and caches fact cards |
| `packetcheck/verify.py` | quote check |
| `packetcheck/score.py` | scores each model's story against the answer key: caught / missed / extra — review |
| `packetcheck/story.py` | the review story: batches of fact cards → running story, issues opened/closed, guarded verdict |
| `packetcheck/crosscheck.py` | plain-Python checks across documents: part numbers, revision, material, specs, measurements, Cpk, calibration dates, submission dates, deliverables, PFMEA coverage |
| `packetcheck/__main__.py` | command line |
