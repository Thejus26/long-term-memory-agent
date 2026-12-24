# 38. Close Out the Added Work

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.12 (subtasks 5.12.1 to 5.12.1)
- **Branch**: `docs/close-out-added-work`
- **Estimate**: 1.5 h
- **Status**: Not started

## 1. Overview

This task documents the features added during planning and notes any that were cut.

Business value: the documents say what really exists.

Relation to the roadmap: the last task. It needs specs 32, 35 and 36.

## 2. Goals and Non-Goals

**Goals**
- Every added behavior is documented or listed as cut.
- All four gates pass.

**Non-goals**
- Building anything.
- Repeating the fresh-clone check (spec 32).

## 3. Functional Requirements

**Close-out (subtask 5.12.1)**

1. `README.md` and the context documents describe the built ones of: export, wipe-all, exam dates and today's date, the history cap, database version, category cap and replacement notice.
2. Each cut item is listed with one line of why.
3. Every flag and limit listed exists in the code, checked against `--help` and `config.py`.
4. The success results (recall score, 3 of 3 table) are stated, met or not.
5. `pytest -q`, `ruff check .`, `ruff format --check .` and `mypy src` pass.

## 4. Non-Functional Requirements

- **Honesty**: unmet targets are stated.
- **Clarity**: one place lists what was cut.

## 5. User Stories

**US-1: Built**
- Given export exists
- When you read the README
- Then it is described.

**US-2: Cut**
- Given wipe-all was not built
- When you read the README
- Then it is listed as cut.

**US-3: Wrong limit**
- Given a document states another number
- When checked
- Then it is fixed.

## 6. Dependencies

- Spec 32: the README. Specs 35 and 36: results.
- Libraries: none.
- External: none.

## 7. Data Model and Key Entities

Not applicable. The artifacts are documents.

## 8. Interface Contracts

Files touched: `README.md`, `context/project-overview.md`, `context/project-structure.md`, `context/code-build.md`, `context/coding-standards.md`.

## 9. Edge Cases and Error Handling

- **A half-built feature**: finish or remove it before closing.
- **A gate fails**: the task stays open.

## 10. Open Questions and Assumptions

- **Assumption**: requirement 4.
- **Note**: export and wipe-all are not listed as dependencies, so this task can close without them.

## 11. Milestones

1. **M1** (0.5 h): list built and cut items (5.12.1).
2. **M2** (0.5 h): update documents (5.12.1).
3. **M3** (0.5 h): check flags, limits and gates (5.12.1).
