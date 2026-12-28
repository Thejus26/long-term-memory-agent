# Project Structure & Repository Layout: Study Buddy

- **Document**: `context/project-structure.md`
- **Component**: Architecture, Repository Layout & Module Organization
- **Reference Documents**: [`project-overview.md`](project-overview.md), [`coding-standards.md`](coding-standards.md), [`code-build.md`](code-build.md), [`ai-interaction.md`](ai-interaction.md)
- **Target Architecture**: Small Python 3.10+ package with a hand-written tool-calling loop (no framework), reusing the core loop from project 01, plus a persistent memory store
- **Status**: Proposed layout. The environment, tooling and package skeleton exist; app modules do not yet. Their names are provisional until the code exists. Update this file whenever a module is added, moved, or removed.

---

## 1. Overview & Architectural Principles

The CLI opens the memory database, loads a small profile, and starts the agent. The agent talks to the LLM and runs `save_memory` or `search_memory` when asked, until it has a final answer. All database access lives in `store.py`, so the rules about what can be written, recalled and deleted have one home.

The package is named `study_buddy`.

Principles:
1. **One job per module**: the loop, the LLM client, the embedder, the store, the tools and the CLI do not mix.
2. **Dependencies point one way**: `cli -> agent -> llm / tools -> store / embeddings -> config / errors`. Lower layers never import higher ones.
3. **One gate to memory**: only `store.py` touches SQLite, and only `cli.py` calls its delete and wipe methods (delete after a confirmation, wipe after a typed confirmation word).
4. **Least privilege**: the tools are `save_memory` and `search_memory`. No other capability exists, so the model cannot ask for one.
5. **External services are replaceable**: the loop talks to small protocols, so tests can pass in scripted fakes.
6. **External content is untrusted**: memories are cleaned and capped, labelled as data, and never change the agent's rules.

```
                    cli.py
                      |
                   agent.py  ---- profile.py
                   /      \             |
              llm.py     tools/         |
                           |            |
                  privacy.py  store.py  embeddings.py
                      \          |          /
                        config.py, errors.py, models.py
```

---

## 2. Repository Layout

```
05-long-term-memory-agent/
├── .claude/                  # Claude Code config: settings, hooks, rules, skills, agents (git-ignored)
├── .agents/                  # Same configuration for the other agent runtime (git-ignored)
├── context/                  # Project documentation (this folder)
│   ├── project-overview.md
│   ├── project-structure.md
│   ├── coding-standards.md
│   ├── code-build.md
│   ├── ai-interaction.md
│   ├── current-feature.md    # the feature being built (managed by /feature)
│   ├── feature-history.md    # archive of completed features
│   ├── research/             # (planned) research prompts for /research
│   └── specs/                # spec-roadmap.md (task list) + feature specs
├── docs/                     # (planned) write-ups and saved live runs
│   ├── llm-provider.md
│   ├── scenarios.md
│   └── transcripts/
├── scripts/                  # (planned) run_live.py (may print)
├── data/                     # memory database for manual runs (git-ignored)
├── src/
│   └── study_buddy/          # only __init__.py exists; the other modules are (planned)
│       ├── __init__.py
│       ├── __main__.py       # `python -m study_buddy` -> cli.main()
│       ├── cli.py            # entry point; memory list/export/delete/wipe; only module that prints or prompts
│       ├── agent.py          # SYSTEM_PROMPT + Agent tool-calling loop
│       ├── profile.py        # builds the startup profile block from stored memories
│       ├── llm.py            # LLMClient protocol, Gemini (OpenAI-compatible) client, build_llm_client
│       ├── embeddings.py     # EmbeddingClient protocol + fastembed embedder
│       ├── store.py          # MemoryStore: SQLite schema, save, supersede, search, list, delete, wipe
│       ├── privacy.py        # never-store filter
│       ├── logtext.py        # log-safe text sanitization
│       ├── config.py         # env loading, Settings, defaults and limits
│       ├── errors.py         # StudyBuddyError hierarchy
│       ├── models.py         # shared data types: Memory, Message, ToolRequest, ToolResult, ToolSchema, LLMResponse
│       └── tools/
│           ├── __init__.py   # build_default_registry(...) -> ToolRegistry
│           ├── registry.py   # ToolRegistry, ToolFunction, jsonschema validation
│           ├── _text.py      # clean_text: strip control/invisible chars, collapse whitespace, cap length
│           ├── save_memory.py
│           └── search_memory.py
├── tests/
│   ├── __init__.py
│   ├── test_package.py       # package imports and has a docstring
│   ├── conftest.py           # (planned) shared tmp_path fixtures with a sample memory database
│   ├── fakes.py              # (planned) FakeLLM, FakeEmbedder, run_scripted, assert_history_valid
│   ├── helpers.py            # (planned)
│   └── test_<module>.py      # (planned) one per source module, plus test_live_llm.py (live, deselected by default)
├── README.md                 # setup, usage, how it works, known limits, lessons learned
├── pyproject.toml            # setuptools, ruff, strict mypy, pytest settings
├── requirements.txt          # pinned runtime dependencies
├── requirements-dev.txt      # pinned pytest, ruff, mypy, stubs
├── .env.example              # placeholders
├── .env                      # real keys (git-ignored)
└── .gitignore
```

