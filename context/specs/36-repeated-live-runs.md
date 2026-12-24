# 36. Repeated Live Runs Within the Free Tier

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.10 (subtasks 5.10.1 to 5.10.3)
- **Branch**: `feature/repeated-live-runs`
- **Estimate**: 4.5 h
- **Status**: Not started

## 1. Overview

This task runs every scenario three times at no cost.

Business value: it measures your success target instead of trusting one lucky run.

Relation to the roadmap: it needs specs 31 and 35.

## 2. Goals and Non-Goals

**Goals**
- Free-tier limits recorded.
- A run can pause and resume.
- A pass or fail table for 3 runs of each scenario.

**Non-goals**
- Paid usage.
- Comparing models.
- Automatic judging by a model.

## 3. Functional Requirements

**Limits (subtask 5.10.1)**

1. `docs/llm-provider.md` records the current limits with source and date.

**Script (subtask 5.10.2)**

2. `scripts/run_live.py` takes a repeat count (default 1, inferred).
3. It waits between requests to stay within the recorded limits.
4. Each finished run is saved at once as `docs/transcripts/<scenario-slug>-run<N>.md`.
5. A rerun skips finished runs. A run stopped by a limit or error is not finished.
6. A completed run that failed is kept, not repeated.

**Review (subtask 5.10.3)**

7. Each run is reviewed, and a table shows pass or fail per scenario and run.
8. Any failure is brought to you before a prompt or code change.
9. `tests/test_run_live.py` covers repeat, resume and pacing with a fake clock.

## 4. Non-Functional Requirements

- **Cost**: zero spend.
- **Honesty**: no failed run is deleted to reach 3 of 3.
- **Privacy**: made-up data only.

## 5. User Stories

**US-1: Three runs**
- Given all scenarios
- When run three times
- Then a table shows each result.

**US-2: Daily limit**
- Given the limit is reached
- When you run again tomorrow
- Then only unfinished runs execute.

**US-3: One failure**
- Given 2 of 3 passed
- When you review
- Then it is reported as not met.

## 6. Dependencies

- Spec 31: the script. Spec 35: the stale-fact scenarios.
- Libraries: already decided ones.
- External: a free-tier Gemini key.

## 7. Data Model and Key Entities

Changes to `scripts/run_live.py`, `tests/test_run_live.py`, `docs/llm-provider.md`, `docs/transcripts/`.

## 8. Interface Contracts

```text
run_live.py [--repeat N]
```

The flag name is inferred.

## 9. Edge Cases and Error Handling

- **Interrupted while writing**: a half transcript does not count as finished.
- **Code or prompt changed after some runs**: the earlier results are stale. Start a new set.
- **Limits change**: update requirement 1's record.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: `project-structure.md` names transcripts `<scenario-slug>.md`. Repeats need a run number.
- **Assumption**: after a fix, all three runs of that scenario are redone and the old ones are kept in git history.

## 11. Milestones

1. **M1** (0.5 h): limits (5.10.1).
2. **M2** (2 h): repeat, pacing and resume (5.10.2).
3. **M3** (2 h): run and review (5.10.3).
