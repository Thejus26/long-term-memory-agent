# 10. Recall Check with Real Embeddings

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.5 (subtasks 2.5.1 to 2.5.2)
- **Branch**: `feature/recall-check`
- **Estimate**: 3 h
- **Status**: Not started

## 1. Overview

This task writes a small set of made-up facts and questions, runs them through the store with the real embedding model and records what comes back.

Business value: it shows by measurement, not guesswork, whether search finds the right memory.

Relation to the roadmap: fifth task of Sprint 2. It needs spec 07. Roadmap task 5.11 re-runs it against the target of 8 in 10. It is "should-have".

## 2. Goals and Non-Goals

**Goals**
- A reusable question set.
- Recorded hits and misses.
- A reasoned decision to keep or change `TOP_K`.

**Non-goals**
- Meeting the 8 in 10 target (roadmap task 5.11).
- Testing what the model saves or whether it searches.
- Comparing several embedding models.
- Adding a similarity threshold.

## 3. Functional Requirements

**Question set (subtask 2.5.1)**

1. `docs/recall-check.md` holds about ten made-up facts and ten questions, each with the expected fact.
2. The questions include paraphrases that share no key words and one question that matches nothing.

**Run (subtask 2.5.2)**

3. A test marked `live` saves the facts into a `tmp_path` database with the real embedder and searches each question with `TOP_K`.
4. It reports, per question, whether the expected fact was returned, at which position and with what score.
5. `docs/recall-check.md` records the results, the date, the model, `TOP_K` and the decision to keep or change it.
6. A change to `TOP_K` updates `config.py`, `coding-standards.md` and the other documents that state it, after asking the user.
7. The test module is `tests/test_live_recall.py` (inferred). It fails only if the run itself breaks, not on a missed question.

## 4. Non-Functional Requirements

- **Privacy**: every fact is made up.
- **Isolation**: the default test run skips it. Nothing is written to `data/memory.db`.
- **Reproducibility**: the question set and settings are recorded with the results.

## 5. User Stories

**US-1: Measure recall**
- Given the model is available
- When `pytest -q -m live` runs
- Then each question's result is reported.

**US-2: Default run stays offline**
- Given `pytest -q`
- When it runs
- Then this test is skipped.

**US-3: Nothing to find**
- Given the unrelated question
- When it is searched
- Then its scores are recorded, showing what a poor match looks like.

## 6. Dependencies

- Spec 07: the store. Through it, spec 06: the embedder.
- Libraries: `fastembed`, `pytest`.
- External: the model download.

## 7. Data Model and Key Entities

Not applicable. Files: `docs/recall-check.md`, `tests/test_live_recall.py`.

## 8. Interface Contracts

| Command | Expected result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | the recall test is skipped |
| `.\.venv\Scripts\python.exe -m pytest -q -m live tests\test_live_recall.py` | results reported, exit 0 |

`docs/recall-check.md` headings: Facts, Questions, Settings, Results, Decision.

## 9. Edge Cases and Error Handling

- **Model cannot download**: the live test fails with `EmbeddingError`. Record that no result exists.
- **Fewer than `TOP_K` facts**: every fact is returned, which would prove nothing. Keep more facts than `TOP_K`.
- **Unrelated question**: search has no threshold, so it still returns facts. Note this in the results.
- **`print` in tests**: ruff forbids it. Results are reported through logging.

## 10. Open Questions and Assumptions

- **Assumption**: the test module name.
- **Assumption**: "about ten" means exactly ten questions, so task 5.11's "8 of 10" applies.
- **Open**: whether irrelevant results need a score threshold. Decide after seeing the scores.

## 11. Milestones

1. **M1** (1 h): facts and questions (2.5.1).
2. **M2** (1.5 h): live test and run (2.5.2).
3. **M3** (0.5 h): results and `TOP_K` decision recorded (2.5.2).
