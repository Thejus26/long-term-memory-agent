# 33. Export Memories

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.7 (subtasks 5.7.1 to 5.7.2)
- **Branch**: `feature/export-memories`
- **Estimate**: 2 h
- **Status**: Not started

## 1. Overview

This task adds `--export-memories`, which prints every memory as JSON.

Business value: you can take a copy of everything stored about you.

Relation to the roadmap: "should-have". It needs specs 05, 11 and 28.

## 2. Goals and Non-Goals

**Goals**
- Valid JSON of all memories, without embeddings.
- No change to the database and no file written by the app.

**Non-goals**
- Import or restore.
- Other formats.
- Encryption.

## 3. Functional Requirements

**Flag (subtask 5.7.1)**

1. `--export-memories` prints a JSON array to standard output, one object per memory, in ID order.
2. Each object has `id`, `text`, `category`, `created_at`, `event_date` and `superseded_by` (field names inferred).
3. Non-ASCII characters are written as JSON escapes (inferred), so a Windows redirect cannot damage them.
4. Logs go to `stderr`, so the output stays pure JSON.

**Tests (subtask 5.7.2)**

5. `tests/test_cli.py` covers: an empty database (`[]`), replaced and dated facts, non-English text after parsing, no embedding field, and unchanged database rows.

## 4. Non-Functional Requirements

- **Privacy**: the export holds everything. The README says to keep it safe.
- **Safety**: read only. The model cannot call it.

## 5. User Stories

**US-1: Copy**
- Given saved facts
- When you export
- Then you get them all as JSON.

**US-2: Empty**
- Given no facts
- When you export
- Then you get `[]`.

**US-3: Broken database**
- Given a damaged file
- When you export
- Then an error prints and it exits 5.

## 6. Dependencies

- Spec 05: the recorded decision to add export. Spec 11: `event_date`. Spec 28: the CLI.
- Libraries: standard library (`json`).
- External: none.

## 7. Data Model and Key Entities

No new types. Files changed: `cli.py`, `tests/test_cli.py`. It uses `list_all()`.

## 8. Interface Contracts

```json
[{"id": 3, "text": "Physics exam", "category": "exam_date",
  "created_at": "2026-12-24T09:00:00+00:00", "event_date": "2027-01-21",
  "superseded_by": null}]
```

## 9. Edge Cases and Error Handling

- **Redirect in Windows PowerShell 5.1**: `>` writes UTF-16. Say how to save as UTF-8 in the README.
- **Combined with another action flag**: usage error.
- **Control characters in text**: JSON escapes them.

## 10. Open Questions and Assumptions

- **Assumption**: the text is exported as stored, not cleaned again.
- **Open** (spec 02): export should work without a Gemini key.
- **Open** (spec 07): a model mismatch would also block export. Recommended: it should not.

## 11. Milestones

1. **M1** (0.5 h): the flag (5.7.1).
2. **M2** (0.5 h): safe encoding (5.7.1).
3. **M3** (1 h): tests (5.7.2).