Items marked "(planned)" and the module list are a starting point. Add a module only when a feature needs it.

---

## 3. Module Responsibilities

| Module | Responsibility | May import | Must not import |
|---|---|---|---|
| `cli.py` | Parse CLI args, configure logging on `stderr`, wire settings, store, registry, LLM client and agent; pass today's date into the agent; run single or interactive mode; list, export (`--export-memories`, JSON without embeddings), delete (`--delete-memory`), and wipe (`--wipe-memories`) memories (delete after a confirmation, wipe after a typed confirmation word); map errors to exit codes | `agent`, `llm`, `embeddings`, `store`, `profile`, `tools` (`build_default_registry`), `config`, `errors` | individual tool modules |
| `agent.py` | Keep immutable message `history` (trimmed to `MAX_HISTORY_TURNS` user turns when sent to the model), expose `SYSTEM_PROMPT`, accept today's date and end the system text with it, call the LLM, dispatch tool requests sequentially, enforce `max_iterations`, stop on a final answer, catch `ToolError` and truncate observations, log one line per step/call | `llm` (`LLMClient`), `logtext`, `models`, `tools.registry`, `errors` | `cli`, `config`, `store`, individual tool modules |
| `profile.py` | Select up to `MAX_PROFILE_FACTS` active memories (capped per category first) and format them as a labelled data block | `store`, `models`, `tools._text` | `agent`, `llm`, `cli` |
| `llm.py` | `LLMClient` protocol, the concrete client and `build_llm_client`: build requests, replay thought signatures, enforce timeout and 5 MB response cap, bounded retries, secret-safe error mapping | `httpx`, `models`, `config`, `errors` | `agent`, `tools`, `store` |
| `embeddings.py` | `EmbeddingClient` protocol and the local `fastembed` implementation | `fastembed`, `numpy`, `config`, `errors` | `agent`, `llm`, `tools`, `store` |
| `store.py` | `MemoryStore`: schema (including optional `event_date` for `exam_date`), parameterized queries, transactions, supersede, similarity search over active rows, delete with history, wipe all | `sqlite3`, `numpy`, `embeddings` (protocol), `models`, `errors` | `agent`, `llm`, `tools`, `cli` |
| `privacy.py` | Detect recognizable secrets and sensitive patterns | stdlib | everything else in the package |
| `logtext.py` | `safe_log_text`: sanitize untrusted strings for single-line, bounded logging | stdlib | `agent`, `llm`, `tools`, `cli` |
| `models.py` | Shared data types | stdlib | everything else in the package |
| `tools/registry.py` | `ToolRegistry` and `ToolFunction`: store schemas/handlers, look up by name, validate arguments with `jsonschema.Draft202012Validator`, convert failures to `ToolError` subclasses, and run `on_new_turn` callbacks via `start_turn()` for per-turn reset | `jsonschema`, `logtext`, `models`, `errors` | `agent`, `llm`, individual tool modules |
| `tools/__init__.py` | `build_default_registry(...) -> ToolRegistry` (registers only `save_memory`, `search_memory`) | `tools.registry`, the tool modules, `config` | `agent`, `llm` |
| `tools/_text.py` | `clean_text`: drop control and invisible characters, collapse whitespace, cap length with a truncation marker | stdlib | everything else in the package |
| `tools/save_memory.py` | Schema and handler: clean, filter, save or supersede, enforce the per-turn limit | `store`, `privacy`, `tools._text`, `models`, `errors` | `agent`, `llm`, `cli` |
| `tools/search_memory.py` | Schema and handler: search active memories and format results | `store`, `tools._text`, `models`, `errors` | `agent`, `llm`, `cli` |
| `config.py` | Load `.env` via `dotenv_values`, expose immutable `Settings` (API key with `repr=False`) and defaults (`MAX_ITERATIONS`, `TOP_K`, `MAX_OBSERVATION_CHARS`, `MAX_MEMORY_CHARS`, `MAX_PROFILE_FACTS`, `MAX_PROFILE_FACTS_PER_CATEGORY`, `MAX_SAVES_PER_TURN`, `MAX_HISTORY_TURNS`, timeout `30.0` s, retries `2`) | stdlib, `python-dotenv`, `errors` | everything else in the package |
| `errors.py` | Exception hierarchy (see `coding-standards.md` section 5) | nothing | everything else in the package |

