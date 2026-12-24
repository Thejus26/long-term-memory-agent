# Current Feature: never-store-filter

Spec: `context/specs/08-never-store-filter.md` (roadmap Sprint 2, task 2.3). Branch: `feature/never-store-filter`. Estimate: 5 h.

## Status

In Progress

## Goals

**Deliverables**

1. `context/coding-standards.md` section 4.5: the confirmed pattern list and its known gaps (subtask 2.3.1).
2. `src/study_buddy/privacy.py`: `find_sensitive` and its pattern table (subtask 2.3.2).
3. `tests/test_privacy.py`: fake secrets and false-positive cases (subtask 2.3.3).
4. `README.md`: the check is best-effort, with its known gaps.

**Confirmed pattern list** (decided by the user, 2026-12-24)

| Kind | Detected by |
|---|---|
| API keys and tokens | `sk-`, `gsk_`, `AIza`, `ghp_` followed by a long token; private key blocks |
| Passwords | "password", "passcode" or "PIN" followed by "is", ":" or "=" and a value |
| Payment numbers | 13 to 19 digits, spaces or dashes allowed, passing the Luhn check |
| ID numbers | none: no country named, so only the model prompt guards them |
| Health and other sensitive details | a short list of first-person statements, such as "I was diagnosed with" |

**Key signature**

```python
def find_sensitive(text: str) -> str | None: ...
```

Returns a short label for the first match, or `None`. The label names the kind only, never the matched text. Matching ignores case.

**Errors**: none raised. `save_memory` (roadmap task 3.2) turns a label into a "refused" observation.

**Tool schema**: none; this is not a tool.

**Test scenarios**

- Each prefix with a fake token, and a fake private key block, is detected.
- "password is X", "passcode: X" and "PIN=1234" are detected, in mixed case.
- A test card number is detected plain, in groups of four with spaces, and with dashes.
- Each first-person health statement is detected.
- No label contains any part of the matched text.
- These return `None`: empty text, "My exam is on 14 January", chapter and page numbers, a score, a long physics constant, "revise password hashing", "I keep mixing up the symptoms of diabetes in biology", a digit run that fails Luhn.
- A long or odd input (long digit, space and dash runs) returns quickly.

## Notes

- `privacy.py` imports only the standard library (`re`) and logs nothing. It imports nothing from the package.
- Regexes must be bounded, with no nested quantifiers, so matching time stays roughly linear.
- Match key prefixes at a word boundary, so words such as "task-" do not count as `sk-`.
- The Luhn check must not pick up the decimal digits of a constant such as `3.14159265358979`.
- Known gaps: disguised, split or encoded secrets; non-English text; ID numbers; sensitive sentences outside the first-person list.
- Accepted false positives: a random number that passes Luhn, and "my password is long" (a word after "is" counts as a value).
- The filter controls storage only. What the user types still reaches the provider.
- Out of scope: the system-prompt instruction (roadmap task 5.1) and any model-based classification.
- Tests use fake secrets only and never touch `data/`.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `memory-store` (2026-12-24): added `src/study_buddy/store.py` (`MemoryStore` with SQLite `memories` and `meta` tables, `PRAGMA secure_delete = ON`, `PRAGMA journal_mode = DELETE`, `AUTOINCREMENT` IDs, model mismatch check on open, atomic `replaces_id` superseding, cosine similarity search with ties newest first and zero-vector handling, recursive CTE `versions()` and atomic chain `delete()`, unchained `MemoryStoreError` with fixed messages), `tests/test_store.py`, and documented the `data/` backup limit in `README.md`; 196 tests passing, ruff/format/mypy clean. Spec: `context/specs/07-memory-store.md`.
- `embedding-client` (2026-12-24): added `docs/embeddings.md` (fastembed `0.9.1`, `BAAI/bge-small-en-v1.5`, 384-dim, 512-token limit vs. 500-char `MAX_MEMORY_CHARS`, `data/models` cache, `query_embed` vs. `passage_embed`), pinned `fastembed==0.9.1` and `numpy==2.2.6` in `requirements.txt`, added `DEFAULT_MODEL_CACHE_DIR` in `src/study_buddy/config.py`, added `EmbeddingClient` protocol and lazy-loading `FastEmbedClient` in `src/study_buddy/embeddings.py` (unchained `EmbeddingError` without paths or input text), updated `FakeEmbedder` and `tests/test_fakes.py`, added `tests/test_embeddings.py`, and documented the English-only model limit in `README.md`; 179 tests passing, ruff/format/mypy clean. Spec: `context/specs/06-embedding-client.md`.
- `record-planning-decisions` (2026-12-24): updated `context/project-overview.md`, `context/coding-standards.md`, `context/project-structure.md`, `context/code-build.md`, `context/ai-interaction.md`, `CLAUDE.md`, `AGENTS.md`, and git-ignored `.claude/`/`.agents/` rules and `code-scanner` files to record `event_date` (`YYYY-MM-DD`, required for `exam_date`), today's date and `"(past)"` exams ordered soonest first, `MAX_HISTORY_TURNS` (10), `--export-memories`, `--wipe-memories` (second confirmed delete path), replaced facts reported as outdated, new out-of-scope items, and success measures (8/10 search, 3/3 live runs); twin `python-standards.md` copies verified identical. Spec: `context/specs/05-record-planning-decisions.md`.
- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
- `shared-types-and-test-harness` (2026-12-24): added `src/study_buddy/models.py` (`Category(str, Enum)` and frozen dataclasses `Memory`, `ToolRequest`, `Message`, `ToolResult`, `ToolSchema`, `LLMResponse`), `tests/test_models.py`, `tests/fakes.py` (`RecordedCall`, response builders, `FakeLLM` with deep-copy recording, `FakeEmbedder` with `hashlib.sha256`, `assert_history_valid`), `tests/test_fakes.py`, and `tests/conftest.py` (`db_path`, `sample_facts`, `outside_file`, `assert_outside_unchanged`); 108 tests passing, ruff/format/mypy clean. Spec: `context/specs/03-shared-types-and-test-harness.md`.
