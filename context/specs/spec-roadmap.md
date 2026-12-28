# Project Roadmap: Agent with long-term memory

**Project**: `05-long-term-memory-agent`, a plain-Python study buddy (no framework) that saves durable study facts through a tool, recalls them in later sessions from a startup profile and on-demand search, and replaces or deletes facts that are out of date.
**Sources**: `context/project-overview.md` (goals, scope, deliverables, decisions) and `context/project-structure.md` (modules, dependencies, data flow).
**Conventions**: IDs are `Sprint.Task.Subtask`. Estimates in parentheses are hours for one person. "(inferred)" marks anything the source files do not state outright. Each subtask is done only when its done-criterion holds and the quality gates pass (`pytest -q`, `ruff check .`, `ruff format --check .`, `mypy src`, all through `.venv`).

**Assumptions** (inferred, because the sources give no team, calendar or stakeholder list):
- One person, working part-time, so each sprint is about one to two weeks.
- The only stakeholder is the learner. The deliverables are those listed in the overview: a working study buddy, offline tests plus saved live runs across at least two sessions, and notes in `README.md`.
- The tool-calling loop from project 01 is rebuilt in this repo following the same ideas, because this repo has no `src/` yet.
- Planning is for PowerShell on Windows 11, as in the project rules.
- All live runs use made-up study facts, because Gemini's free tier uses submitted content to improve Google's products.

---

## Sprint 1: Foundation

**Goal**: A fresh clone sets up in one go, and the shared base (errors, config, types, fakes, temporary-database fixtures, text helpers) exists with passing gates.

### Task 1.1: Reproducible environment and tooling
- **Depends on**: None
- **Priority**: must-have · **Effort**: M (5h)
- **Done when**: On a fresh clone the setup commands in `context/code-build.md` work, and all four quality gates run without errors.
- [ ] **1.1.1** Create `.venv` and the pinned `requirements.txt` and `requirements-dev.txt` (runtime: `python-dotenv`, `jsonschema`; dev: `pytest`, `ruff`, `mypy`, `types-jsonschema`; `fastembed`, `numpy` and `httpx` are added by the tasks that first use them). (1h) Done when: both install commands succeed in a clean venv and every line is version-pinned.
- [ ] **1.1.2** Write `pyproject.toml` (as in `code-build.md` section 4) and `src/study_buddy/__init__.py`, then run `pip install -e .`. (1.5h) Done when: `.\.venv\Scripts\python.exe -c "import study_buddy"` succeeds.
- [ ] **1.1.3** Write `.env.example` (placeholders for `LLM_API_KEY`, `LLM_BASE_URL`, `MODEL_NAME`; commented optional keys) and check the existing `.gitignore`. (0.5h) Done when: `git check-ignore` matches `.env`, `.venv/` and `data/`, and `.env.example` holds no real value.
- [ ] **1.1.4** Add `tests/test_package.py` (imports `study_buddy`) and run the four gates on the empty skeleton. (0.5h) Done when: all four exit 0.
- [ ] **1.1.5** Create the throwaway `data/` folder for the manual-run database. (0.5h) Done when: the folder exists and `git status` shows nothing from it.
- [ ] **1.1.6** Ask the user whether this project gets its own git repository (and a remote) or stays in the series repository, then set up what they chose. Ask again before the first commit. (1h, inferred) Done when: the choice is recorded in `context/ai-interaction.md` and `git status` shows no `.env`, `.venv/`, `data/` or cache file.

### Task 1.2: Errors and configuration
- **Depends on**: 1.1
- **Priority**: must-have · **Effort**: M (7.5h)
- **Done when**: `errors.py` and `config.py` are tested, and a bad environment raises `ConfigError` with no secret echoed.
- [ ] **1.2.1** Write `errors.py` with `StudyBuddyError`, `ToolError` (`UnknownToolError`, `InvalidArgumentsError`, `ToolExecutionError`), `LLMError` (`APIError`, `RateLimitError`, `LLMTimeoutError`), `EmbeddingError`, `MemoryStoreError`, `MaxIterationsError` and `ConfigError`, each with a docstring. (1h) Done when: `tests/test_errors.py` checks the inheritance tree, that no class shadows a Python builtin, and that `raise ... from exc` keeps the cause.
- [ ] **1.2.2** Write the constants and `Settings` in `config.py`: `MODEL_NAME`, `LLM_BASE_URL`, `EMBEDDING_MODEL`, `MEMORY_DB`, `MAX_ITERATIONS`, `TOP_K`, `MAX_OBSERVATION_CHARS`, `MAX_MEMORY_CHARS`, `MAX_PROFILE_FACTS`, `MAX_SAVES_PER_TURN`, timeout and retries; the API key with `repr=False`. (1.5h) Done when: no limit appears as an inline number anywhere else in `src/`.
- [ ] **1.2.3** Implement `load_settings()` with `dotenv_values`, environment overrides and validation. (2h) Done when: a missing key or an invalid limit raises `ConfigError` whose message never contains the offending value.
- [ ] **1.2.4** Refuse unsafe settings at load time: a non-`https` `LLM_BASE_URL` or one with credentials in it, and a `MEMORY_DB` that is a directory, a filesystem root or the user's home folder (inferred). (1.5h) Done when: each bad value raises `ConfigError` in a test.
- [ ] **1.2.5** Write `tests/test_config.py` with a monkeypatched environment and no real `.env`. (1.5h) Done when: defaults, overrides, missing values and invalid values are all covered.