---

## 4. Data Flow

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli.py
    participant Agent as agent.py
    participant LLM as llm.py (Gemini)
    participant Reg as tools/registry.py
    participant Store as store.py

    CLI->>Store: load profile facts
    Store-->>CLI: up to MAX_PROFILE_FACTS
    CLI->>Agent: start session with profile block
    User->>Agent: message
    loop until final answer or MAX_ITERATIONS
        Agent->>LLM: history + tool schemas
        LLM-->>Agent: answer or tool requests
        opt tool requests
            Agent->>Reg: validate and dispatch
            Reg->>Store: save_memory / search_memory
            Store-->>Reg: saved ID, results, or nothing
            Reg-->>Agent: observation (errors and empty results included)
        end
    end
    Agent-->>User: final answer
```

User control runs outside the loop:

```mermaid
sequenceDiagram
    actor User
    participant CLI as cli.py
    participant Store as store.py

    User->>CLI: --list-memories
    CLI->>Store: list (active and superseded)
    Store-->>User: ID, category, date, text
    User->>CLI: --export-memories
    CLI->>Store: export (without embeddings)
    Store-->>User: JSON on stdout
    User->>CLI: --delete-memory ID
    CLI->>User: confirm?
    User->>CLI: yes
    CLI->>Store: delete the memory and its older versions
    User->>CLI: --wipe-memories
    CLI->>User: type wipe to confirm
    User->>CLI: wipe
    CLI->>Store: wipe all memories
```

---

## 5. File Naming & Placement Rules

- Modules, packages and test files: `snake_case.py`. Classes: `PascalCase`. Functions and variables: `snake_case`. Constants: `UPPER_SNAKE_CASE`.
- Tests mirror source: `src/study_buddy/<path>/<module>.py` is tested by `tests/test_<module>.py`.
- Each tool lives in its own file under `tools/` and exposes its JSON schema next to its function.
- Constants such as model names, limits and timeouts live in `config.py`, never inline. Paths and secrets come from `.env`, never hard-coded.
- Tests build their data with pytest's `tmp_path`. They never touch the real `data/` folder or any of the user's own files.
- New feature specs go in `context/specs/<feature-name>.md`. Research output goes in `docs/` or `context/specs/`.
- Scenarios live in `docs/scenarios.md`; saved runs go in `docs/transcripts/<scenario-slug>.md`.
- Never commit `.env`, `.venv/`, `data/` contents, caches, or `graphify-out/`.

---

## 6. Updating This Document

When a feature adds, moves or removes a module, update sections 2 and 3 in the same commit, and mark it in `context/current-feature.md`.

Settled decisions: study buddy; agent-called tools; SQLite with local embeddings; supersede plus user delete; Google Gemini; five fact categories; profile chosen by category and placed in the first user message; model-driven duplicate detection (see `project-overview.md`).
