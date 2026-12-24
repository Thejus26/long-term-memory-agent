# 23. Bounded Observations

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.4 (subtasks 4.4.1 to 4.4.2)
- **Branch**: `feature/bounded-observations`
- **Estimate**: 2 h
- **Status**: Not started

## 1. Overview

This task cuts long tool output before it enters the history.

Business value: one large result cannot fill the model's context or your quota.

Relation to the roadmap: fourth task of Sprint 4. It needs spec 21.

## 2. Goals and Non-Goals

**Goals**
- No tool result is longer than `MAX_OBSERVATION_CHARS`.
- A cut result says it was cut.

**Non-goals**
- Cutting user messages or model replies.
- Limiting the number of past turns (spec 26).
- Summarizing long results.

## 3. Functional Requirements

**Truncation (subtask 4.4.1)**

1. A longer result is cut and ends with `... [truncated, N more characters]`, where `N` is the number dropped.
2. The cut text and marker together fit within `MAX_OBSERVATION_CHARS` (default 8000).
3. Error observations are cut the same way.
4. Line breaks are kept.
5. Each cut logs a `WARNING` with the tool name and the number dropped, never the text.
6. A limit too small for the marker raises `ValueError` when the agent is built (inferred).

**Tests (subtask 4.4.2)**

7. `tests/test_agent_observations.py` covers: under, exactly at and one over the limit, a very long result, a long error, and that the history holds the cut text.

## 4. Non-Functional Requirements

- **Boundedness**: requirement 2 holds for any input.
- **Privacy**: the warning holds no memory text.

## 5. User Stories

**US-1: Short result**
- Given a result under the limit
- When it is stored
- Then it is unchanged.

**US-2: Long result**
- Given a result over the limit
- When it is stored
- Then it fits and says how much was dropped.

**US-3: Exact fit**
- Given a result of exactly the limit
- When it is stored
- Then nothing is cut.

## 6. Dependencies

- Spec 21: the agent.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

No new types. Files: changes to `agent.py`, new `tests/test_agent_observations.py`.

## 8. Interface Contracts

No new public method. The limit is the constructor's `max_observation_chars`.

## 9. Edge Cases and Error Handling

- **Today's tools**: five results of 500 characters stay well under the limit. This guards later changes.
- **A cut inside a result line**: allowed. The marker shows it.
- **Text that imitates the marker**: left as it is.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: project 04's loop adds the marker after the limit, so its results can be longer. This roadmap says no longer than the limit, so requirement 2 differs.
- **Assumption**: the test module name. `clean_text` is not reused because it removes line breaks.

## 11. Milestones

1. **M1** (1 h): truncation and warning (4.4.1).
2. **M2** (0.5 h): boundary tests (4.4.2).
3. **M3** (0.5 h): error and history tests (4.4.2).
