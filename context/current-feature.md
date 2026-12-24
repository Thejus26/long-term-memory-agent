# Current Feature: embedding-client

## Status

In Progress

## Goals

Spec: `context/specs/06-embedding-client.md` (roadmap Sprint 2, Task 2.1). Branch: `feature/embedding-client`. Estimate: 4.5 h.

### Deliverables

1. **M1, research and pins** (first, since it settles the design):
   - `docs/embeddings.md` (new folder): model download, cache location, vector size, input length limit, and whether queries and passages are embedded differently, each with source and date. Confirm that 500-character facts (`MAX_MEMORY_CHARS`) fit the input limit.
   - `requirements.txt`: pin `fastembed` and `numpy` (versions that support Python 3.10+).
2. **M2, client**:
   - `src/study_buddy/embeddings.py`: `EmbeddingClient` protocol and a `fastembed` implementation.
   - `src/study_buddy/config.py`: model cache folder under `data/` (proposed `data/models`).
   - `tests/fakes.py`: `FakeEmbedder` satisfies the protocol under mypy. `tests/test_fakes.py` calls `embed()` today and changes with it.
3. **M3, tests**: `tests/test_embeddings.py`.
4. `README.md`: known limit, the model is English only.

### Key signatures

```python
class EmbeddingClient(Protocol):
    @property
    def model_name(self) -> str: ...
    def embed_passage(self, text: str) -> list[float]: ...  # raises EmbeddingError
    def embed_query(self, text: str) -> list[float]: ...  # raises EmbeddingError
```

Existing code this touches:
- `config.py`: `Settings.embedding_model` (env `EMBEDDING_MODEL`, default `DEFAULT_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"`) already exists.
- `errors.py`: `EmbeddingError(StudyBuddyError)` already exists.
- `tests/fakes.py`: `FakeEmbedder(dim=64).embed(text) -> list[float]`, no `model_name` yet.

### Errors

- Any load or embed failure, including an unknown model name (on first use) and a half-downloaded cache, raises `EmbeddingError` with a fixed message and no host path. A load failure says the model could not be loaded.
- Nothing catches it yet. Spec 07 (store) and spec 10 (recall check) are the first callers.

### Tool schema

None. This feature adds no tool.

### Test scenarios (model stubbed, no download)

- `embed_passage` and `embed_query` each return a `list[float]`.
- Creating the client and reading `model_name` load nothing.
- Many calls load the model once.
- A load failure raises `EmbeddingError`; its message has no host path.
- An embed failure raises `EmbeddingError`; its message has no host path or input text.
- `FakeEmbedder` satisfies `EmbeddingClient`.

### Done when

- `pytest`, `ruff check`, `ruff format --check` and `mypy src` pass, and the default test run downloads nothing.

## Notes

- **Boundaries**: `embeddings.py` may import `config` and `errors`. No SQLite and no vector comparison (spec 07). No hosted API, batching or recall-quality judging (spec 10).
- **Lazy load**: the model loads on the first embed call. Importing `fastembed` inside the loader too keeps startup cheap for sessions that only list memories (inferred).
- **Return type**: plain `list[float]`, so `numpy` does not appear in the protocol.
- **Privacy**: no text leaves the machine; the only network use is the model download. Never log the text being embedded. Research should check whether `fastembed` contacts the network when the model is already cached.
- **Errors and paths**: do not chain the library's exception into `EmbeddingError`, because its text may hold the cache path (project standard).
- **Empty text**: allowed here; callers refuse empty facts.
- **Long text**: the model cuts it.
- **Half-downloaded cache**: the user deletes the cache folder.
- **Cache path**: `data/` is already git-ignored. A relative path depends on the working folder, the same limit `README.md` records for `MEMORY_DB`.
- **Typing**: add a narrow mypy override only if `fastembed` has no type hints.
- **Open question**: spec 03 assumed one `embed(text)`; this spec uses two methods. If research shows no difference for this model, both may do the same work.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `record-planning-decisions` (2026-12-24): updated `context/project-overview.md`, `context/coding-standards.md`, `context/project-structure.md`, `context/code-build.md`, `context/ai-interaction.md`, `CLAUDE.md`, `AGENTS.md`, and git-ignored `.claude/`/`.agents/` rules and `code-scanner` files to record `event_date` (`YYYY-MM-DD`, required for `exam_date`), today's date and `"(past)"` exams ordered soonest first, `MAX_HISTORY_TURNS` (10), `--export-memories`, `--wipe-memories` (second confirmed delete path), replaced facts reported as outdated, new out-of-scope items, and success measures (8/10 search, 3/3 live runs); twin `python-standards.md` copies verified identical. Spec: `context/specs/05-record-planning-decisions.md`.
- `text-cleaning-and-log-sanitization` (2026-12-24): added `src/study_buddy/tools/__init__.py`, `src/study_buddy/tools/_text.py` (`clean_text` stripping `Cc`/`Cf`/`Cs`/`Co`, collapsing whitespace, iterative truncation marker with `ValueError` for too-small `max_chars`), `src/study_buddy/logtext.py` (`MAX_LOG_CHARS = 200`, `safe_log_text`), `tests/test_text.py`, and `tests/test_logtext.py`; documented zero-width joiner shaping limit in `README.md`; 158 tests passing, ruff/format/mypy clean. Spec: `context/specs/04-text-cleaning-and-log-sanitization.md`.
- `shared-types-and-test-harness` (2026-12-24): added `src/study_buddy/models.py` (`Category(str, Enum)` and frozen dataclasses `Memory`, `ToolRequest`, `Message`, `ToolResult`, `ToolSchema`, `LLMResponse`), `tests/test_models.py`, `tests/fakes.py` (`RecordedCall`, response builders, `FakeLLM` with deep-copy recording, `FakeEmbedder` with `hashlib.sha256`, `assert_history_valid`), `tests/test_fakes.py`, and `tests/conftest.py` (`db_path`, `sample_facts`, `outside_file`, `assert_outside_unchanged`); 108 tests passing, ruff/format/mypy clean. Spec: `context/specs/03-shared-types-and-test-harness.md`.
- `errors-and-configuration` (2026-12-24): added `src/study_buddy/errors.py` (exception tree with `MaxIterationsError.iterations`), `src/study_buddy/config.py` (defaults, limit constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., encoding="utf-8-sig", interpolate=False)` and strict URL/path/limit validation), `tests/test_errors.py`, and `tests/test_config.py` (52 tests passing, ruff/format/mypy clean); documented relative `MEMORY_DB` limit in `README.md`. Spec: `context/specs/02-errors-and-configuration.md`.
- `environment-and-tooling` (2026-12-24): created `.venv/` (Python 3.10+), pinned `requirements.txt` and `requirements-dev.txt`, added `pyproject.toml`, `src/study_buddy/__init__.py`, `.env.example`, `tests/test_package.py`, and `data/`; initialized own git repo on `main`, updated repo-location notes, and created/pushed `origin` (`Thejus26/long-term-memory-agent`). Spec: `context/specs/01-environment-and-tooling.md`.
