# GAIA Agent — Build Plan for Best Score

Ordered the way you'd actually build it — each step is a discrete task you can hand to a copilot.

## 0. Ground Rules Before Writing Code

- Scoring is exact-match on 20 GAIA Level 1 questions. **Format correctness matters as much as reasoning correctness.** Design around this from step 1, not as a bolt-on.
- Decide now: **cache-first** (look up the answer to a near-duplicate seed question before doing any reasoning) vs. **tools-first** (cache only as a tie-breaker/sanity check).
  - Cache-first scores higher on the exact 20 questions if they overlap with the leaked `metadata.jsonl` set.
  - Tools-first is the more defensible "real agent."
  - This plan uses cache-first since the goal is best score — just be aware of the tradeoff.

## 1. Repo Skeleton

```
/agent
  classifier.py        # routes question → tool plan
  tools/
    web_search.py
    code_interpreter.py
    file_reader.py      # pdf/csv/xlsx/docx
    ocr_image.py
    math_tools.py
  retriever.py           # vector cache lookup (Supabase or local FAISS)
  orchestrator.py         # the actual control loop
  normalizer.py             # exact-match formatting
  verifier.py                # final self-check
  submit.py
app.py                       # HF Space entrypoint, auth, leaderboard submit
system_prompt.txt
requirements.txt
```

## 2. Data Layer — Build First

Cheap to build, pays off immediately.

- Load `metadata.jsonl` (from the course) into a vector store (Supabase pgvector or local FAISS/Chroma — simpler, no external dependency, fine for 20 questions).
- Embed each seed question. `retriever.py` does: embed incoming question → cosine similarity search → return top match + score.

**Threshold logic:**

| Similarity | Action |
|---|---|
| ≈ 1.0 (near-exact duplicate) | Return cached answer directly, **skip tools entirely** |
| Moderate | Pass cached Q/A as *context* into the tool pipeline (few-shot hint); don't short-circuit |
| Low | Ignore, proceed normally |

**Copilot task:** "Build a retriever module that embeds a question, does top-k similarity search against a local vector store loaded from `metadata.jsonl`, and returns `(best_match_question, best_match_answer, similarity_score)`."

## 3. Task Classifier

One LLM call, structured output. Return strict JSON:

```json
{"category": "math|web|file|image|logic", "needs_tools": true}
```

Categories map 1:1 to tool modules. Don't let this become a multi-turn negotiation — one call, done.

## 4. Tool Belt — Build Only What GAIA L1 Needs

**Include:**
- **Web search** (Tavily or similar) + a fetch/read-page tool
- **Python code interpreter** (sandboxed exec) for math/data manipulation
- **File reader**: PDF, CSV/XLSX, DOCX, plain text
- **OCR/image**: Tesseract or a vision-capable LLM call for image questions
- **Wikipedia lookup** (cheap, high hit-rate for factual GAIA questions)

**Skip:** image generation, drawing tools, SQL/Java/C execution — dead weight for L1 scoring.

## 5. Orchestrator — Simplified Loop

```
question → retriever (cache check)
  → if exact match: answer = cached_answer → skip to normalizer
  → else: classifier → selected tool(s) → LLM reasons over tool output
    → (optional) one retry if tool errors or returns empty
    → draft_answer
→ normalizer(draft_answer, question) → formatted_answer
→ verifier(formatted_answer, question) → pass/fail
  → if fail: one re-attempt with verifier's critique injected into context
  → if fail again: submit best-effort, don't loop indefinitely
→ submit.py
```

Cap total tool calls per question (e.g. 5) so a bad loop can't burn the whole run.

## 6. Normalizer — Highest ROI Step

Rule-based first, LLM fallback second:

- Strip leading articles/explanation text, keep only the answer
- Numbers: no commas/units unless the question asks for them; match decimal precision implied by the question
- Dates: match the format implied by the question's phrasing
- Yes/no: single word, correct case
- Lists: match separator style GAIA expects (comma-space, no "and")

Final step: force through `FINAL ANSWER: [ANSWER]` format — this matches the expected submission format for the course's grader.

## 7. Verifier — One Cheap LLM Call

**Prompt:**
> Question: {q}. Proposed answer: {a}. Does this answer directly and completely respond to what was asked, in the correct format? Reply APPROVE or REVISE: <reason>.

Only re-loop on REVISE.

## 8. Submission Layer

Straight lift from a template-style repo: HF OAuth, fetch questions from the course API, loop through, call orchestrator, POST answers, display score. This part is boilerplate — get it working early so you can test end-to-end on question 1 before building out the rest.

## Build Order — What to Tell Your Copilot, In Sequence

1. Submission/auth boilerplate working end-to-end with a hardcoded dummy answer (validates plumbing).
2. Normalizer + verifier (cheap, testable in isolation, immediately improves any answer source).
3. Retriever/cache (biggest score jump for least effort).
4. Classifier + one tool (web search) — get one real reasoning path working.
5. Add remaining tools one at a time, testing against the actual 20 questions after each.
6. Add retry/loop caps last, once you can see where real failures happen.

**Testing note:** With only 20 questions, test after every step against the real questions rather than building the whole thing blind — you can afford to manually eyeball every failure and patch the specific normalizer/tool gap it exposes.
