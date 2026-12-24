# Current Feature: errors-and-configuration

## Status

In Progress

## Goals

Spec: `context/specs/02-errors-and-configuration.md` (roadmap Task 1.2). Branch: `feature/errors-and-configuration`. Estimate: 7.5 h.

### Deliverables

1. `src/study_buddy/errors.py`: the exception tree, each class with a docstring.
2. `src/study_buddy/config.py`: default and limit constants, frozen `Settings`, `load_settings()`.
3. `tests/test_errors.py`: inheritance tree, no builtin names, `iterations` kept, `raise ... from exc` keeps the cause.
4. `tests/test_config.py`: see Test Scenarios.

### Key Signatures

```python
class StudyBuddyError(Exception): ...
class MaxIterationsError(StudyBuddyError):
    def __init__(self, iterations: int) -> None: ...  # stores self.iterations

@dataclass(frozen=True)
class Settings: ...  # llm_api_key: str = field(repr=False)

def load_settings(env_file: Path = Path(".env")) -> Settings: ...  # raises ConfigError
```

Tree:

```text
StudyBuddyError
  ToolError: UnknownToolError, InvalidArgumentsError, ToolExecutionError
  LLMError: APIError, RateLimitError, LLMTimeoutError
  EmbeddingError
  MemoryStoreError
  MaxIterationsError
  ConfigError
```

### Settings

| Name | Default | Env override |
|---|---|---|
| `LLM_API_KEY`, `LLM_BASE_URL`, `MODEL_NAME` | required | yes |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | yes |
| `MEMORY_DB` | `data/memory.db` | yes |
| `MAX_ITERATIONS` | 10 | yes |
| `TOP_K` | 5 | yes |
| `MAX_PROFILE_FACTS` | 10 | yes |
| `LLM_TIMEOUT_SECONDS` | 30.0 | yes |
| `LLM_MAX_RETRIES` | 2 | yes |
| `MAX_OBSERVATION_CHARS` | 8000 | no |
| `MAX_MEMORY_CHARS` | 500 | no |
| `MAX_SAVES_PER_TURN` | 5 | no |

### Errors

- This feature raises only `ConfigError`, which goes to the user (CLI exit codes are roadmap task 5.2). The other classes are raised by later specs.
- A `ConfigError` message names the key and never holds the value. Parse failures use `raise ... from None`.

### Loading Rules

- Read `.env` with `dotenv_values`; the process environment overrides the file.
- Blank value: missing for a required key, default for an optional one. A missing `.env` is fine.
- A limit that is not a number, zero, negative (retries may be 0) or above its cap is refused.
- `LLM_BASE_URL`: `https`, has a host, no credentials, query string or fragment.
- `MEMORY_DB`: not a directory, filesystem root or home folder. A relative path resolves against the current folder.
- Loading creates no file or folder.

### Test Scenarios

- Defaults filled in with only the three required keys (US-1).
- Environment overrides the file; settings load from the environment with no `.env`.
- Each required key missing and blank.
- Each limit: non-number, zero, negative, above cap; retries 0 accepted; `TOP_K=0` names `TOP_K` (US-3).
- Each unsafe URL (a password in the URL, US-2) and each unsafe database path.
- API key absent from `repr(Settings)`; no message or traceback holds the bad value.
- `Settings` cannot be changed; loading creates nothing on disk.
- All tests use `tmp_path` env files and a monkeypatched environment. No real `.env` or `data/`.

## Notes

### Boundaries

- `errors.py` imports nothing from the package. `config.py` imports only `errors`.
- Libraries: standard library and `python-dotenv`. No new dependency.
- No limit appears as an inline number elsewhere in `src/`.
- No logging setup, exit-code mapping or `MAX_HISTORY_TURNS` in this feature.
- Gates: pytest, ruff check, ruff format check, `mypy src` (strict).

### To settle during implementation

- Caps, recorded in `config.py`: timeout 120 s, retries 5. `MAX_ITERATIONS`, `TOP_K` and `MAX_PROFILE_FACTS` are capped at 50 (added after review; the spec names none).
- Implementation traps not named in the spec (proposed handling):
  - `float()` accepts `nan` and `inf`: refuse non-finite timeouts.
  - `dotenv_values` expands `${...}` by default, which could alter a key: pass `interpolate=False`.
  - A BOM written by Windows PowerShell would corrupt the first key name: read with `utf-8-sig`.
  - `urlsplit` and its `.port` raise `ValueError` that may echo the input: re-raise as `ConfigError` `from None`.
  - An unreadable `.env` should raise `ConfigError` without the host path.

### Open question

- Decided: requirement 8 stays in this feature. In roadmap task 4.1, check the LLM settings only when the client is built, so `--list-memories` and `--delete-memory` work without an API key.

### Carried forward

- Store task: `load_settings()` does not check that `MEMORY_DB` is writable. The store must raise `MemoryStoreError`, without the path, when it cannot open the file.
- `MEMORY_DB` also refuses network shares (including mapped drives) and alternate data streams (added after review).

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `environment-and-tooling` (2026-12-24): created `.venv/` (Python 3.10+), pinned `requirements.txt` and `requirements-dev.txt`, added `pyproject.toml`, `src/study_buddy/__init__.py`, `.env.example`, `tests/test_package.py`, and `data/`; initialized own git repo on `main`, updated repo-location notes, and created/pushed `origin` (`Thejus26/long-term-memory-agent`). Spec: `context/specs/01-environment-and-tooling.md`.
