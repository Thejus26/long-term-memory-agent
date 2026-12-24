# 26. Cap Old Turns in Long Chats

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.7 (subtasks 4.7.1 to 4.7.3)
- **Branch**: `feature/history-cap`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

This task sends only the latest turns of a long chat to the model.

Business value: a long session stays within your free quota and the model's limits. Saved facts are unaffected, because they are in the database.

Relation to the roadmap: seventh task of Sprint 4. It needs spec 21. It is "should-have".

## 2. Goals and Non-Goals

**Goals**
- At most `MAX_HISTORY_TURNS` user turns per model call.
- What is sent is always a valid history.
- The profile block is always included.

**Non-goals**
- Summarizing dropped turns.
- Deleting anything from `agent.history`.
- Counting tokens.

## 3. Functional Requirements

**Setting (subtask 4.7.1)**

1. `MAX_HISTORY_TURNS` defaults to 10 and can be set in `.env`. A value below 1 or not a number raises `ConfigError`.

**Trimming (subtask 4.7.2)**

2. A turn is a user message and everything up to the next user message. The current turn counts.
3. Each model call gets only the latest turns, cut at a user message, so no request loses its result.
4. `agent.history` keeps everything.

**Profile (subtask 4.7.3)**

5. The profile block is added to the first user message actually sent.
6. `tests/test_agent_history.py` covers: under, at and over the cap, a cap of 1, tool calls at the cut, the full history kept, the profile present after turns are dropped, and `assert_history_valid` on every request. `tests/test_config.py` covers the setting.

## 4. Non-Functional Requirements

- **Boundedness**: the number of turns sent is capped.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Long chat**
- Given fifteen messages and a cap of ten
- When the next call is made
- Then it holds the last ten turns.

**US-2: Profile stays**
- Given the first turn was dropped
- When a call is made
- Then the profile is in the first user message sent.

**US-3: Bad setting**
- Given `MAX_HISTORY_TURNS=0`
- When settings load
- Then `ConfigError` is raised.

## 6. Dependencies

- Spec 21: the agent. It also changes the settings from spec 02.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

One setting. Files changed: `config.py`, `agent.py`, `.env.example`, `tests/test_agent_history.py`, `tests/test_config.py`.

## 8. Interface Contracts

`Agent.__init__` gains `max_history_turns: int` (inferred name).

## 9. Edge Cases and Error Handling

- **A fact mentioned in a dropped turn and never saved**: the model no longer knows it. A known limit in `README.md`.
- **A replaced value in the profile block**: the block is from session start, so the old value is still sent after the turn that replaced it is dropped. See section 10.
- **One turn with many tool calls**: sent whole, bounded by `MAX_ITERATIONS`.

## 10. Open Questions and Assumptions

- **Open**: once the turn that replaced a fact is dropped, only the stale profile line remains, and the model could quote it. This is your main risk. Recommended: rebuild the profile block after a replacement. That is a new subtask, so it is not included here.
- **Assumption**: the default of 10, as the roadmap marks inferred.

## 11. Milestones

1. **M1** (0.5 h): the setting (4.7.1).
2. **M2** (2 h): trimming (4.7.2).
3. **M3** (1.5 h): profile and tests (4.7.3).
