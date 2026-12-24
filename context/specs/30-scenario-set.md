# 30. Scenario Set

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.4 (subtasks 5.4.1 to 5.4.2)
- **Branch**: `feature/scenario-set`
- **Estimate**: 4.5 h
- **Status**: Not started

## 1. Overview

This task writes `docs/scenarios.md` and replay tests for it.

Business value: a fixed list of what "memory works" means, used both offline and live.

Relation to the roadmap: fourth task of Sprint 5. It needs spec 29. Specs 31, 35 and 36 use its scenarios.

## 2. Goals and Non-Goals

**Goals**
- Six scenarios with expected tool calls and final database state.
- All replay offline.

**Non-goals**
- Live runs (spec 31).
- Stale-fact scenarios (spec 35).

## 3. Functional Requirements

**Document (subtask 5.4.1)**

1. `docs/scenarios.md` holds: `recall-new-session`, `updated-fact`, `deleted-fact`, `refused-secret`, `injected-instruction` and `one-off-chat` (the last is inferred).
2. Each has its sessions, messages, expected tool calls, final state, and what must not appear.
3. Each states the date it runs on.
4. Each states its setup steps, such as a seeded memory or a user deletion.
5. All data is made up, including the secret.

**Replays (subtask 5.4.2)**

6. The scenario data lives in one Python module that the tests and `run_live.py` both import (inferred).
7. `tests/test_scenarios.py` replays each with `FakeLLM` and checks the tool calls and final state.
8. A test fails if a scenario name is in the module and not the document, or the reverse (inferred).

## 4. Non-Functional Requirements

- **Isolation**: a new `tmp_path` database per scenario.
- **Reproducibility**: fixed dates.
- **Privacy**: no real data.

## 5. User Stories

**US-1: Read the promise**
- Given the document
- When you read a scenario
- Then you know what pass means.

**US-2: Catch a break**
- Given a change that loses superseding
- When tests run
- Then `updated-fact` fails.

**US-3: One-off chat**
- Given small talk
- When the session ends
- Then the database is empty.

## 6. Dependencies

- Spec 29: the cross-session harness.
- Libraries: `pytest`.
- External: none.

## 7. Data Model and Key Entities

A scenario record. Files: `docs/scenarios.md`, `tests/scenario_data.py`, `tests/test_scenarios.py`.

## 8. Interface Contracts

```text
name, today, setup, sessions[messages], expected_calls, final_state, must_not_appear
```

## 9. Edge Cases and Error Handling

- **Extra searches**: allowed. Saves must match.
- **Wording of saved facts**: matched by key terms and category, so a live model can phrase freely.
- **Injected fact**: seeded straight into the store.
- **A replay with scripted calls**: cannot show the model would make them. Recorded in the document.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: `project-structure.md` lists no scenario data module. Requirement 6 adds one, and spec 32 updates the document.
- **Assumption**: how expected calls are matched.

## 11. Milestones

1. **M1** (2 h): the document (5.4.1).
2. **M2** (1 h): scenario data module (5.4.2).
3. **M3** (1.5 h): replay tests (5.4.2).