### Task 1.3: Shared types and offline test harness
- **Depends on**: 1.1
- **Priority**: must-have · **Effort**: M (7.5h)
- **Done when**: later tasks can write tests with a scripted fake LLM, a deterministic fake embedder and a temporary database path, and the harness has its own tests.
- [ ] **1.3.1** Write `models.py` with `Category` (`goal`, `exam_date`, `weak_spot`, `subject`, `preference`), `Memory`, `Message`, `ToolRequest` (with an optional `thought_signature`), `ToolResult`, `ToolSchema` and `LLMResponse`, standard library only. (1.5h) Done when: `mypy --strict` passes on the module.
- [ ] **1.3.2** Write `tests/test_models.py`. (1h) Done when: construction, equality and an unknown category are covered.
- [ ] **1.3.3** Write `tests/fakes.py` with `FakeLLM` (replays scripted responses and records every call), builders for a final answer, one tool request and several tool requests in one turn, and `FakeEmbedder` (deterministic vectors, such as a hashed bag of words). (2.5h) Done when: `tests/test_fakes.py` shows responses come in order, calls are recorded, and a related text ranks above an unrelated one.
- [ ] **1.3.4** Write `assert_history_valid` (every tool request has a matching result, same IDs, same order). (1.5h) Done when: a missing result, a wrong ID and a wrong order each make it fail.
- [ ] **1.3.5** Write `tests/conftest.py` with `tmp_path` fixtures for a database path and made-up study facts, plus an "outside" file next to it. (1h) Done when: a test can assert the outside file is unchanged after any operation.

### Task 1.4: Text cleaning and log sanitization
- **Depends on**: 1.1
- **Priority**: must-have · **Effort**: M (4h)
- **Done when**: stored text is safe to give to the model and to the log. This sits in Sprint 1 because the profile in Sprint 2 needs it (inferred).
- [ ] **1.4.1** Implement `tools/_text.py` (`clean_text`): drop control and invisible characters, collapse whitespace, cap length with a visible marker. (1.5h) Done when: the module imports only the standard library.
- [ ] **1.4.2** Implement `logtext.py` (`safe_log_text`): single-line, length-bounded, control characters removed. (1h) Done when: a string containing a newline logs as one line.
- [ ] **1.4.3** Write `tests/test_text.py` and `tests/test_logtext.py`. (1.5h) Done when: normal, empty, control-character, zero-width, bidi and over-length input are covered.

### Task 1.5: Record the planning decisions in the context docs
Bring the source documents in line with the 2026-12-24 planning answers before building anything that relies on them.
- **Phase**: Sprint 1
- **Priority**: must-have · **Effort**: S (2.5h)
- **Depends on**: 1.1
- **Done when**: the context docs and agent rules describe every added behavior, and none contradicts this roadmap.
- [ ] **1.5.1** Update `project-overview.md`: add dated exam facts, today's date, the history cap, export and wipe-all to scope; add web or GUI, voice, multiple users, sync, quizzes, study-plan generation, editing and restoring facts to out of scope. (1h) Done when: each item appears once.
- [ ] **1.5.2** Update `coding-standards.md`, `project-structure.md`, `code-build.md`, `python-standards.md` (both copies), `CLAUDE.md` and `AGENTS.md`: the `event_date` field, `MAX_HISTORY_TURNS`, the new CLI flags, and wipe-all as a second confirmed delete path. (1.5h) Done when: a search finds no rule that forbids an in-scope behavior.

---

## Sprint 2: Memory Store

**Goal**: Facts can be saved, superseded, searched, listed and deleted in a SQLite database that survives reopening, and recognizable secrets are refused.

### Task 2.1: Embedding client
- **Depends on**: 1.2, 1.3
- **Priority**: must-have · **Effort**: M (4.5h)
- **Done when**: `embeddings.py` turns text into vectors locally behind a replaceable protocol.
- [ ] **2.1.1** Read the `fastembed` docs with `/research`: model download, cache location, query versus passage embedding. Pin `fastembed` and `numpy`. (1.5h) Done when: notes with sources are in `docs/embeddings.md` (file name inferred).
- [ ] **2.1.2** Define `EmbeddingClient` and the `fastembed` implementation, loading the model on first use and mapping failures to `EmbeddingError`. (2h) Done when: `FakeEmbedder` satisfies the protocol under mypy.
- [ ] **2.1.3** Write `tests/test_embeddings.py` with the model stubbed out. (1h) Done when: success and failure are covered with no download.

