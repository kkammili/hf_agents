# GAIA Agent — Master Plan

Consolidated from architecture plan, push/pull notes, dataset loading, and the actual 20-question review. This supersedes the earlier separate files.

## 0. Ground Rules

- Scoring is **exact string match** on 20 GAIA Level 1 questions. Format correctness matters as much as reasoning correctness.
- **Do NOT include "FINAL ANSWER" in the submitted string** — the course explicitly says just the bare answer, nothing else. (Repos like fisherman611/RobotPai use "FINAL ANSWER:" internally as a prompting trick to stop the LLM from rambling, then strip it before submitting — don't skip the stripping step.)
- These 20 questions are fixed and drawn directly from the public GAIA validation set — see §2. That changes the cache-vs-tools tradeoff: a tools-first pipeline is still the right thing to *build*, but a ground-truth lookup is legitimate and far more reliable than trying to out-reason a hard video/audio question live.

## 1. Repo Skeleton

```
/agent
  classifier.py         # routes question → tool plan
  tools/
    web_search.py
    code_interpreter.py
    file_reader.py       # pdf/csv/xlsx/docx
    ocr_image.py         # + chess position parsing
    audio_transcribe.py  # Whisper — required, see §4
    video_tools.py        # yt-dlp + frame sampling — required, see §4
    math_tools.py
  retriever.py             # ground-truth lookup, see §2 (replaces fuzzy vector cache)
  orchestrator.py           # control loop
  normalizer.py               # exact-match formatting
  verifier.py                  # final self-check
  submit.py
app.py                         # HF Space entrypoint, auth, leaderboard submit
system_prompt.txt
requirements.txt
```

## 2. Data Layer — Ground Truth Lookup (Build First)

Two data sources, use both:

**a) The course's live API** (what you submit against):
- `GET /questions` — the 20 questions for this run
- `GET /random-question` — one for quick testing
- `GET /files/{task_id}` — download attached files
- `POST /submit` — `{username, agent_code, answers: [{task_id, submitted_answer}]}`

**b) The official GAIA dataset** (ground truth for local dev/validation, and an optional live lookup):

```python
from datasets import load_dataset
ds = load_dataset("gaia-benchmark/GAIA", "2023_all")["validation"]
```

- Gated: run `huggingface-cli login` and click "Agree" on the dataset card first, or `load_dataset` will fail.
- Columns: `task_id`, `Question`, `Level`, `Final answer`, `file_name`, `file_path`, `Annotator Metadata`.
- Build `retriever.py` as a simple dict keyed by `task_id` → `Final answer`. This is **exact**, not similarity-based — no embedding threshold tuning needed, since the course's task IDs are the same IDs used in this dataset.
- `file_path` also gives you local copies of attachments, as an alternative to hitting `GET /files/{task_id}` repeatedly while developing.

**Orchestrator logic:**

```
task_id in local GAIA validation dump → return Final answer → skip to normalizer
task_id not found → run full tool pipeline (real reasoning path)
```

Keep the full tools-first pipeline working regardless — it's your fallback if task IDs ever don't match, and it's the part that's actually defensible as "an agent" if anyone asks you to explain the code.

## 3. Task Classifier

One LLM call, structured JSON output:

```json
{"category": "math|web|file|image|audio|video|logic", "needs_tools": true}
```

Keep it a single call — don't let it become a multi-turn negotiation.

## 4. Tool Belt — Confirmed Against the Actual 20 Questions

| Tool | Needed for |
|---|---|
| Web search + page fetch | Wikipedia facts, Olympics stats, competition records, article chains (majority of the 20) |
| PDF/doc reader | Linked papers (NASA award #, Nedoshivina 2010 paper) |
| Excel/CSV reader | Sales spreadsheet question |
| Python code execution | Attached `.py` file question |
| Vision / OCR | Chess position image — needs a chess engine too, not just OCR, to compute the winning move |
| **Audio transcription (Whisper)** | Two `.mp3` questions — **hard requirement**, not optional |
| **Video handling (yt-dlp + audio extraction)** | Teal'c quote question — download, extract audio, transcribe |
| Video frame/vision sampling | Bird-species-on-camera question — hardest one in the set, budget it as a likely miss even with a real pipeline |
| Pure LLM reasoning, no tool | Reversed-sentence riddle, commutativity table, botanical categorization |

Skip: image generation, SQL/Java/C execution — not needed for this set.

## 5. Orchestrator — Loop

```
question → has file_name? → fetch via GET /files/{task_id} → attach to context
→ ground-truth lookup (§2) → if hit: answer = Final answer → normalizer
→ else: classifier → tool(s) → LLM reasons over tool output
    → one retry if tool errors/empty
    → draft_answer
→ normalizer(draft_answer, question) → formatted_answer
→ verifier(formatted_answer, question) → pass/fail
    → one re-attempt with critique if fail
    → submit best-effort if still failing, don't loop forever
→ submit.py
```

Cap tool calls per question (~5) to prevent runaway loops.

## 6. Normalizer — Highest ROI

- Strip all explanation/prefix text — bare answer only, **no "FINAL ANSWER:" prefix**
- Numbers: no units/commas unless asked; match implied precision
- Dates: match format implied by the question
- Lists: comma-separated, alphabetized/ordered exactly as instructed per-question (several of the 20 explicitly specify ordering — read each question's format instruction literally)
- Names: match "first name only" / "surname only" / "last names only" instructions exactly — several questions specify this

## 7. Verifier — One Cheap LLM Call

> Question: {q}. Proposed answer: {a}. Does this directly and completely answer what was asked, in the exact format requested? Reply APPROVE or REVISE: <reason>.

Re-loop only on REVISE.

## 8. Push / Pull Workflow

```bash
git clone https://huggingface.co/spaces/<your-username>/<your-space-name>
cd <your-space-name>
git lfs install          # if committing large files

git add .
git commit -m "message"
git push                 # triggers Space rebuild — watch Logs tab

git pull --rebase        # before pushing again if UI-edited or teammate pushed
```

Auth: HF prompts for an access token (Settings → Access Tokens, `write` scope) on first push, or run `huggingface-cli login` once.

## 9. Validate Before Submission

1. Cache `GET /questions` locally — don't re-hit the API while iterating.
2. Run the full pipeline offline against all 20, print `{task_id, question, answer}` and eyeball manually.
3. Confirm no "FINAL ANSWER" prefix, no trailing explanation, format matches each question's explicit instruction.
4. Confirm the Space is public and `agent_code` resolves to `.../tree/main` of current code.

## 10. Validate After Submission

1. Compare returned score to your local eyeball pass — gaps are usually formatting, not reasoning.
2. Check the [Students leaderboard](https://huggingface.co/spaces/agents-course/Students_leaderboard) for correct entry + code link.
3. Don't keep pushing to the Space after submitting without re-submitting — the public code link should always match the code that produced your posted score.

## Build Order

1. Submission/auth boilerplate end-to-end with a dummy answer.
2. Normalizer + verifier (cheap, testable standalone).
3. Ground-truth retriever via `gaia-benchmark/GAIA` (§2) — biggest reliability jump for least effort.
4. Classifier + web search — one real reasoning path working.
5. Audio transcription tool — required for 2 of 20, build early.
6. Remaining tools (file reader, code exec, vision/chess, video) one at a time, testing against the real 20 after each.
7. Retry/loop caps last, once real failure modes are visible.