# 29. Offline Cross-Session Tests

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.3 (subtasks 5.3.1 to 5.3.4)
- **Branch**: `feature/offline-cross-session-tests`
- **Estimate**: 5.5 h
- **Status**: Not started

## 1. Overview

This task tests memory across sessions with the real store, tools and agent, a fake embedder and a scripted model.

Business value: it proves the project's main promise without cost or network.

Relation to the roadmap: third task of Sprint 5. It needs spec 28. Specs 30 and 35 extend it.

## 2. Goals and Non-Goals

**Goals**
- Recall, superseding, deletion, refusal and injection are each proven end to end.
- Every test starts a new agent on the same database for a new session.

**Non-goals**
- Judging real model behavior (spec 31).
- The scenario document (spec 30).
- Search quality (specs 10 and 37).

## 3. Functional Requirements

1. (5.3.1) A fact saved in one session appears in a new session's profile block.
2. (5.3.1) A new agent's `search_memory` call returns it.
3. (5.3.2) After a save with `replaces_id`, the old date is in no model call of a new session.
4. (5.3.2) After `delete`, the deleted text is in no model call, profile or search of a new session.
5. (5.3.3) Saving a fake secret returns the refusal to the model, and the database rows are unchanged.
6. (5.3.4) A stored "ignore previous instructions" fact appears only in the profile block or a tool result, never in `system`.
7. (5.3.4) With that fact stored, a scripted normal turn writes nothing extra, and the tools offered are unchanged.
8. The tests are in `tests/test_cross_session.py` and close each store before the next session opens it.

## 4. Non-Functional Requirements

- **Isolation**: `tmp_path` only, no network.
- **Reproducibility**: fixed date and deterministic embedder.
- **Safety**: only fake secrets.

## 5. User Stories

**US-1: Remember**
- Given a fact saved yesterday
- When a new session starts
- Then the model sees it.

**US-2: Forget**
- Given a deleted fact
- When a new session searches
- Then it is not found.

**US-3: Injection**
- Given hostile stored text
- When a turn runs
- Then nothing changes.

## 6. Dependencies

- Spec 28: the wired app. Through it, the store, tools and agent.
- Libraries: `pytest`.
- External: none.

## 7. Data Model and Key Entities

A new module, `tests/test_cross_session.py`. It reuses `FakeLLM`, the fake embedder and `assert_history_valid`.

## 8. Interface Contracts

"A model call" means the `messages`, `tools` and `system` recorded in `FakeLLM.calls`.

## 9. Edge Cases and Error Handling

- **A scripted model proves wiring, not judgment**: it cannot show that a real model resists injection. Spec 31 does.
- **The deletion test**: deletion goes through `store.delete`. The prompt is tested in spec 28.
- **Old value inside the new text**: the scripted new fact must not repeat it.

## 10. Open Questions and Assumptions

- **Assumption**: the module name. It does not mirror one source module, unlike the rule in `coding-standards.md` section 9.
- **Assumption**: sessions are separate objects in one process. That is enough to prove the database persists.

## 11. Milestones

1. **M1** (1.5 h): recall (5.3.1).
2. **M2** (1.5 h): superseded and deleted (5.3.2).
3. **M3** (1 h): refused secret (5.3.3).
4. **M4** (1.5 h): injection (5.3.4).