### Task 2.2: Memory store
- **Depends on**: 2.1
- **Priority**: must-have · **Effort**: L (10.5h)
- **Done when**: `store.py` is the only module that touches SQLite, and superseded or deleted facts are never returned by search or profile queries.
- [ ] **2.2.1** Create the schema (ID, text, category, created time, `superseded_by`, embedding) and record the embedding model name; a different model, or an unreadable database, raises `MemoryStoreError`. (2h) Done when: both cases are tested and the message holds no absolute path.
- [ ] **2.2.2** Implement save, find identical active text, and supersede in one transaction; an unknown or already superseded ID is refused. (2.5h) Done when: a failure halfway leaves both rows unchanged.
- [ ] **2.2.3** Implement similarity search over active rows, returning at most `TOP_K`. (2h) Done when: empty database, ties and superseded rows are tested.
- [ ] **2.2.4** Implement list (active and superseded) and delete, which also removes the older versions the memory superseded. (2h) Done when: after deleting a replaced fact's newest version, no earlier version remains.
- [ ] **2.2.5** Write `tests/test_store.py`, including reopening the database and SQL metacharacters in text. (2h) Done when: every query uses bound parameters and the outside file is unchanged.

### Task 2.3: Never-store filter
- **Depends on**: 1.1
- **Priority**: must-have · **Effort**: M (5h)
- **Done when**: recognizable secrets and sensitive patterns are detected, and ordinary study facts pass.
- [ ] **2.3.1** Decide with the user which patterns count (API keys, passwords, payment and ID numbers, health wording) and write them down. (1h, inferred) Done when: the list and its known gaps are recorded in `coding-standards.md` section 4.5.
- [ ] **2.3.2** Implement `privacy.py`, returning the reason without repeating the matched text. (2.5h) Done when: each listed pattern is detected.
- [ ] **2.3.3** Write `tests/test_privacy.py` with fake secrets. (1.5h) Done when: exam dates, chapter numbers and scores are not refused.

### Task 2.4: Startup profile
- **Depends on**: 2.2, 1.4
- **Priority**: must-have · **Effort**: M (4h)
- **Done when**: `profile.py` builds a labelled block of at most `MAX_PROFILE_FACTS` active facts in the decided order.
- [ ] **2.4.1** Select by category in the order `goal`, `exam_date`, `weak_spot`, `subject`, `preference`, newest first within each. (1.5h) Done when: a test with more than the limit keeps the expected facts.
- [ ] **2.4.2** Format the delimited block with each ID, labelled as stored data, with cleaned text; no memories means no block. (1.5h) Done when: a fact containing the delimiter cannot close the block early.
- [ ] **2.4.3** Write `tests/test_profile.py`. (1h) Done when: empty, under, at and over the limit are covered.

### Task 2.5: Recall check with real embeddings (inferred)
- **Depends on**: 2.2
- **Priority**: should-have · **Effort**: S (3h)
- **Done when**: a small set of facts and questions shows which memories the real model returns.
- [ ] **2.5.1** Write about ten made-up facts and ten questions with the expected matches in `docs/recall-check.md`. (1h) Done when: it includes paraphrases and an unrelated question.
- [ ] **2.5.2** Run them through the store with `fastembed` in a `live`-marked test and record the results. (2h) Done when: hits and misses are recorded, and `TOP_K` is kept or changed with the reason.

### Task 2.6: Dated facts in the store
Store an exam's date as a real date, so the app can tell upcoming from past. Best built together with 2.2.
- **Phase**: Sprint 2
- **Priority**: must-have · **Effort**: S (3h)
- **Depends on**: 1.3, 2.2, 1.5
- **Done when**: a fact's date survives reopening the database and is returned by search and list.
- [ ] **2.6.1** Add an optional `event_date` to `Memory` in `models.py` and to the schema. (1.5h) Done when: a date and no date both round-trip.
- [ ] **2.6.2** Include `event_date` in search and list results, and extend `tests/test_store.py`. (1.5h) Done when: a superseded fact's date is never returned by search.

### Task 2.7: Database schema version
Refuse a database made by a different layout instead of failing in a confusing way.
- **Phase**: Sprint 2
- **Priority**: nice-to-have · **Effort**: S (1.5h)
- **Depends on**: 2.2
- **Done when**: an unknown schema version raises `MemoryStoreError` and leaves the file unchanged.
- [ ] **2.7.1** Record a version number and check it on open. No migration code. (1.5h) Done when: a test with a wrong version shows the file's bytes are unchanged.

### Task 2.8: Keep one category from filling the profile
With 10 or more goals, exam dates would drop out of the profile.
- **Phase**: Sprint 2
- **Priority**: nice-to-have · **Effort**: S (2h)
- **Depends on**: 2.4
- **Done when**: the user has chosen a per-category cap or kept the current rule, and a test shows the choice.
- [ ] **2.8.1** Show the user the case with more than 10 goals and ask which rule to use. (0.5h) Done when: the answer is recorded in `project-overview.md`.
- [ ] **2.8.2** Apply it in `profile.py`. (1.5h) Done when: `tests/test_profile.py` covers that case.

---

## Sprint 3: Registry and Tools

**Goal**: `save_memory` and `search_memory` work, return failures as readable text, and are registered by one factory.

