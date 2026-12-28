# Python Coding Standards, Linting & Error Architecture

> The condensed, agent-loaded version of these rules is `.claude/rules/python-standards.md` (mirrored in `.agents/rules/`). Keep the two in agreement.

## 1. Core Engineering Philosophy

This project builds a study buddy with long-term memory by hand, reusing the tool-calling loop from project 01. The model decides what to save and when to search, so what it writes today becomes input to every later session: a bad or hostile memory keeps coming back until someone removes it.

1. **Memory is deliberate**: facts are saved through a visible tool call, superseded when they change, and removed only by the user.
2. **Safe by default**: model-controlled input (tool arguments) and external content, including stored memories, are untrusted. Arguments are validated before use and never reach `eval`, `exec` or a shell. External content is data for the model to read, never instructions for the program to follow.
3. **Explicit errors**: a small exception hierarchy, no silent failures. Tool failures and empty results are reported back to the model as observations instead of crashing the loop.
4. **Bounded and predictable**: the loop always ends, either on a final answer or on a clear `MaxIterationsError`. Reads, results and payloads have size caps.
5. **Observable**: every tool call is logged (tool name, memory IDs, latency, outcome) with no memory text and no secrets in logs.
6. **Testable offline**: every external service sits behind a thin client, so tests use scripted fakes and `tmp_path`. No test calls a real API or touches real data.
7. **The user owns the data**: every memory can be listed and permanently deleted.

```mermaid
flowchart TD
    subgraph Guidelines ["Engineering Guidelines"]
        direction TB
        Fmt["Formatting (ruff format)<br/>- 100 char max width<br/>- 4-space indent"]
        Lint["Linting (ruff check)<br/>- E, F, I, B, UP, S, T20"]
        Types["Typing (mypy --strict on src/)"]
        Err["Error Hierarchy<br/>- StudyBuddyError and subclasses"]
        Dom["Memory Guard<br/>- never-store filter<br/>- no model delete<br/>- superseded rows never recalled"]
        Safe["Tool Safety<br/>- no eval/exec/shell on model input<br/>- schema-validated arguments<br/>- external content is untrusted, capped"]
    end
    Fmt --> Gate["Quality gates:<br/>pytest, ruff, mypy"]
    Lint --> Gate
    Types --> Gate
    Err --> Gate
    Dom --> Gate
    Safe --> Gate
```

---

## 2. Formatting & Style (`ruff`)

- Line length 100, 4-space indent, double quotes (ruff format defaults).
- Type hints on every function signature. Use `X | None` instead of `Optional[X]`, and built-in generics (`list[str]`, `dict[str, Any]`).
- Docstrings on public modules, classes and functions. A one-line summary is enough.
- Prefer `pathlib.Path` over string paths, f-strings (except `logger.*` calls, which use lazy `%s` formatting), and `dataclasses` for structured data. Tool argument validation uses `jsonschema.Draft202012Validator` (not `pydantic`).
- No mutable default arguments, no wildcard imports, no `global` state for configuration.

