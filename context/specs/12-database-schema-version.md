# 12. Database Schema Version

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.7 (subtasks 2.7.1 to 2.7.1)
- **Branch**: `feature/schema-version`
- **Estimate**: 1.5 h
- **Status**: Not started

## 1. Overview

This task records a layout version number in the database and checks it when the store opens.

Business value: a database from a different layout is refused with a clear message, so your memories are not damaged.

Relation to the roadmap: seventh task of Sprint 2. It needs spec 07. It is "nice-to-have".

## 2. Goals and Non-Goals

**Goals**
- Every new database records its version.
- An unknown version is refused before anything is written.

**Non-goals**
- Migrating or repairing a database.
- Backups.
- Changing the table layout.

## 3. Functional Requirements

**Version (subtask 2.7.1)**

1. A new database stores the current version, a constant in `store.py`, using `PRAGMA user_version` (inferred).
2. Opening a database whose version differs raises `MemoryStoreError` with a fixed message and no path.
3. A database that has tables but no version is refused (inferred).
4. The check runs before any statement that writes. A refused file is unchanged byte for byte.
5. `tests/test_store.py` adds: a new file, reopening it, a higher version, a lower version, tables without a version and the unchanged bytes.

## 4. Non-Functional Requirements

- **Safety**: refusing never modifies the file.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Normal start**
- Given a database this code created
- When it is opened
- Then it works.

**US-2: Newer database**
- Given a database with a higher version
- When it is opened
- Then `MemoryStoreError` is raised and the file is unchanged.

**US-3: Unknown file**
- Given another program's SQLite database
- When it is opened
- Then it is refused.

## 6. Dependencies

- Spec 07: the store.
- Libraries: standard library (`sqlite3`).
- External: none.

## 7. Data Model and Key Entities

A version constant, starting at 1. Files changed: `store.py`, `tests/test_store.py`.

## 8. Interface Contracts

No new methods. `MemoryStore(...)` may raise `MemoryStoreError("the memory database has an unsupported version")`. The wording is inferred.

## 9. Edge Cases and Error Handling

- **Empty file**: treated as new.
- **A database made by spec 07 without this check**: refused. Build both together, or delete the development database.
- **Damaged header**: reported as unreadable, as in spec 07.

## 10. Open Questions and Assumptions

- **Assumption**: `PRAGMA user_version` holds the number, so no extra table is needed.
- **Assumption**: the CLI reports this with exit code 5, the memory store error code.
- **Note**: the roadmap's subtask range is a single subtask.

## 11. Milestones

1. **M1** (0.5 h): record the version (2.7.1).
2. **M2** (0.5 h): refuse mismatches (2.7.1).
3. **M3** (0.5 h): tests (2.7.1).
