# Current Feature: shared-types-and-test-harness

## Status

In Progress

## Goals

Spec: `context/specs/03-shared-types-and-test-harness.md` (roadmap task 1.3). Branch: `feature/shared-types-and-test-harness`. Estimate: 7.5 h.

### Deliverables

- [ ] `src/study_buddy/models.py`: `Category` and the frozen dataclasses below, standard library only, `mypy --strict` clean.
- [ ] `tests/test_models.py`: construction, equality, frozen fields, unknown category raises `ValueError`.
- [ ] `tests/fakes.py`: `FakeLLM`, `RecordedCall`, response builders, `FakeEmbedder`, `assert_history_valid`.
- [ ] `tests/test_fakes.py`: script order, call recording, related text scores higher, one valid and five broken histories.
- [ ] `tests/conftest.py`: database path under `tmp_path`, made-up study facts, an "outside" file with a way to assert it is unchanged.

### Key signatures

```python
# models.py (all dataclasses frozen=True)
class Category(str, Enum):  # goal, exam_date, weak_spot, subject, preference
    ...
Memory(id: int, text: str, category: Category, created_at: datetime, superseded_by: int | None)
Message(role: Literal["user", "assistant", "tool"], content: str,
        tool_requests: tuple[ToolRequest, ...], tool_call_id: str | None)
ToolRequest(id: str, name: str, arguments: dict[str, Any] | str, thought_signature: str | None)
ToolResult(tool_call_id: str, content: str)
ToolSchema(name: str, description: str, parameters: dict[str, Any])
LLMResponse(text: str, tool_requests: tuple[ToolRequest, ...])

# tests/fakes.py
class FakeLLM:
    calls: list[RecordedCall]
    def send(self, messages: Sequence[Message], tools: Sequence[ToolSchema],
             system: str) -> LLMResponse: ...
class FakeEmbedder:
    def embed(self, text: str) -> list[float]: ...
def assert_history_valid(messages: Sequence[Message]) -> None: ...  # raises AssertionError
```

### Errors

- No new `StudyBuddyError` subclasses.
- A scripted exception entry is raised by `FakeLLM` as is, so API errors can be tested.
- A call after the script is used up fails the test with a clear message.
- `assert_history_valid` raises `AssertionError` naming the offending ID.

### Test scenarios

- A tool request then a final answer come back in order; both calls are recorded.
- Changing the caller's list after a call leaves the recorded call unchanged.
- Builders cover a final answer, one tool request, and several requests in one turn.
- A torque fact scores higher than a biology fact against a torque question.
- Same words give the same vector; empty text gives a zero vector.
- History fails on: missing result, wrong ID, wrong order, result with no request, a message between request and results, duplicate tool call IDs.
- The outside file is unchanged after a write inside the temporary database folder.

## Notes

- `models.py` imports only the standard library and holds no embedding; the vector stays in `store.py`.
- `created_at` is timezone-aware UTC. Memory IDs are integers.
- `arguments` stays a raw string when the model sends invalid JSON. `thought_signature` is passed through unchanged.
- Python 3.10: `enum.StrEnum` is not available, so use `(str, Enum)`.
- A dataclass does not check field types: `Category("x")` raises `ValueError`, but `Memory(category="x")` does not. The test targets the enum unless we add a `__post_init__`.
- Frozen is shallow: `FakeLLM` should deep-copy what it records so nested dicts cannot change afterwards.
- `FakeEmbedder` hashes a bag of words with `hashlib` (never `hash()`).
- `tests/` is already a package, so tests import from `tests.fakes`.
- Offline only: no network, no API key, no access to `data/`. All facts are made up.
- Out of scope: `LLMClient` and `EmbeddingClient` protocols, `run_scripted`, `tests/helpers.py`, `event_date`, any storage or network code. The `send` and `embed` signatures are assumed and may change with those protocols.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `errors-and-configuration` (2026-12-24): added `src/study_buddy/errors.py` (exception tree with `MaxIterationsError.iterations`), `src/study_buddy/config.py` (defaults, limit constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., encoding="utf-8-sig", interpolate=False)` and strict URL/path/limit validation), `tests/test_errors.py`, and `tests/test_config.py` (52 tests passing, ruff/format/mypy clean); documented relative `MEMORY_DB` limit in `README.md`. Spec: `context/specs/02-errors-and-configuration.md`.
- `environment-and-tooling` (2026-12-24): created `.venv/` (Python 3.10+), pinned `requirements.txt` and `requirements-dev.txt`, added `pyproject.toml`, `src/study_buddy/__init__.py`, `.env.example`, `tests/test_package.py`, and `data/`; initialized own git repo on `main`, updated repo-location notes, and created/pushed `origin` (`Thejus26/long-term-memory-agent`). Spec: `context/specs/01-environment-and-tooling.md`.
