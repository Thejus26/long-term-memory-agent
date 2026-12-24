# 02. Errors and Configuration

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.2 (subtasks 1.2.1 to 1.2.5)
- **Branch**: `feature/errors-and-configuration`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

This task builds `errors.py`, the exception tree every module raises from, and `config.py`, which loads and checks settings from `.env` and the environment.

Business value: the study buddy handles personal study facts and an API key. A bad setting should fail at startup with a clear message that never prints the value.

Relation to the roadmap: second task of Sprint 1. It needs spec 01. Embeddings, the store, the tools, the LLM client and the CLI all use these two modules.

## 2. Goals and Non-Goals

**Goals**
- One exception tree rooted at `StudyBuddyError`.
- One immutable `Settings` object with every limit as a named constant.
- Unsafe or invalid settings raise `ConfigError` with no value echoed.
- Both modules are tested without a real `.env`.

**Non-goals**
- Raising most of these errors (later specs do).
- Mapping errors to CLI exit codes (roadmap task 5.2).
- `MAX_HISTORY_TURNS` (roadmap task 4.7).
- Logging setup (the CLI configures logging).

## 3. Functional Requirements

**Errors (subtask 1.2.1)**

1. `errors.py` defines `StudyBuddyError(Exception)` and the subclasses shown in section 8, each with a docstring.
2. `MaxIterationsError(iterations)` stores the step count in `iterations`.
3. No class name is a Python builtin name.
4. `errors.py` imports nothing from the package.

**Constants and settings (subtask 1.2.2)**

5. `config.py` defines the defaults in section 7. No limit appears as an inline number elsewhere in `src/`.
6. `Settings` is a frozen dataclass. `llm_api_key` has `repr=False`.

**Loading (subtask 1.2.3)**

7. `load_settings()` reads `.env` with `dotenv_values`. A value in the process environment overrides the file.
8. A missing or blank `LLM_API_KEY`, `LLM_BASE_URL` or `MODEL_NAME` raises `ConfigError` naming the key (the last two are inferred as required, as in `code-build.md`).
9. A limit that is not a number, is zero or negative (retries may be zero), or is above its cap raises `ConfigError` naming the key only. The caps on timeout and retries are chosen at implementation and recorded in `config.py`.
10. A parse failure is re-raised with `from None`, so the original message cannot carry the value into a traceback (inferred).

**Unsafe settings (subtask 1.2.4)**

11. `LLM_BASE_URL` must be `https`, have a host and hold no credentials. A query string or fragment is also refused (inferred).
12. `MEMORY_DB` is refused if it is a directory, a filesystem root or the user's home folder.
13. Loading settings creates no file or folder.

**Tests (subtask 1.2.5)**

14. `tests/test_errors.py`: the inheritance tree, no builtin names, `iterations` is kept, and `raise ... from exc` keeps the cause.
15. `tests/test_config.py`: defaults, environment over file, each missing key, each invalid limit, each unsafe URL and database path, the key absent from `repr(Settings)`, and no message holding the bad value. The environment is monkeypatched and no real `.env` is read.

## 4. Non-Functional Requirements

- **Privacy**: no exception message or `repr` holds a key or a setting's value.
- **Immutability**: `Settings` cannot be changed after loading.
- **Isolation**: tests never read the real `.env` or `data/`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Start with a valid setup**
- Given a `.env` with the three required keys
- When `load_settings()` runs
- Then it returns `Settings` with the defaults filled in.

**US-2: Refuse a bad setting safely**
- Given an `LLM_BASE_URL` with a password in it
- When `load_settings()` runs
- Then `ConfigError` names the key and does not show the URL.

**US-3: Refuse a bad limit**
- Given `TOP_K=0`
- When `load_settings()` runs
- Then `ConfigError` names `TOP_K`.

## 6. Dependencies

- Spec 01: the environment, `python-dotenv` and the package.
- Libraries: standard library, `python-dotenv`.
- External: none.

## 7. Data Model and Key Entities

| Setting or constant | Default | Overridable by env |
|---|---|---|
| `LLM_API_KEY` | none, required | yes |
| `LLM_BASE_URL` | none, required | yes |
| `MODEL_NAME` | none, required | yes |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | yes |
| `MEMORY_DB` | `data/memory.db` | yes |
| `MAX_ITERATIONS` | 10 | yes |
| `TOP_K` | 5 | yes |
| `MAX_PROFILE_FACTS` | 10 | yes |
| `LLM_TIMEOUT_SECONDS` | 30.0 | yes |
| `LLM_MAX_RETRIES` | 2 | yes |
| `MAX_OBSERVATION_CHARS` | 8000 | no (inferred) |
| `MAX_MEMORY_CHARS` | 500 | no (inferred) |
| `MAX_SAVES_PER_TURN` | 5 | no (inferred) |

Files: `src/study_buddy/errors.py`, `src/study_buddy/config.py`, `tests/test_errors.py`, `tests/test_config.py`.

## 8. Interface Contracts

```text
StudyBuddyError
  ToolError
    UnknownToolError
    InvalidArgumentsError
    ToolExecutionError
  LLMError
    APIError
    RateLimitError
    LLMTimeoutError
  EmbeddingError
  MemoryStoreError
  MaxIterationsError
  ConfigError
```

```python
def load_settings(env_file: Path = Path(".env")) -> Settings: ...  # raises ConfigError
```

The `env_file` parameter is inferred, so tests can point at a temporary file.

## 9. Edge Cases and Error Handling

- **No `.env` file**: settings come from the environment alone. Missing keys raise `ConfigError`.
- **Blank value**: treated as missing for a required key, and as "use the default" for an optional one (inferred).
- **Placeholder key** (`your-key-here`): accepted by this task. The provider rejects it later as an authentication failure.
- **Relative `MEMORY_DB`**: resolved against the current folder (inferred). Running from another folder would use another database, recorded in `README.md` as a known limit.
- **Unicode or very long values**: refused only by the rules above. The message still omits them.

## 10. Open Questions and Assumptions

- **Open**: `--list-memories` and `--delete-memory` never call the LLM, yet requirement 8 makes them fail without an API key. Recommended: check the LLM settings only when the LLM client is built (spec for roadmap task 4.1). This spec follows subtask 1.2.3 until you decide.
- **Assumption**: `MAX_OBSERVATION_CHARS`, `MAX_MEMORY_CHARS` and `MAX_SAVES_PER_TURN` are constants, because `.env.example` does not list them.
- **Assumption**: `load_settings` takes the file path as a parameter.
- **Open** (roadmap question 6): the model name is confirmed in subtask 4.1.1. Nothing here depends on its value.

## 11. Milestones

1. **M1** (1 h): exception tree and its tests (1.2.1).
2. **M2** (1.5 h): constants and `Settings` (1.2.2).
3. **M3** (2 h): `load_settings()` (1.2.3).
4. **M4** (1.5 h): unsafe-setting refusals (1.2.4).
5. **M5** (1.5 h): `tests/test_config.py` (1.2.5).
