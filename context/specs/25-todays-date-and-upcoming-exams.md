# 25. Today's Date and Upcoming Exams

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.6 (subtasks 4.6.1 to 4.6.2)
- **Branch**: `feature/todays-date`
- **Estimate**: 3 h
- **Status**: Not started

## 1. Overview

This task tells the model today's date and makes the profile show exam dates, mark past ones and put the next one first.

Business value: "What should I revise today?" only works if the model knows what today is.

Relation to the roadmap: sixth task of Sprint 4. It needs specs 09, 11 and 21. Roadmap task 5.9 tests stale dates.

## 2. Goals and Non-Goals

**Goals**
- Every model call carries today's date.
- Upcoming exams come soonest first.
- Past exams are marked and kept.

**Non-goals**
- Expiring or deleting old facts (out of scope).
- Times, time zones and reminders.
- A clock tool for the model.

## 3. Functional Requirements

**Date (subtask 4.6.1)**

1. `Agent` takes `today: date` from its caller. It does not read the clock.
2. The `system` text ends with `Today's date is YYYY-MM-DD.`

**Profile (subtask 4.6.2)**

3. `build_profile` takes `today`.
4. A dated fact shows its date. A date before today adds `(past)`.
5. Within `exam_date`, today and later come first, soonest first. Past ones follow, newest first (inferred).
6. Other categories keep newest first.
7. Past facts stay active and searchable.
8. `tests/test_profile.py` covers yesterday, today, tomorrow, several upcoming and several past. `tests/test_agent.py` asserts the date line with a fixed date.

## 4. Non-Functional Requirements

- **Reproducibility**: tests pass a fixed date.
- **Safety**: only the app's own date goes into `system`, never stored text.

## 5. User Stories

**US-1: Know today**
- Given a fixed date
- When a message runs
- Then the model call includes it.

**US-2: Next exam first**
- Given exams next week and next month
- When the profile is built
- Then next week comes first.

**US-3: Old exam**
- Given an exam yesterday
- When the profile is built
- Then it is marked past.

## 6. Dependencies

- Spec 09: `profile.py`. Spec 11: `event_date`. Spec 21: the agent.
- Libraries: standard library (`datetime`).
- External: none.

## 7. Data Model and Key Entities

No new types. Files changed: `agent.py`, `profile.py` and their tests.

## 8. Interface Contracts

```python
def build_profile(
    store: MemoryStore, max_facts: int, max_chars: int, today: date
) -> str | None: ...
```

`Agent.__init__` gains `today: date`. A profile line reads `[3] exam_date 2026-12-10 (past): Chemistry exam` (inferred).

## 9. Edge Cases and Error Handling

- **A chat past midnight**: the date stays that of session start.
- **An `exam_date` fact with no date**: listed after dated ones.
- **Many past exams**: they can take places from weak spots (see section 10).
- **Wrong system clock**: the marks follow it.

## 10. Open Questions and Assumptions

- **Open**: past exams sit inside the `exam_date` group, ahead of weak spots, and use up profile places. Recommended: move them to the end of the whole order. This spec keeps them in the group until you decide.
- **Contradiction flagged**: soonest-first replaces the "newest first" you chose, for exam dates only. You have not confirmed it.
- **Note**: if spec 13 added a cap, this signature gains its argument too.

## 11. Milestones

1. **M1** (1 h): date in `system` (4.6.1).
2. **M2** (1.5 h): profile dates and order (4.6.2).
3. **M3** (0.5 h): tests (4.6.2).