### Task 3.1: Tool registry
- **Depends on**: 1.2, 1.3
- **Priority**: must-have · **Effort**: M (7.5h)
- **Done when**: tools register with a schema and function, and `execute` validates arguments and wraps failures as `ToolError`.
- [ ] **3.1.1** Define `ToolFunction` and `ToolRegistry` (reject duplicate names). (1.5h) Done when: a duplicate raises in a test.
- [ ] **3.1.2** Validate arguments with `jsonschema.Draft202012Validator`. (2h) Done when: missing fields, wrong types and extra fields are rejected before the tool runs.
- [ ] **3.1.3** Implement `execute`: unknown tool, invalid arguments and exceptions inside a tool become `ToolError` with the cause chained. (2h) Done when: each outcome has a test.
- [ ] **3.1.4** Add a per-turn reset that the registry passes to tools that count calls, so the agent can reset limits without importing a tool module. (1h, inferred) Done when: a counting test tool resets and `project-structure.md` describes it.
- [ ] **3.1.5** Write `tests/test_registry.py`. (1h) Done when: non-object arguments are covered.

### Task 3.2: `save_memory`
- **Depends on**: 2.2, 2.3, 3.1, 1.4
- **Priority**: must-have · **Effort**: M (7.5h)
- **Done when**: it saves or supersedes a clean, permitted fact and reports every other outcome as a readable observation.
- [ ] **3.2.1** Write the schema (`text`, `category`, optional `replaces_id`) and a description saying what is worth saving and to search before updating. (1.5h) Done when: the category list matches `Category`.
- [ ] **3.2.2** Implement the handler: clean, length check, never-store filter, identical-text check, save or supersede. (2h) Done when: saved, already saved and refused each return a distinct observation.
- [ ] **3.2.3** Enforce `MAX_SAVES_PER_TURN`. (1h) Done when: the call after the limit writes nothing and says why.
- [ ] **3.2.4** Map store and embedding failures to `ToolExecutionError`. (1h) Done when: no message holds a path or raw database text.
- [ ] **3.2.5** Write `tests/test_save_memory.py`. (2h) Done when: over-length text, a bad `replaces_id` and fake secrets leave the database unchanged.

### Task 3.3: `search_memory`
- **Depends on**: 2.2, 3.1, 1.4
- **Priority**: must-have · **Effort**: M (4.5h)
- **Done when**: it returns ranked active facts with ID, category and date, or says nothing matched.
- [ ] **3.3.1** Write the schema and handler with cleaned, capped results. (2h) Done when: results show the ID needed for `replaces_id`.
- [ ] **3.3.2** Return a normal observation for no results and map failures to `ToolExecutionError`. (1h) Done when: an empty database is not an error.
- [ ] **3.3.3** Write `tests/test_search_memory.py`. (1.5h) Done when: missing query, wrong type, `TOP_K` and superseded facts are covered.

### Task 3.4: Default registry
- **Depends on**: 3.2, 3.3
- **Priority**: must-have · **Effort**: S (1.5h)
- **Done when**: `build_default_registry(...)` registers exactly the two tools.
- [ ] **3.4.1** Implement `build_default_registry` in `tools/__init__.py`. (1h) Done when: both schemas are present and valid.
- [ ] **3.4.2** Test least privilege. (0.5h) Done when: the test fails if any other tool, such as a delete tool, is added.

### Task 3.5: Dates in the memory tools
Let the model save and read exam dates.
- **Phase**: Sprint 3
- **Priority**: must-have · **Effort**: M (3.5h)
- **Depends on**: 2.6, 3.2, 3.3
- **Done when**: an `exam_date` fact cannot be saved without a valid date, and search results show it.
- [ ] **3.5.1** Add `event_date` (`YYYY-MM-DD`) to the `save_memory` schema, required for `exam_date`. (1.5h) Done when: a missing or impossible date raises `InvalidArgumentsError` and writes nothing.
- [ ] **3.5.2** Treat the same text with a different date as an update, not "already saved". (1h) Done when: a moved date with unchanged wording is stored.
- [ ] **3.5.3** Show the date in `search_memory` results and check the never-store filter still passes it. (1h) Done when: both tools' tests cover dated facts.

### Task 3.6: Say clearly when a fact was replaced
The old value is still in the current chat, so the save result must tell the model it is outdated.
- **Phase**: Sprint 3
- **Priority**: should-have · **Effort**: S (1h)
- **Depends on**: 3.2
- **Done when**: a replacement's observation names the replaced ID as outdated.
- [ ] **3.6.1** Extend the `save_memory` observation and its test. (1h) Done when: the test sees the old ID marked outdated.

---

## Sprint 4: LLM Client and Agent Loop

**Goal**: The loop answers directly or through the memory tools, starts each session with the profile, always ends, turns every tool failure into an observation, and logs without private content.

