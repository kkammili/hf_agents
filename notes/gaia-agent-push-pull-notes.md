Good catch to double check — and it's a good thing we did, because the actual course page has one detail that contradicts what I told you earlier. Let me fix that first, then walk through git push/pull and validation.
Correction: answer format
The official instructions say: do NOT include the text "FINAL ANSWER" in your submission — just the raw answer, nothing else. My earlier advice to force FINAL ANSWER: [ANSWER] was based on what fisherman611/RobotPai do internally, but that's their prompt-engineering trick to get the LLM to stop rambling — they still strip it before submitting. Your submit.py/normalizer should output the bare answer only. Fix that in your normalizer now before you build more on top of it.
The actual submission API (confirmed from the course page)

GET /questions — full list of the 20 eval questions
GET /random-question — one random question, for quick testing
GET /files/{task_id} — download any file attached to a question
POST /submit — send {username, agent_code, answers: [{task_id, submitted_answer}, ...]}, get back a score

agent_code has to be a public URL to your Space's code (.../tree/main), and scoring is exact string match — so this is where your normalizer earns its keep.
Push / pull workflow (HF Spaces = a git repo)
A Space is just a git repo with a special remote. Standard flow:
bash# one-time setup: duplicate the template on huggingface.co first (via the "Duplicate" button),
# then clone YOUR copy
git clone https://huggingface.co/spaces/<your-username>/<your-space-name>
cd <your-space-name>

# make sure git-lfs is set up if you'll commit large files (metadata.jsonl, csv caches, etc.)
git lfs install

# do your work, then push like normal
git add .
git commit -m "add retriever + normalizer"
git push
Pushing triggers an automatic rebuild of the Space — watch the "Logs" tab in the Space UI to catch build errors before you try to submit.
If you ever edit something through the web UI (e.g. quick fix to README.md metadata) or a teammate pushes, pull before you push again:
bashgit pull --rebase
Auth: HF will ask for a username + an access token (not your password) the first time you push — generate one under Settings → Access Tokens with write scope, or use huggingface-cli login once and it'll handle git credentials for you.
Validate before submission
Don't call POST /submit until you've dry-run locally — treat submission as expensive since your score is public on the leaderboard.

Local harness: hit GET /questions yourself, save the 20 questions to a local JSON file so you're not hammering the API while iterating.
Run your full pipeline offline against those 20, and print {task_id, question, your_answer} for manual eyeballing — with only 20 questions this takes a few minutes and catches obvious formatting misses (units, casing, stray "The answer is...").
Check the format contract: no "FINAL ANSWER" prefix, no trailing punctuation/explanation, matches what the question is actually asking for (single word vs. list vs. number).
Confirm your Space is public and the agent_code URL you'll submit actually resolves to .../tree/main of your current code — a private Space or stale link invalidates verification even if your score is good.

Validate after submission

The POST /submit response includes your score — check it against your local eyeball pass; if it's lower than expected, the gap is almost always formatting, not reasoning.
Check the Students leaderboard to confirm your entry appears with the correct code link.
Since the leaderboard is loosely policed (the course page explicitly says they may prune ungrounded scores), make sure the linked Space still reflects the code that produced that score — don't keep pushing changes to the same Space after submitting without re-submitting, or your public code link will misrepresent your result.
