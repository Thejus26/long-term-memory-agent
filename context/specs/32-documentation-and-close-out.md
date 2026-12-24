# 32. Documentation and Close-out

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.6 (subtasks 5.6.1 to 5.6.4)
- **Branch**: `docs/close-out`
- **Estimate**: 7 h
- **Status**: Not started

## 1. Overview

This task writes `README.md`, matches the documents to the code and checks the project from a fresh clone.

Business value: the notes on what failed are a deliverable, and anyone, including later you, can set it up.

Relation to the roadmap: sixth task of Sprint 5. It needs spec 31. Spec 38 covers the added features.

## 2. Goals and Non-Goals

**Goals**
- A complete README with limits and lessons.
- Documents that match the code.
- All four gates pass on a fresh clone.

**Non-goals**
- New behavior.
- CI or Docker.
- Documenting export and wipe-all (spec 38).

## 3. Functional Requirements

**README (subtask 5.6.1)**

1. It covers setup, usage, what is stored, what goes to Google, how to list and delete, the filter's limits, what failed and what was learned.
2. It lists the known limits recorded in earlier specs.
3. The "(fill in as you build)" line is gone.

**Sync (subtask 5.6.2)**

4. `project-structure.md`, `code-build.md` and `project-overview.md` name only modules and commands that exist, and all of those that do.

**Rules (subtask 5.6.3)**

5. `coding-standards.md`, both copies of `python-standards.md` and the `code-scanner` agent agree.

**Fresh clone (subtask 5.6.4)**

6. A clone with a new `.venv` passes `pytest -q`, `ruff check .`, `ruff format --check .` and `mypy src`.
7. `git ls-files` shows no `.env`, `.venv/`, `data/` or cache file.

## 4. Non-Functional Requirements

- **Honesty**: failures and unmet targets are written down.
- **Privacy**: no key or real data in any document.

## 5. User Stories

**US-1: Set up**
- Given only the README
- When you follow it in a new clone
- Then the app runs.

**US-2: Stale doc**
- Given a listed command that does not exist
- When you check
- Then it is fixed.

**US-3: Privacy**
- Given a new reader
- When they read the README
- Then they know what reaches Google.

## 6. Dependencies

- Spec 31: transcripts and lessons.
- Libraries: none new.
- External: a committed branch to clone.

## 7. Data Model and Key Entities

Not applicable. The artifacts are documents.

## 8. Interface Contracts

Files touched: `README.md`, `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md`, `context/coding-standards.md`, both `python-standards.md` copies and both `code-scanner` agents.

## 9. Edge Cases and Error Handling

- **Uncommitted work**: a clone would not have it. Commit first, after asking.
- **Git-ignored `.claude/` and `.agents/`**: a fresh clone lacks them, so requirement 5 is checked in your working folder.
- **Download on first run**: the embedding model needs network once. Say so.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 11): own repository or the series repository. It changes what is cloned.
- **Assumption**: requirement 2.

## 11. Milestones

1. **M1** (2 h): README (5.6.1).
2. **M2** (2 h): document sync (5.6.2).
3. **M3** (1.5 h): rule agreement (5.6.3).
4. **M4** (1.5 h): fresh clone (5.6.4).