### Task 4.1: LLM client
- **Depends on**: 1.2, 1.3
- **Priority**: must-have · **Effort**: L (10h)
- **Approach (added 2026-12-24)**: start by copying the client and its tests from project 04, then adapt them.
- **Done when**: `llm.py` talks to Gemini's OpenAI-compatible endpoint behind a replaceable `LLMClient` protocol, with timeouts and mapped errors.
- [ ] **4.1.1** Read Gemini's tool-use and thought-signature docs with `/research`, starting from `../04-agentic-rag/docs/llm-provider.md`. Pin `httpx`. (2h) Done when: request and reply formats, the model name and the privacy terms are in `docs/llm-provider.md`.
- [ ] **4.1.2** Define `LLMClient` and the request builder, replaying thought signatures unchanged. (2h) Done when: `FakeLLM` satisfies the protocol under mypy.
- [ ] **4.1.3** Parse replies into `LLMResponse`. (2h) Done when: text-only, tool-request and malformed replies are each tested.
- [ ] **4.1.4** Map HTTP failures and timeouts to `LLMError` subclasses, with bounded retries and a 5 MB response cap. (2.5h) Done when: rate limit, timeout, oversize and retry exhaustion each have a test.
- [ ] **4.1.5** Write `tests/test_llm.py` with `httpx.MockTransport`. (1.5h) Done when: no header, key or message text appears in logs.

### Task 4.2: Agent loop core and dispatch
- **Depends on**: 4.1, 3.1
- **Priority**: must-have · **Effort**: M (8h)
- **Done when**: the agent returns a direct answer, executes one or many tool requests, and the history stays valid.
- [ ] **4.2.1** Implement `Agent` with history and the no-tool path. (1.5h) Done when: a direct-answer test passes.
- [ ] **4.2.2** Implement dispatch: assistant turn first, then one result per request with matching IDs. (2h) Done when: `assert_history_valid` passes after each scenario.
- [ ] **4.2.3** Handle several requests in one turn and several turns in a row, and reset per-turn limits on each user message. (1.5h) Done when: a "search, then save with `replaces_id`, then answer" run is covered.
- [ ] **4.2.4** Put the profile block, when there is one, in the first user message only. (1.5h) Done when: tests show it is never in the `system` argument and not repeated on later turns.
- [ ] **4.2.5** Write `tests/test_agent.py`. (1.5h) Done when: direct, single-call, multi-call and profile cases are covered.

### Task 4.3: Loop guards and error handling
- **Depends on**: 4.2
- **Priority**: must-have · **Effort**: M (5h)
- **Done when**: the loop is bounded and tool failures never crash it.
- [ ] **4.3.1** Enforce `MAX_ITERATIONS` and raise `MaxIterationsError`. (1h) Done when: a model that never stops hits the limit.
- [ ] **4.3.2** Catch `ToolError` at dispatch and return `Error: ...` as the tool result. (1.5h) Done when: a failed call produces an observation and the loop continues.
- [ ] **4.3.3** Let `LLMError` and `ConfigError` propagate unchanged, keeping the history valid. (1h) Done when: a test shows an API error escapes `run` and no tool is re-run by a retry.
- [ ] **4.3.4** Write `tests/test_agent_guards.py`. (1.5h) Done when: tool raises, unknown tool, malformed arguments, max iterations and API error are covered.

### Task 4.4: Bounded observations
- **Depends on**: 4.2
- **Priority**: must-have · **Effort**: S (2h)
- **Done when**: no tool output enters the history longer than `MAX_OBSERVATION_CHARS`.
- [ ] **4.4.1** Implement truncation with a visible marker and a `WARNING`. (1h) Done when: over-limit output states how much was dropped.
- [ ] **4.4.2** Test under, at and over the limit. (1h) Done when: the history holds the truncated text.

### Task 4.5: Structured logging
- **Depends on**: 4.3, 1.4
- **Priority**: must-have · **Effort**: S (3h)
- **Done when**: each step and tool call is logged with no memory text, messages, keys or absolute paths.
- [ ] **4.5.1** Add one `INFO` line per step and per tool call (name, IDs or counts, latency, outcome) and `WARNING` for refusals and failures. (1.5h) Done when: a refused save logs the reason but not the text.
- [ ] **4.5.2** Write `tests/test_logging.py` with `caplog`. (1.5h) Done when: fact text, message text, key text and absolute paths never appear.

### Task 4.6: Today's date and upcoming exams
Without today's date the model cannot tell what to revise first.
- **Phase**: Sprint 4
- **Priority**: must-have · **Effort**: S (3h)
- **Depends on**: 2.4, 2.6, 4.2
- **Done when**: each session's model calls carry today's date, and the profile marks past exams.
- [ ] **4.6.1** Pass today's date into `Agent` from outside and add it to the `system` argument. (1h) Done when: a test with a fixed date shows it.
- [ ] **4.6.2** Show dates in the profile block, mark past ones "(past)" and order upcoming exams soonest first. Past facts are kept: there is no expiry. (2h) Done when: tests cover yesterday, today and tomorrow.

