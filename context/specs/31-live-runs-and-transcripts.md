# 31. Live Runs and Transcripts

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.5 (subtasks 5.5.1 to 5.5.5)
- **Branch**: `feature/live-runs`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

This task runs each scenario against Gemini, saves the transcripts and reviews them.

Business value: only a real model shows whether it saves, searches and updates as intended.

Relation to the roadmap: fifth task of Sprint 5. It needs spec 30. Spec 36 repeats the runs.

## 2. Goals and Non-Goals

**Goals**
- One smoke test and one reviewed transcript per scenario.
- A recorded answer on whether model-driven duplicate detection is enough.

**Non-goals**
- Repeats, pacing and resume (spec 36).
- Changing duplicate detection without your choice.

## 3. Functional Requirements

**Smoke test (subtask 5.5.1)**

1. One `@pytest.mark.live` test makes a real call. `pytest -q` skips it.

**Script (subtask 5.5.2)**

2. `scripts/run_live.py` runs each scenario on its own temporary database, with a new agent per session.
3. It writes `docs/transcripts/<scenario-slug>.md` with the date, model, messages, tool calls, results and final memories.
4. It never reads or writes user data in `data/`. The shared embedding model cache (`data/models`) is allowed.
5. A failed scenario is recorded and the rest still run.

**Review (subtask 5.5.3)**

6. Each transcript ends with what was saved, what was recalled, whether search came before an update, and pass or fail.

**Duplicates (subtask 5.5.4)**

7. Assumed outcome: the model searches first, so nothing changes. If it left two active exam dates, stop and bring you the result with the similarity-check option.
8. The outcome and any choice are recorded in the transcript. A similarity check would need a new task.

**Scan (subtask 5.5.5)**

9. Transcripts are searched for the API key, key-shaped strings and personal data before any commit.
10. `tests/test_run_live.py` checks, with fakes, the transcript content, one database per scenario and that no key appears.

## 4. Non-Functional Requirements

- **Privacy**: only made-up data is sent to Gemini.
- **Cost**: free tier only.
- **Honesty**: failures are kept, not rerun until they pass.

## 5. User Stories

**US-1: Run**
- Given a key
- When the script runs
- Then six transcripts appear.

**US-2: Skipped search**
- Given two active dates
- When you review
- Then it fails and you choose what to do.

**US-3: Rate limit**
- Given the limit is hit
- When a scenario fails
- Then it is marked and the rest continue.

## 6. Dependencies

- Spec 30: scenarios and their data module.
- Libraries: already decided ones.
- External: a Gemini API key and network.

## 7. Data Model and Key Entities

Files: `scripts/run_live.py`, `tests/test_run_live.py`, `tests/test_live_llm.py`, `docs/transcripts/`.

## 8. Interface Contracts

| Command | Expected result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | live tests skipped |
| `.\.venv\Scripts\python.exe -m pytest -q -m live` | live tests run |
| `.\.venv\Scripts\python.exe scripts\run_live.py` | one transcript per scenario |

## 9. Edge Cases and Error Handling

- **Model varies**: one pass is weak evidence. Spec 36 repeats.
- **Fake secret**: it is sent to Gemini and appears in the transcript. Use an obviously fake one and label it.
- **No key**: the script exits with a clear message and writes nothing.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 10): whether model-driven detection is enough. Requirement 7 states the assumption.
- **Open** (roadmap question 6): the model name, confirmed in spec 20.
- **Assumption**: test module names.
- **Note**: `-m live` also runs the recall check from spec 10.

## 11. Milestones

1. **M1** (1 h): smoke test (5.5.1).
2. **M2** (3 h): the script (5.5.2).
3. **M3** (2 h): review (5.5.3).
4. **M4** (1 h): duplicate outcome (5.5.4).
5. **M5** (0.5 h): scan (5.5.5).
