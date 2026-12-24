# 37. Recall Target

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.11 (subtasks 5.11.1 to 5.11.2)
- **Branch**: `feature/recall-target`
- **Estimate**: 2 h
- **Status**: Not started

## 1. Overview

This task re-runs the recall check on the finished store and compares it with 8 of 10.

Business value: it tells you whether search finds the right fact often enough.

Relation to the roadmap: "should-have". It needs spec 10, and should run after the store is final.

## 2. Goals and Non-Goals

**Goals**
- A recorded score and date.
- At least 8 of 10, or your acceptance of less.

**Non-goals**
- A new question set chosen to pass.
- Reranking or another store.

## 3. Functional Requirements

**Run (subtask 5.11.1)**

1. The test from spec 10 runs with the same facts and questions.
2. `docs/recall-check.md` records the score, date, model and `TOP_K`.
3. A question counts when its expected fact is in the results. The no-match question's counting is stated (section 10).

**Under target (subtask 5.11.2)**

4. Under 8, list options (wording, `TOP_K`, model) with what each costs, and ask before changing anything.
5. The task ends when the target is met or you accept the result, recorded in the file.

## 4. Non-Functional Requirements

- **Honesty**: every run is recorded, including failures.
- **Reproducibility**: same inputs as the first run.

## 5. User Stories

**US-1: Met**
- Given 9 of 10
- When recorded
- Then the task is done.

**US-2: Missed**
- Given 6 of 10
- When reviewed
- Then you choose an option.

**US-3: Model change**
- Given a new embedding model
- When chosen
- Then old databases cannot be opened with it.

## 6. Dependencies

- Spec 10: the question set and live test.
- Libraries: `fastembed`, already decided.
- External: none, beyond the one-time model download.

## 7. Data Model and Key Entities

Changes to `docs/recall-check.md` only, unless you choose a change.

## 8. Interface Contracts

`.\.venv\Scripts\python.exe -m pytest -q -m live tests\test_live_recall.py`

## 9. Edge Cases and Error Handling

- **Very few facts**: with close to `TOP_K` facts, a pass means little.
- **Changing questions to pass**: not allowed without saying so.

## 10. Open Questions and Assumptions

- **Open**: search has no threshold, so the no-match question cannot "return nothing". Until you decide on a threshold, it counts as a miss (inferred), so at least 8 of the other 9 must pass.
- **Contradiction flagged**: the task says "finished store" but depends only on task 2.5. Run it after task 3.5.

## 11. Milestones

1. **M1** (0.5 h): run (5.11.1).
2. **M2** (0.5 h): record (5.11.1).
3. **M3** (1 h): options and decision (5.11.2).