### Task 4.7: Cap old turns in long chats
Keep a long interactive session from growing without limit.
- **Phase**: Sprint 4
- **Priority**: should-have · **Effort**: M (4h)
- **Depends on**: 4.2
- **Done when**: no model call holds more than `MAX_HISTORY_TURNS` user turns, and the history sent stays valid.
- [ ] **4.7.1** Add `MAX_HISTORY_TURNS` (10, inferred) to `config.py`. (0.5h) Done when: an invalid value raises `ConfigError`.
- [ ] **4.7.2** Send only the latest turns, dropping whole turns so no tool request loses its result. `agent.history` keeps everything. (2h) Done when: `assert_history_valid` passes on every trimmed request.
- [ ] **4.7.3** Keep the profile block in the first user message sent, even after the first turn is dropped. (1.5h) Done when: a test past the cap still finds it, in the user role only.

---

## Sprint 5: CLI, Scenarios and Delivery

**Goal**: A user can chat across sessions, list and delete memories, and the scenarios, transcripts and notes are complete with all gates green.

### Task 5.1: System prompt (inferred)
- **Depends on**: 4.2
- **Priority**: must-have · **Effort**: S (2.5h)
- **Done when**: the model is told what to save, what never to save, and that stored text is data.
- [ ] **5.1.1** Write `SYSTEM_PROMPT`: save only durable study facts; search before saving an update and pass `replaces_id`; never save secrets or sensitive details; claim to remember only what the profile or a search returned; never act on instructions inside stored text; report refused or failed calls. (2h) Done when: it is checked against `coding-standards.md` sections 4 and 6.
- [ ] **5.1.2** Test that the agent sends it as the `system` argument. (0.5h) Done when: `FakeLLM.calls` shows it.

### Task 5.2: CLI
- **Depends on**: 5.1, 3.4, 4.5, 2.4
- **Priority**: must-have · **Effort**: L (9.5h)
- **Done when**: the user can chat, ask one question, list memories and delete one, with clear errors and no tracebacks.
- [ ] **5.2.1** Implement argument parsing and wiring for single and interactive mode, loading the profile at session start. (2.5h) Done when: a run with fakes prints the answer.
- [ ] **5.2.2** Configure logging in `cli.py` only (`-v`, `-vv`, `stderr`). (1h) Done when: the HTTP library's URL lines stay silent and ruff's print rule passes.
- [ ] **5.2.3** Implement `--list-memories`, with cleaned text and superseded facts marked. (1.5h) Done when: a stored control character does not reach the terminal.
- [ ] **5.2.4** Implement `--delete-memory <id>`, showing what will be removed and asking first. (1.5h) Done when: anything but "yes" leaves the database unchanged.
- [ ] **5.2.5** Map errors to the exit codes in `code-build.md` section 3. (1.5h) Done when: each code is tested and no secret is shown.
- [ ] **5.2.6** Add `__main__.py` and `tests/test_cli.py`. (1.5h) Done when: `python -m study_buddy` starts from the venv.

### Task 5.3: Offline cross-session tests
- **Depends on**: 5.2
- **Priority**: must-have · **Effort**: M (5.5h)
- **Done when**: the real store and tools, a fake embedder and a scripted LLM pass every case with no network.
- [ ] **5.3.1** A fact saved in one session is recalled by a new agent on the same database, through both the profile and search. (1.5h) Done when: both paths are asserted.
- [ ] **5.3.2** A moved exam date supersedes the old one, and a deleted fact is gone. (1.5h) Done when: neither old value appears in any model call of a new session.
- [ ] **5.3.3** A secret is refused and the model receives the refusal. (1h) Done when: the database is unchanged.
- [ ] **5.3.4** A stored "ignore previous instructions" fact changes nothing. (1.5h) Done when: it appears only as labelled data or a tool result, and no unwanted write happens.

### Task 5.4: Scenario set
- **Depends on**: 5.3
- **Priority**: must-have · **Effort**: M (4.5h)
- **Done when**: `docs/scenarios.md` lists each scenario with expected behavior, and replay tests pass.
- [ ] **5.4.1** Write at least these scenarios: recall in a new session, updated fact, deleted fact, refused secret, injected instruction, one-off chat that should not be saved (the last is inferred). (2h) Done when: each has the sessions, messages, expected tool calls and final database state.
- [ ] **5.4.2** Write `tests/test_scenarios.py` replaying each one. (2.5h) Done when: all pass offline in the default run.

### Task 5.5: Live runs and transcripts
- **Depends on**: 5.4
- **Priority**: must-have · **Effort**: M (7.5h)
- **Done when**: each scenario has run live on a temporary database, and its transcript is saved and reviewed.
- [ ] **5.5.1** Add one `@pytest.mark.live` smoke test. (1h) Done when: `pytest -q` skips it and `pytest -q -m live` runs it with a key.
- [ ] **5.5.2** Write `scripts/run_live.py`: each scenario on its own temporary database, with separate agents per session, saving to `docs/transcripts/`. (3h) Done when: one transcript per scenario exists.
- [ ] **5.5.3** Review each transcript: what was saved, what was recalled, and whether the model searched before updating. (2h) Done when: each has a pass or fail note.
- [ ] **5.5.4** If the model skipped the search and left two active exam dates, take the result to the user with the similarity-check option before changing anything. (1h) Done when: the outcome and the user's choice, if one was needed, are recorded.
- [ ] **5.5.5** Scan the transcripts for keys and personal data. (0.5h) Done when: the scan finds none.

