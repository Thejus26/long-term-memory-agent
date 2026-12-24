# Recall Check with Real Embeddings

Spec: `context/specs/10-recall-check-with-real-embeddings.md` (roadmap task 2.5).

All facts below are made up. Questions were written before the first live run and must not be reworded to turn misses into hits.

## Facts

| ID | Category | Fact |
|---|---|---|
| F1 | `goal` | Wants to pass the introductory calculus final with at least 85 percent. |
| F2 | `goal` | Aims to finish reading the first six chapters of the organic chemistry textbook before spring break. |
| F3 | `exam_date` | Has a linear algebra midterm scheduled for 2027-02-14. |
| F4 | `exam_date` | Has a European history essay exam on 2027-03-08. |
| F5 | `weak_spot` | Struggles with integration by parts when trigonometric functions are involved. |
| F6 | `weak_spot` | Frequently mixes up mitosis and meiosis stages during cell division quizzes. |
| F7 | `subject` | Currently enrolled in an introductory macroeconomics course focused on fiscal policy. |
| F8 | `subject` | Taking a beginner Spanish conversation class twice a week. |
| F9 | `preference` | Prefers concise bullet-point summaries over long paragraphs when reviewing notes. |
| F10 | `preference` | Studies best in 25-minute Pomodoro blocks with short breaks in between. |

## Questions

| ID | Expected | Type | Question |
|---|---|---|---|
| Q1 | F1 | Direct | What score am I targeting on my calculus final? |
| Q2 | F2 | Paraphrase | How much of the carbon-compounds book should I get through before the holiday? |
| Q3 | F3 | Direct | When is my linear algebra midterm? |
| Q4 | F4 | Paraphrase | What date is the written test on the past events of the continent? |
| Q5 | F5 | Paraphrase | Which calculus technique involving sine and cosine gives me the most trouble? |
| Q6 | F6 | Direct | What do I confuse in cell division? |
| Q7 | F7 | Paraphrase | Which class covers government spending and the broader economy? |
| Q8 | F8 | Direct | What language course am I taking? |
| Q9 | F9 | Paraphrase | How do I like my revision material formatted? |
| Q10 | None | Unrelated | What is the best recipe for homemade sourdough bread? |

## Settings

- **Date:** 2026-12-24
- **Embedding model:** `BAAI/bge-small-en-v1.5` (`DEFAULT_EMBEDDING_MODEL`)
- **Library:** `fastembed==0.9.1`
- **Model cache directory:** `data/models` (`DEFAULT_MODEL_CACHE_DIR`)
- **`TOP_K`:** `5` (`DEFAULT_TOP_K`)
- **Database:** temporary `tmp_path` SQLite file (never `data/memory.db`)

## Results

Run command:

```powershell
.\.venv\Scripts\python.exe -m pytest -q -m live tests\test_live_recall.py --log-cli-level=INFO
```

Summary: **9/9** in-scope questions returned the expected fact within `TOP_K = 5` (all at rank 1). Test exited 0 (`1 passed in 1.95s`).

| ID | Type | Expected | Outcome | Rank | Score | Top-5 Returned (`ID:score`) |
|---|---|---|---|---|---|---|
| Q1 | Direct | F1 | HIT | 1 | `0.7838` | `F1:0.7838, F5:0.5976, F3:0.5853, F9:0.5447, F4:0.5403` |
| Q2 | Paraphrase | F2 | HIT | 1 | `0.6629` | `F2:0.6629, F1:0.5952, F8:0.5669, F4:0.5545, F7:0.5498` |
| Q3 | Direct | F3 | HIT | 1 | `0.8531` | `F3:0.8531, F1:0.6144, F7:0.6013, F4:0.5965, F5:0.5761` |
| Q4 | Paraphrase | F4 | HIT | 1 | `0.7578` | `F4:0.7578, F3:0.5556, F1:0.5291, F2:0.5042, F6:0.4999` |
| Q5 | Paraphrase | F5 | HIT | 1 | `0.7696` | `F5:0.7696, F1:0.6362, F8:0.5054, F3:0.4897, F6:0.4884` |
| Q6 | Direct | F6 | HIT | 1 | `0.7724` | `F6:0.7724, F5:0.5896, F3:0.5211, F1:0.4746, F7:0.4743` |
| Q7 | Paraphrase | F7 | HIT | 1 | `0.6688` | `F7:0.6688, F4:0.5141, F3:0.4881, F1:0.4831, F8:0.4790` |
| Q8 | Direct | F8 | HIT | 1 | `0.6733` | `F8:0.6733, F7:0.6374, F1:0.6153, F4:0.5995, F2:0.5282` |
| Q9 | Paraphrase | F9 | HIT | 1 | `0.6541` | `F9:0.6541, F1:0.5471, F6:0.5188, F5:0.5178, F7:0.5000` |
| Q10 | Unrelated | None | N/A | — | — | `F6:0.4330, F8:0.4154, F5:0.4129, F10:0.4082, F1:0.3895` |

### Observations

- **Direct vs. paraphrase:** Direct matches (Q1, Q3, Q6, Q8) scored `0.6733`–`0.8531`; paraphrases without shared key words (Q2, Q4, Q5, Q7, Q9) scored `0.6541`–`0.7696`. All 9 ranked #1.
- **Unrelated question (Q10):** Because `MemoryStore.search` has no similarity threshold, Q10 still returned 5 facts, with scores between `0.3895` and `0.4330`. The highest unrelated score (`0.4330`) is `0.2211` below the lowest true hit (`0.6541` for Q9).
- **Wrong facts in on-topic questions:** they score much higher than anything Q10 returned, up to `0.6374` (F7 for Q8), only `0.0167` below the lowest true hit.

## Decision

**Pass rule for roadmap task 5.11:** at least 8 of the 9 in-scope questions (Q1 to Q9) return the expected fact within `TOP_K`. Q10 has no expected fact, so it is not scored. This replaces the "8 of 10" wording for this question set.

**Keep `TOP_K = 5` (`DEFAULT_TOP_K`).**

- All 9/9 in-scope questions (direct and paraphrased) already retrieved the expected fact at rank 1, so increasing `TOP_K` would only add irrelevant facts to the model's context.
- Decreasing `TOP_K` is unnecessary at this small 10-fact scale because headroom below rank 1 provides useful margin once the store grows and contains competing/similar facts (to be re-evaluated in roadmap task 5.11).
- No similarity threshold is added in this feature (non-goal). A threshold around `0.50`–`0.55` would drop every result for Q10 but would keep many wrong facts in on-topic questions. One unrelated question is too few to choose a value; revisit only if irrelevant facts prove distracting in live sessions.
