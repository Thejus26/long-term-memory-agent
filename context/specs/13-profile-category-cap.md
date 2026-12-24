# 13. Keep One Category from Filling the Profile

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.8 (subtasks 2.8.1 to 2.8.2)
- **Branch**: `feature/profile-category-cap`
- **Estimate**: 2 h
- **Status**: Not started

## 1. Overview

This task asks you whether one category may fill the whole startup profile, then applies the answer in `profile.py`.

Business value: with ten goals saved, today's rule would hide your next exam date.

Relation to the roadmap: eighth task of Sprint 2. It needs spec 09. It is "nice-to-have".

## 2. Goals and Non-Goals

**Goals**
- You choose the rule, with the problem shown.
- A test shows the chosen behavior.

**Non-goals**
- Changing `MAX_PROFILE_FACTS`.
- Ranking facts by meaning or by how often they are recalled.
- Date ordering (roadmap task 4.6).

## 3. Functional Requirements

**Decision (subtask 2.8.1)**

1. Assumed outcome: each category is capped. If you keep the current rule instead, `profile.py` does not change and only the test of requirement 4 is added.
2. You are shown a case with more than ten goals and these options:

| Option | Effect |
|---|---|
| Cap each category (recommended) | no category hides another. Free places are filled in the normal order |
| Reserve places for exam dates | exams are safe, other categories can still crowd |
| Keep the current rule | simplest. Exams can drop out |

3. The answer, and the cap's number if there is one, are recorded in `project-overview.md`.

**Change (subtask 2.8.2)**

4. `tests/test_profile.py` covers more than ten goals plus one exam date and shows the chosen result.
5. With a cap: a first pass takes up to the cap from each category in order. A second pass fills the remaining places from the leftover facts in the same order (inferred).
6. The block never holds more than `MAX_PROFILE_FACTS` facts.
7. The tests also cover: one category only (all places are still used) and empty categories.

## 4. Non-Functional Requirements

- **Boundedness**: the total limit is unchanged.
- **Reproducibility**: the same database gives the same block.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Exam stays visible**
- Given twelve goals and one exam date, with a cap chosen
- When the profile is built
- Then the exam date is in it.

**US-2: No wasted places**
- Given only goals
- When the profile is built
- Then it still holds ten.

**US-3: Keep the old rule**
- Given you choose no cap
- When the profile is built
- Then it behaves as in spec 09.

## 6. Dependencies

- Spec 09: `profile.py`.
- Libraries: standard library.
- External: your decision.

## 7. Data Model and Key Entities

Possibly one constant for the cap, in `config.py` and passed to `build_profile`. Files changed: `profile.py`, `config.py`, `tests/test_profile.py`, `context/project-overview.md`.

## 8. Interface Contracts

With a cap, `build_profile(store, max_facts, max_chars, max_per_category)`. The parameter name is inferred.

## 9. Edge Cases and Error Handling

- **Cap times five is under ten**: the second pass fills the rest.
- **Cap of zero or less**: `ConfigError` when settings load.
- **Fewer facts than places**: all are shown.

## 10. Open Questions and Assumptions

- **Open** (roadmap task 2.8): the rule and the number. No number is assumed.
- **Assumption**: the cap, if chosen, is the same for every category.

## 11. Milestones

1. **M1** (0.5 h): show the case and record your choice (2.8.1).
2. **M2** (1 h): apply it (2.8.2).
3. **M3** (0.5 h): tests (2.8.2).