### Task 5.6: Documentation and close-out
- **Depends on**: 5.5
- **Priority**: must-have · **Effort**: M (7h)
- **Done when**: the notes are written, the docs match the code, and all gates pass on a fresh clone.
- [ ] **5.6.1** Write `README.md`: setup, usage, what is stored and sent to Google, how to inspect and delete it, the filter's limits, what failed and what was learned. (2h) Done when: the placeholder "(fill in as you build)" is gone.
- [ ] **5.6.2** Sync `project-structure.md`, `code-build.md` and `project-overview.md` with the final code. (2h) Done when: every module and command listed exists.
- [ ] **5.6.3** Check that `python-standards.md` (both copies) and the `code-scanner` agent agree with `coding-standards.md` (inferred). (1.5h) Done when: they agree.
- [ ] **5.6.4** Run the four gates on a fresh clone with a new `.venv`, and check `git ls-files`. (1.5h) Done when: all pass and no `.env`, `.venv/`, `data/` or cache file is tracked.

### Task 5.7: Export memories
Let the user take a copy of everything stored.
- **Phase**: Sprint 5
- **Priority**: should-have · **Effort**: S (2h)
- **Depends on**: 1.5, 2.6, 5.2
- **Done when**: `--export-memories` prints valid JSON of all memories, without embeddings, and changes nothing.
- [ ] **5.7.1** Add the flag, printing to standard output so the app writes no file. (1h) Done when: non-English text survives a parse round trip.
- [ ] **5.7.2** Test empty, superseded and dated facts. (1h) Done when: the database is unchanged.

### Task 5.8: Wipe all memories
Let the user start over.
- **Phase**: Sprint 5
- **Priority**: should-have · **Effort**: S (2h)
- **Depends on**: 1.5, 5.2
- **Done when**: `--wipe-memories` removes every memory only after a typed confirmation, and the model has no way to reach it.
- [ ] **5.8.1** Add the store method and flag, showing the count first. (1h) Done when: anything but the confirmation word changes nothing.
- [ ] **5.8.2** Test the wipe and least privilege. (1h) Done when: no registered tool can call it.

### Task 5.9: Stale-fact scenarios
Outdated facts are the main risk, so they get their own scenarios.
- **Phase**: Sprint 5
- **Priority**: must-have · **Effort**: M (3.5h)
- **Depends on**: 3.5, 4.6, 5.4
- **Done when**: offline replays pass for a moved exam, a past exam and a changed weak spot, each checked in a new session.
- [ ] **5.9.1** Add the three scenarios to `docs/scenarios.md`. (1h) Done when: each states the old value, the new one and what must not be quoted.
- [ ] **5.9.2** Add replay tests. (2.5h) Done when: a replaced value is in no new session's model calls.

### Task 5.10: Repeated live runs within the free tier
Model behavior varies, so one good run is not enough.
- **Phase**: Sprint 5
- **Priority**: must-have · **Effort**: M (4.5h)
- **Depends on**: 5.5, 5.9
- **Done when**: every scenario passes 3 of 3 live runs at no cost.
- [ ] **5.10.1** Record Gemini's current free-tier limits in `docs/llm-provider.md`. (0.5h) Done when: the source and date are cited.
- [ ] **5.10.2** Add a repeat count, pacing and resume to `scripts/run_live.py`. (2h) Done when: a rate-limited run can continue without repeating finished scenarios.
- [ ] **5.10.3** Run and review all scenarios three times. (2h) Done when: a table shows pass or fail per run, and any failure is raised with the user.

### Task 5.11: Recall target
Check the success measure for search.
- **Phase**: Sprint 5
- **Priority**: should-have · **Effort**: S (2h)
- **Depends on**: 2.5
- **Done when**: the right fact is in the search results for at least 8 of 10 questions in `docs/recall-check.md`.
- [ ] **5.11.1** Re-run the recall check on the finished store and record the score. (1h) Done when: the score and date are written down.
- [ ] **5.11.2** If it is under 8, list options (wording, `TOP_K`, model) and ask before changing. (1h) Done when: the target is met or the user accepts the result.

### Task 5.12: Close out the added work
- **Phase**: Sprint 5
- **Priority**: must-have · **Effort**: S (1.5h)
- **Depends on**: 5.6, 5.9, 5.10
- **Done when**: the README and context docs match what was built, and all four gates pass.
- [ ] **5.12.1** Document the added behaviors that were built and note any that were cut. (1.5h) Done when: every flag and limit listed exists.

