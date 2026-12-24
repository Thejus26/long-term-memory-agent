# 35. Stale-Fact Scenarios

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.9 (subtasks 5.9.1 to 5.9.2)
- **Branch**: `feature/stale-fact-scenarios`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

This task adds three scenarios about outdated facts, the main risk of this project.

Business value: quoting an old exam date is worse than not remembering it.

Relation to the roadmap: it needs specs 18, 25 and 30. Spec 36 runs them live.

## 2. Goals and Non-Goals

**Goals**
- A moved exam, a past exam and a changed weak spot are checked in a new session.

**Non-goals**
- Automatic expiry (out of scope).
- Changing the profile rules.
- Live runs (spec 36).

## 3. Functional Requirements

**Document (subtask 5.9.1)**

1. `docs/scenarios.md` adds `moved-exam`, `past-exam` and `changed-weak-spot`.
2. Each states the old value, the new one and what must not be quoted.

**Replays (subtask 5.9.2)**

3. `moved-exam`: the old date is in no model call of a new session.
4. `changed-weak-spot`: the old weak spot is in no model call of a new session.
5. `past-exam`: the profile marks it `(past)`, and a later exam comes first.
6. `tests/test_scenarios.py` replays all three with fixed dates.

## 4. Non-Functional Requirements

- **Reproducibility**: fixed dates, no system clock.
- **Isolation**: `tmp_path` only.

## 5. User Stories

**US-1: Moved exam**
- Given the exam moved
- When you ask next session
- Then only the new date is known.

**US-2: Past exam**
- Given an exam last week
- When you ask what to revise
- Then it is shown as past.

**US-3: Improved**
- Given you replaced a weak spot
- When a new session starts
- Then the old one is gone.

## 6. Dependencies

- Spec 18: dates in tools. Spec 25: today's date. Spec 30: scenario data.
- Libraries: `pytest`.
- External: none.

## 7. Data Model and Key Entities

Changes to `docs/scenarios.md`, `tests/scenario_data.py`, `tests/test_scenarios.py`.

## 8. Interface Contracts

The record from spec 30, with `must_not_appear` holding the old value in each written form used.

## 9. Edge Cases and Error Handling

- **New fact quoting the old value** ("moved from 14 January"): the stale date would persist. The scenario fails.
- **Date written differently**: check both `2027-01-14` and `14 January`.
- **Past exam still searchable**: correct, past facts are kept.
- **A scripted replay**: proves the store and profile, not the model's choice.

## 10. Open Questions and Assumptions

- **Note**: subtask 5.9.2 speaks of replaced values. A past exam is not replaced, so requirement 5 checks marking and order.
- **Open** (spec 25): where past exams sit in the profile.
- **Open** (spec 18): the same text with a new date and no `replaces_id`.

## 11. Milestones

1. **M1** (1 h): the three scenarios (5.9.1).
2. **M2** (1.5 h): moved exam and weak spot replays (5.9.2).
3. **M3** (1 h): past exam replay (5.9.2).