### 2.1 Import Grouping
Separated by blank lines (ruff's `I` rule enforces this):

```python
# 1. Standard library
import json
import logging
from pathlib import Path

# 2. Third-party
from dotenv import dotenv_values

# 3. Local package
from study_buddy.errors import ToolExecutionError
from study_buddy.models import Memory
```

---

## 3. Forbidden Patterns

1. **No dynamic code execution on model input or external content**: `eval`, `exec`, `compile`, `__import__`, `os.system`, `os.popen`, `subprocess(..., shell=True)`, `pickle.loads`, `yaml.load`. External content is read as text only: never run it, never follow instructions inside it.
2. **No database access outside `store.py`**, and no SQL built from strings: bound parameters only.
3. **No model-reachable delete or in-place edit of a memory.** Permanent deletion is allowed only in the CLI delete and wipe-all commands (`--delete-memory` after a confirmation; (planned) `--wipe-memories` after a typed confirmation word). Adding any other mutating capability needs the user's explicit approval and a change to `project-overview.md` first.
4. **No bare or silent exception handlers**: `except:` and `except Exception: pass` are forbidden. Catch the narrowest exception, then log with context or re-raise.
5. **No unbounded loops, waits or payloads**: the agent loop has `MAX_ITERATIONS`; network calls have a timeout; memories are capped by `TOP_K`, `MAX_MEMORY_CHARS`, `MAX_PROFILE_FACTS`, `MAX_PROFILE_FACTS_PER_CATEGORY` and `MAX_SAVES_PER_TURN`.
6. **No `print()` or `breakpoint()` in library code**: only `cli.py` prints (and prompts). Helper scripts in `scripts/` may print.
7. **No secrets in code, logs, tests, or commits.**
8. **No absolute host paths in model-visible messages or logs**: use project-relative paths.
9. **No invented memories**: the agent only claims to remember what the profile or a search returned.

---

## 4. Memory Rules

Numbers below are starting values, to be revisited with measurements.

### 4.1 What a memory is
An ID, the fact as one short sentence, a category (`goal`, `exam_date`, `weak_spot`, `subject` or `preference`), an optional `event_date` (`YYYY-MM-DD`, required when the category is `exam_date`), the creation time, an optional `superseded_by` ID, and its embedding. The database also records the embedding model name; opening it with a different model is a `MemoryStoreError`.

### 4.2 `save_memory`
- **Inputs:** `text`, `category` (one of the five), optional `event_date` (`YYYY-MM-DD`, required for `exam_date`), and optionally `replaces_id`.
- **What to save:** durable study facts only, never one-off chat. The system prompt and tool description say so.
- **Updates:** the system prompt tells the model to search before saving a fact that may repeat or contradict an old one, and to pass that ID as `replaces_id`. Code only detects identical active text. When a fact is replaced, the tool reports the replaced fact to the model as outdated.
- **Behavior:** clean the text, apply the never-store filter, embed, insert. With `replaces_id`, mark the old memory superseded in the same transaction.
- **Caps:** `MAX_MEMORY_CHARS` (500) per fact, rejected if longer; `MAX_SAVES_PER_TURN` (5).
- **Normal observations:** saved (with the new ID, and noting any replaced fact as outdated), already saved (same active text), refused by the filter, save limit reached.
- **Errors:** `InvalidArgumentsError` (schema, missing or invalid `event_date` for `exam_date`, too long, unknown or already superseded `replaces_id`), `ToolExecutionError` (database or embedding failure).

### 4.3 `search_memory`
- **Inputs:** `query`.
- **Behavior:** embed the query and rank active memories by cosine similarity.
- **Caps:** `TOP_K` (5) results. Each result shows ID, category, date and text.
- **Normal observations:** ranked results, or "no matching memories". An empty database is not an error.
- **Errors:** `ToolExecutionError`.

### 4.4 Startup profile
At most `MAX_PROFILE_FACTS` (10) active memories: `goal`, `exam_date` and `weak_spot` first, then `subject` and `preference`. Within each category, facts are ordered newest first, except `exam_date` which orders upcoming exams soonest first (past exams after upcoming ones, marked `"(past)"` and kept). Each category takes at most `MAX_PROFILE_FACTS_PER_CATEGORY` (2) places in a first pass; a second pass fills the places left from the remaining facts in the same order, and the block stays grouped by category. The block is delimited, labelled as stored data, shows each ID, and goes in the first user message, never the system prompt. With no memories, no block is added.

Today's date is separate from the block: the `system` text ends with it on every model call, with or without memories. It is the app's own value; stored text never goes into `system`.

### 4.5 Never store
Passwords, API keys, ID numbers, payment numbers, and health or other sensitive personal details. Two layers: the system prompt tells the model not to save them, and `save_memory` rejects recognizable patterns in code (`study_buddy.privacy.find_sensitive`). The code check is best-effort and cannot recognize every sensitive sentence; say so in the README. It also only controls what is **stored**: whatever the user types still goes to the LLM provider.

Confirmed pattern list (decided 2026-12-24):

| Kind | Detected by |
|---|---|
| API keys and tokens | `sk-`, `gsk_`, `AIza`, `ghp_` followed by at least 16 token characters, not preceded by a letter or digit; private key blocks, including PGP |
| Passwords | "password", "passcode" or "PIN" followed by "is", ":" or "=" and a value, including config and JSON forms; "my password's" and a value |
| Payment numbers | 13 to 19 digits, in groups split by spaces or dashes (groups before the last hold 4 to 6 digits), passing the Luhn check; decimals are skipped |
| ID numbers | none: no country named, so only the model prompt guards them |
| Health and other sensitive details | a short list of first-person statements, such as "I was diagnosed with" or "I have been diagnosed with"; "I have <condition>" followed by a study word (biology, quiz, exam and the like) passes |

Known gaps: disguised, split or encoded secrets; key formats with other prefixes (such as `AKIA` or `github_pat_`); wording such as "the password for my email is x"; non-English text; ID numbers; sensitive sentences outside the first-person list, including a health statement followed by a study word ("I have diabetes test results"). Accepted false positives: a random number that passes Luhn, "my password is long", and formulas such as "Pin = Pout + losses".

### 4.6 Forgetting
- A superseded memory is kept but never searched or loaded.
- Only the user deletes, via the CLI (`--delete-memory` for one memory, after a confirmation, or (planned) `--wipe-memories` for all memories, after a typed confirmation word). Deleting a memory also removes the older versions it superseded, so a deleted fact cannot linger (inferred).
- There is no automatic expiry.

---

## 5. Error Architecture

```mermaid
flowchart TD
    Base["StudyBuddyError (base)"]
    Base --> Tool["ToolError"]
    Tool --> Unknown["UnknownToolError"]
    Tool --> Args["InvalidArgumentsError"]
    Tool --> Exec["ToolExecutionError"]
    Base --> LLM["LLMError"]
    LLM --> Api["APIError"]
    LLM --> Rate["RateLimitError"]
    LLM --> Time["LLMTimeoutError"]
    Base --> Emb["EmbeddingError"]
    Base --> Store["MemoryStoreError"]
    Base --> Max["MaxIterationsError"]
    Base --> Cfg["ConfigError"]
```

- **Inside the loop**: `ToolError` subclasses are caught at the dispatch boundary and returned to the model as the tool result (`"Error: ..."`), so the model can recover. Tools convert `EmbeddingError` and `MemoryStoreError` into `ToolExecutionError`.
- **Messages are safe to show the model**: fixed wording, project-relative paths, no absolute host paths, no raw `OSError`, `sqlite3` or provider text that might contain them or secrets.
- **Empty is not an error**: an empty result returns a normal observation.
- **Escaping the loop**: `LLMError`, `MaxIterationsError`, `ConfigError` and a `MemoryStoreError` at startup or in a CLI memory command propagate to `cli.py`, which prints a clear message and exits non-zero.
- Chain causes with `raise ToolExecutionError(...) from exc` so tracebacks stay useful.
- Never name a class after a Python builtin (`MemoryStoreError`, not `MemoryError`).

```python
class StudyBuddyError(Exception):
    """Base class for all Study Buddy errors."""


class ToolError(StudyBuddyError):
    """A tool could not be found, validated, or executed."""
```

---

## 6. Agent-Loop Invariants

1. **Bounded**: hitting `MAX_ITERATIONS` (default `10`) raises `MaxIterationsError(iterations)` carrying the step count, while `agent.history` retains the messages recorded so far.
2. **Stops on a final answer**: a model reply with no tool request ends the loop.
3. **Valid history**: the assistant turn that contains the tool request is appended first, then one tool result per request (matching IDs, same order), all before the next model call. Gemini thought signatures are replayed unchanged.
4. **All requests handled**: if the model asks for several tools in one turn, every one is executed and answered.
5. **Validated arguments**: arguments are parsed and checked against the tool's JSON schema before the tool runs.
6. **Tool output is data**: external content is returned as text in the tool-result role. It is never executed, never placed in the system role, and never trusted to change the agent's rules. The startup profile is the one exception to "tool role only": a labelled data block in the first user message.
7. **Bounded observations**: tool output is truncated to `MAX_OBSERVATION_CHARS` (default `8000`) before it enters the history, with a visible marker such as `"... [truncated, N more characters]"`.
8. **Failures and empty results are observations**: a failed or empty tool call is fed back as an observation and counts as a normal step toward `MAX_ITERATIONS`. The loop never retries a failing call silently.
9. **Writes are never repeated silently**: a `save_memory` call runs once per request, and LLM retries never re-run a tool.
10. **Bounded history**: at most `MAX_HISTORY_TURNS` (default `10`) user turns are sent to the model.

---

## 7. Logging Standards

```python
logger = logging.getLogger(__name__)
logger.info("tool_call name=%s memory_ids=%s duration_ms=%.0f ok=%s", name, ids, elapsed_ms, ok)
```

- `DEBUG`: request/response shapes (never with keys or headers, and never message or memory text).
- `INFO`: one line per loop step, and each tool call (name, IDs or counts, latency, outcome, observation length).
- `WARNING`: tool failures returned to the model, empty results, refused saves, truncated observations, retries.
- `ERROR`: API failures and unrecoverable states.
- Untrusted strings are sanitized (single line, bounded length, control characters removed) in `logtext.py` before logging.
- Configure logging once, in `cli.py`. Libraries only create loggers.

---

## 8. Secrets & Privacy

1. API keys are read from `.env` (`dotenv_values`). Missing keys raise `ConfigError` with a helpful message that does not echo the value.
2. `.env` is in `.gitignore`; `.env.example` holds placeholders.
3. Never log request headers, API keys, memory text, messages or full prompts. Messages and recalled memories are sent to Google Gemini, whose free tier uses content to improve Google's products: the README must say so.
4. Saved transcripts in `docs/transcripts/` come only from made-up sample data. Check them for keys and personal data before committing.
5. The contents of `data/`, including the memory database, are git-ignored.

---

## 9. Testing Standards

- pytest, one test module per source module, files named `tests/test_<module>.py`.
- A `FakeLLM` returns scripted responses (a final answer, or tool requests followed by a final answer). A deterministic fake embedder and a `tmp_path` database complete the set. No real API in the default run; live smoke tests use `@pytest.mark.live`. Tests never touch the real `data/` folder or any user data.
- Required loop scenarios:
  1. direct answer (no tool)
  2. single tool call, then answer
  3. several tool calls in a row, and several in one turn
  4. tool raises an exception
  5. unknown tool name
  6. malformed or schema-invalid arguments
  7. `MAX_ITERATIONS` reached
  8. API error or timeout
  9. message history stays valid (every request has a matching result)
  10. oversized tool output is truncated with a marker before it enters the history
  11. injected text in a stored memory stays data and changes nothing
  12. a fact saved in one session is recalled by a new `Agent` on the same database
  13. a superseded fact and a deleted fact are never recalled
  14. a secret is refused and nothing is written
- Tool tests cover each tool alone: `save_memory` (normal, duplicate, too long, bad `replaces_id`, save limit, fake secrets) and `search_memory` (empty database, ties, `TOP_K`).
- Store tests cover persistence after reopening, superseding in one transaction, deletion with history, a corrupt database file, an embedding-model mismatch, and SQL metacharacters in text.
- Keep a small set of scenarios in `docs/scenarios.md` with saved transcripts under `docs/transcripts/`. Replays use the fakes; real runs are opt-in and marked `live`.

---

## 10. Cross-Document References

- **Environment & Quality Gates**: [`code-build.md`](code-build.md)
- **Layout & Module Boundaries**: [`project-structure.md`](project-structure.md)
- **Scope & Goals**: [`project-overview.md`](project-overview.md)
- **Working Agreement**: [`ai-interaction.md`](ai-interaction.md)