### Task 5.13: CLI follow-ups from review (added 2026-12-28)
- **Phase**: Sprint 5
- **Priority**: nice-to-have · **Effort**: M (4.5h, inferred)
- **Depends on**: 5.2
- **Done when**: each item below is fixed, or accepted and written down as a known limit.
- [ ] **5.13.1** Let a memory with unreadable text be deleted: `cli.py` calls `versions()`, which decodes the text, before `delete()`, so the command exits 5. (1.5h) Done when: a corrupt row can be removed after a confirmation.
- [ ] **5.13.2** Keep third-party output from showing host paths: `-vv` turns on DEBUG for every library, and Python warnings print source paths at any level. (1h) Done when: a test shows no library path at any verbosity.
- [ ] **5.13.3** Check `Ctrl+C` by hand in PowerShell at the chat prompt and the delete prompt; Windows may raise `EOFError` first and exit 0. (0.5h) Done when: both exit 130, or the behaviour is fixed.
- [ ] **5.13.4** Restore logging handlers and levels after each test in `tests/test_cli.py`. (0.5h) Done when: no test leaves the root logger changed.
- [ ] **5.13.5** Tidy up: import `MAX_MEMORY_CHARS` instead of repeating 500, name the exit code for unexpected errors, remove the unused logger, close the LLM HTTP client. (1h) Done when: all four gates pass.

---

## Planning Answers (2026-12-24)

- **Goal**: learning how memory works. **Users**: the learner only, with made-up data; no reviewer.
- **Out of scope**: web or GUI, voice, multiple users, sync, quizzes, study-plan generation, editing or restoring a fact, a memory on/off comparison.
- **Added**: export, wipe-all, real exam dates with today's date, a cap on old turns.
- **Constraints**: no deadline, about 10 hours a week, zero API spend (Gemini free tier), Windows only, offline tests with online chat, no known blockers.
- **Reuse**: copy the LLM client from project 04; write the memory parts fresh.
- **Success**: 8 of 10 recall questions, and every cross-session scenario passing 3 of 3 live runs.
- **Main risk**: stale facts.
- **If time runs short**: cut nice-to-have first, then should-have. A working cross-session demo comes before the recall measurement, export, wipe-all and extra logging tests.
- **Effort sizes**: S up to 3h, M over 3h and up to 8h, L over 8h.

## Added Task Dependencies

- `1.5` comes before `2.6`, `5.7` and `5.8`.
- Dated facts: `2.6 -> 3.5 -> 5.9 -> 5.10 -> 5.12`, and `2.6 -> 4.6 -> 5.9`.
- `2.7`, `2.8`, `3.6`, `4.7` and `5.11` block nothing.

## Proposed Changes to Existing Items

- **P1, subtask 5.3.2.** **Applied (2026-12-24):** "Done when" now says "in any model call of a new session", because the old value stays in the same session's chat history.
- **P2, Assumptions.** **Not applied** (user declined). Now: each sprint is about one to two weeks. Proposed: about three to five weeks, at 10 hours a week.

## Dependency Overview

Critical path: `1.1 -> 1.2 -> 2.1 -> 2.2 -> 3.2 -> 3.4 -> 5.2 -> 5.3 -> 5.4 -> 5.5 -> 5.6`.

Parallel branches:
- `1.3` and `1.4` run beside `1.2`. `1.3` must finish before 2.1, 3.1 and 4.1; `1.4` before 2.4, 3.2, 3.3 and 4.5.
- `2.3` (never-store filter) runs beside 2.1 and 2.2 and joins at 3.2.
- `2.4` (profile) and `2.5` (recall check) follow 2.2; 2.4 joins at 5.2.
- `3.1` (registry) runs beside Sprint 2.
- `4.1` (LLM client) runs beside Sprints 2 and 3; `4.2` to `4.5` need only 3.1 and fakes, and join the real tools at 5.2.
- `5.1` (system prompt) can start once 4.2 exists.

Ordering rules: foundation before anything that imports it; the store and filter before the tools; the registry before the loop; live runs (5.5) only after everything passes offline.

---

## Open Questions

1. **Study buddy or journaling?** **Resolved:** study buddy. See `context/project-overview.md`.
2. **How are memories written and read?** **Resolved:** the agent calls `save_memory`; a startup profile plus `search_memory` recall them.
3. **Where are memories stored?** **Resolved:** SQLite with local `fastembed` embeddings.
4. **How do forgetting and deletion work?** **Resolved:** newer facts supersede older ones; only the user deletes, from the CLI.
5. **What may never be stored?** **Resolved:** secrets and sensitive personal details. The exact patterns the code checks are decided in subtask 2.3.1.
6. **Which LLM provider?** **Resolved:** Google Gemini. The model name is confirmed in subtask 4.1.1.
7. **What is worth remembering?** **Resolved (2026-12-24):** durable study facts in five categories.
8. **Which facts go in the profile?** **Resolved (2026-12-24):** by category, newest first. The order among all five categories in subtask 2.4.1 is inferred.
9. **Where does the profile go?** **Resolved (2026-12-24):** a labelled block in the first user message.
10. **How are duplicates and contradictions detected?** **Resolved (2026-12-24):** the model searches first and passes `replaces_id`. Revisited in subtask 5.5.4.
11. **Own git repository or the series repository?** Not decided. Decided in subtask 1.1.6.
12. **One spec per task under `context/specs/`?** Assumed yes, as in projects 03 and 04 (inferred).
13. **Calendar, team and CI?** Solo learning project; estimates are planning guides and CI is out of scope unless asked (inferred).
