# 07. Memory Store

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.2 (subtasks 2.2.1 to 2.2.5)
- **Branch**: `feature/memory-store`
- **Estimate**: 10.5 h
- **Status**: Not started

## 1. Overview

This task builds `store.py`, the only module that touches SQLite. It saves facts, marks old ones as replaced, searches active ones, lists everything and deletes on request.

Business value: this is the long-term memory. The rules about what comes back and what is gone for good live here.

Relation to the roadmap: second task of Sprint 2. It needs spec 06. The profile (09), the recall check (10), both tools, the CLI and specs 11 and 12 build on it.

## 2. Goals and Non-Goals

**Goals**
- Facts survive closing and reopening the app.
- A replaced or deleted fact is never returned by search or the profile.
- Replacing is all or nothing.
- Deleting is real deletion, including older versions.

**Non-goals**
- Text cleaning, the never-store filter and length caps (the `save_memory` tool).
- `event_date` (spec 11) and the schema version check (spec 12).
- Wiping everything and export (roadmap tasks 5.7 and 5.8).
- Editing a fact, restoring a replaced fact and automatic expiry (out of scope).

## 3. Functional Requirements

**Schema (subtask 2.2.1)**

1. `MemoryStore` creates the database file, its parent folder and the tables when they are missing.
2. A memory row holds an ID, text, category, UTC creation time, `superseded_by` and the embedding. IDs are never reused (inferred).
3. The database records the embedding model name. Opening it with a different name raises `MemoryStoreError`. The check does not load the model.
4. A file that is not a database, is damaged or cannot be opened raises `MemoryStoreError` with a fixed message and no path.

**Writing (subtask 2.2.2)**

5. `save(text, category, replaces_id=None)` embeds the text and inserts it.
6. With `replaces_id`, the insert and the update of the old row happen in one transaction.
7. An unknown or already replaced `replaces_id` raises `MemoryStoreError` and writes nothing.
8. `find_active_by_text(text)` returns the active memory with exactly that text, or `None`.
9. A failed embedding raises `EmbeddingError` and writes nothing.

**Search (subtask 2.2.3)**

10. `search(query, top_k)` ranks active memories by cosine similarity and returns at most `top_k`. Ties are broken newest first (inferred).
11. An empty database returns an empty list.
12. `active()` returns all active memories, for the profile (inferred).

**List and delete (subtask 2.2.4)**

13. `list_all()` returns active and replaced memories in ID order.
14. `versions(memory_id)` returns the memory and every older version it replaced, so the CLI can show what will be removed (inferred).
15. `delete(memory_id)` removes exactly those rows in one transaction and returns their IDs. An unknown ID returns an empty list.
16. Deleted content is overwritten in the file, not only unlinked (`secure_delete`, inferred).

**Tests (subtask 2.2.5)**

17. `tests/test_store.py` covers: reopening, a chain of three versions, a failure halfway through a replace, each bad `replaces_id`, empty search, ties, `top_k`, replaced rows excluded, deleting the newest and a middle version, a corrupt file, a model mismatch, SQL characters in text, deleted text absent from the file's bytes, and the outside file unchanged.

## 4. Non-Functional Requirements

- **Safety**: only `store.py` imports `sqlite3`. Every query uses bound parameters.
- **Privacy**: no memory text in logs or error messages.
- **Boundedness**: search returns at most `top_k` rows.
- **Isolation**: tests use `tmp_path` and `FakeEmbedder`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Remember across sessions**
- Given a saved fact
- When the app is closed and reopened
- Then search finds it.

**US-2: Replace a fact**
- Given an exam date fact
- When a new one is saved with its ID
- Then only the new one is searchable and both are listed.

**US-3: Delete for good**
- Given a fact replaced twice
- When the newest version is deleted
- Then none of the three remains.

## 6. Dependencies

- Spec 06: `EmbeddingClient`. Through it, specs 02 (errors) and 03 (`Memory`, `Category`, fakes).
- Libraries: `sqlite3` (standard library), `numpy`.
- External: none.

## 7. Data Model and Key Entities

The `memories` table (requirement 2) and a small `meta` table for the model name. The vector is stored as bytes. `Memory` comes from `models.py`. Files: `src/study_buddy/store.py`, `tests/test_store.py`.

## 8. Interface Contracts

```python
class MemoryStore:
    def __init__(self, path: Path, embedder: EmbeddingClient) -> None: ...
    def save(self, text: str, category: Category, replaces_id: int | None = None) -> Memory: ...
    def find_active_by_text(self, text: str) -> Memory | None: ...
    def search(self, query: str, top_k: int) -> list[tuple[Memory, float]]: ...
    def active(self) -> list[Memory]: ...
    def list_all(self) -> list[Memory]: ...
    def versions(self, memory_id: int) -> list[Memory]: ...
    def delete(self, memory_id: int) -> list[int]: ...
    def close(self) -> None: ...
```

Raises `MemoryStoreError`, and `EmbeddingError` from `save` and `search`. The method names are inferred.

## 9. Edge Cases and Error Handling

- **Zero vector**: its similarity is 0. No division by zero.
- **Chat and `--delete-memory` at once**: a locked database raises `MemoryStoreError` after SQLite's wait.
- **Deleting a replaced, older version**: it and the versions before it go. The newer one stays.
- **A deleted ID used as `replaces_id`**: refused as unknown, never pointing at another fact.
- **Disk full or read-only file**: `MemoryStoreError`, nothing half written.
- **Copies outside the app**: backups of `data/` still hold deleted facts. Recorded in `README.md` as a known limit.

## 10. Open Questions and Assumptions

- **Open**: with requirement 3, changing `EMBEDDING_MODEL` also blocks listing and deleting. Recommended: block only save and search, so your data stays under your control. This spec follows `coding-standards.md` section 4.1 until you decide.
- **Assumption**: identical text means the same characters, so case matters.
- **Assumption**: a fact may replace one of another category.
- **Assumption**: build the `event_date` column (spec 11) and the version number (spec 12) together with this spec, so no database needs upgrading.

## 11. Milestones

1. **M1** (2 h): schema, model name and open errors (2.2.1).
2. **M2** (2.5 h): save, find and replace (2.2.2).
3. **M3** (2 h): search (2.2.3).
4. **M4** (2 h): list and delete (2.2.4).
5. **M5** (2 h): tests (2.2.5).
