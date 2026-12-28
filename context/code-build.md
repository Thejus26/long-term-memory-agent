# Python Environment & Verification Plan (`.venv`)

- **Document**: `context/code-build.md`
- **Component**: Environment, Dependencies, Testing Harness & Quality Gates
- **Target Stack**: Python 3.10+, `.venv` virtual environment, pytest, ruff, mypy
- **Status**: The environment, tooling, app modules, scripts, and tests are in place. `--export-memories` and `--wipe-memories` are still planned.
- **Enforced by**: `.claude/rules/build.md` and the `guard-python-env.py` hook (mirrored in `.agents/`)

---

## 1. Overview & Philosophy

This project has no compile step. "Building" means creating a clean, reproducible Python environment and running the quality gates against it. The memory database is created on first run.

1. **Project-local environment**: every Python command runs through `.venv`. Nothing is installed globally.
2. **Pinned dependencies**: `requirements.txt` (runtime) and `requirements-dev.txt` (test and lint tools) pin exact versions. Add a package only when the current feature needs it.
3. **Offline, deterministic tests**: the suite uses fakes for every external service and temporary folders (pytest `tmp_path`). It costs nothing, needs no API key, never touches the network or real data, and gives the same result every run.
4. **Safe by construction**: tests and live-run scripts build their own databases in temporary folders; only a manual app run touches `data/`.
5. **Secrets stay out of the repo**: keys live in `.env`; only `.env.example` is committed.
6. **Live runs are opt-in**: real external services are only used by `python -m study_buddy`, `scripts/run_live.py` and tests marked `live`.

```mermaid
flowchart TD
    Sys["System Python 3.10+<br/>(used once)"] -->|python -m venv .venv| Venv[".venv/"]
    Req["requirements.txt<br/>requirements-dev.txt"] -->|pip install -r| Venv
    Venv --> Tests["pytest -q<br/>(fakes + tmp_path, offline)"]
    Venv --> Lint["ruff check . / ruff format --check ."]
    Venv --> Types["mypy src"]
    Venv --> Run["python -m study_buddy<br/>(real services, needs .env)"]
    Env[".env<br/>(API keys, settings, git-ignored)"] --> Run
    Run <--> DB["data/memory.db<br/>(git-ignored)"]
```

---

## 2. One-Time Setup (PowerShell, from the project root)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e .     # makes `python -m study_buddy` work from src/
if (-not (Test-Path .env)) { Copy-Item .env.example .env }   # never overwrites; then add your real API key
New-Item -ItemType Directory -Force data   # throwaway data for manual runs
```

| File | Contents |
|---|---|
| `requirements.txt` | `httpx`, `jsonschema`, `python-dotenv`, `fastembed`, `numpy` (pin exact versions when each package is first added) |
| `requirements-dev.txt` | `pytest`, `ruff`, `mypy`, `types-jsonschema` (plus stubs for any untyped runtime package) |
| `.env.example` | Required: `LLM_API_KEY`, `LLM_BASE_URL` (`https://generativelanguage.googleapis.com/v1beta/openai`), `MODEL_NAME` (`gemini-3.5-flash-lite`). Optional, commented: `EMBEDDING_MODEL`, `MEMORY_DB` (`data/memory.db`), `MAX_ITERATIONS`, `TOP_K`, `MAX_PROFILE_FACTS`, `MAX_PROFILE_FACTS_PER_CATEGORY` (`2`), `MAX_HISTORY_TURNS`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES` |
| `.gitignore` | `.venv/`, `.env`, `.env.*` (`!.env.example`), `data/`, `build/`, `dist/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `graphify-out/`, `*.egg-info/`, `.agents/`, `.claude/` |

The first use of the embedding model downloads it once. Offline tests need no key, no model and no data folder.

---

## 3. Daily Commands

| Action | Command |
|---|---|
| **Run tests** | `.\.venv\Scripts\python.exe -m pytest -q` |
| **Run one test** | `.\.venv\Scripts\python.exe -m pytest -q tests\test_<module>.py -k <keyword>` |
| **Lint** | `.\.venv\Scripts\python.exe -m ruff check .` |
| **Auto-fix lint** | `.\.venv\Scripts\python.exe -m ruff check . --fix` |
| **Format** | `.\.venv\Scripts\python.exe -m ruff format .` |
| **Format check** | `.\.venv\Scripts\python.exe -m ruff format --check .` |
| **Type check** | `.\.venv\Scripts\python.exe -m mypy src` |
| **Run the app (interactive)** | `.\.venv\Scripts\python.exe -m study_buddy` |
| **Run one request** | `.\.venv\Scripts\python.exe -m study_buddy "<request>"` (`-v` INFO, `-vv` DEBUG) |
| **List memories** | `.\.venv\Scripts\python.exe -m study_buddy --list-memories` |
| **Export memories** (planned, JSON without embeddings) | `.\.venv\Scripts\python.exe -m study_buddy --export-memories` |
| **Delete a memory** (asks first) | `.\.venv\Scripts\python.exe -m study_buddy --delete-memory <id>` |
| **Wipe all memories** (planned, typed confirmation) | `.\.venv\Scripts\python.exe -m study_buddy --wipe-memories` |
| **Saved live runs** (opt-in) | `.\.venv\Scripts\python.exe scripts\run_live.py` |
| **Live tests** (opt-in: LLM smoke and recall check) | `.\.venv\Scripts\python.exe -m pytest -q -m live` |
| **Add a dependency** | install it with `.\.venv\Scripts\python.exe -m pip install <pkg>`, then pin it in the right requirements file |

Never call the global `python`, `pip`, `pytest`, `ruff`, or `mypy`. The hook denies it.

CLI exit codes: `0` ok, `1` LLM or unexpected error, `2` usage error or unknown memory ID, `3` config error, `4` max steps reached, `5` memory store or embedding error, `130` interrupted (`Ctrl+C`).

---

## 4. Quality Gates

A feature is ready to commit only when all four pass:

1. **Tests**: `pytest -q` is green. New logic has tests for the happy path and the failure paths listed in [`coding-standards.md`](coding-standards.md) section 9. Features that touch memory also test hostile input, superseding, deletion and recall in a fresh session.
2. **Lint**: `ruff check .` reports nothing.
3. **Format**: `ruff format --check .` reports nothing.
4. **Types**: `mypy src` reports nothing.

Two further checks are done by hand, before a feature that touches the loop, the tools or the memory store is called done:

- **Scenario review**: run the scenarios in `docs/scenarios.md` live (opt-in) against a temporary database, read what was saved and recalled, and save transcripts in `docs/transcripts/`.
- **Notes**: add what failed and what you learned to `README.md` (a project deliverable).

The `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=64"]
build-backend = "setuptools.build_meta"

[project]
name = "study-buddy"
version = "0.1.0"
requires-python = ">=3.10"

[tool.setuptools.packages.find]
where = ["src"]

[tool.ruff]
line-length = 100
target-version = "py310"
# Hook scripts are stdlib-only guard tooling, not part of the package.
extend-exclude = [".claude", ".agents"]

[tool.ruff.format]
# ruff also formats Python code blocks inside Markdown; keep the spec docs as written.
exclude = ["*.md"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "S", "T20"]   # T20 flags print(); S flags eval/exec/shell=True

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "S105", "S106"]       # assert, and fake keys in tests
"src/study_buddy/cli.py" = ["T201"]         # only cli.py may print
"scripts/**" = ["T201"]                     # helper scripts may print

[tool.mypy]
python_version = "3.10"
strict = true

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = "-m 'not live' --strict-markers"
markers = [
    "live: marks tests that call a real LLM or network (deselected by default)",
]
```

Add further `tests/**` ignores only when a test genuinely needs them, and keep each ignore as narrow as possible. If a runtime package ships without type hints, add a narrow `[[tool.mypy.overrides]]` for that module instead of loosening `strict`.

---

## 5. Continuous Integration (optional, later)

CI is not needed for a solo learning project. If you add it, use GitHub Actions with a manual `workflow_dispatch` trigger first, then run the same four gates:

```yaml
- uses: actions/setup-python@v5
  with: { python-version: "3.10" }
- run: pip install -r requirements.txt -r requirements-dev.txt
- run: pytest -q && ruff check . && ruff format --check . && mypy src
```

Never put real API keys in CI for the default test run; the suite is offline, and `live` tests stay skipped. CI runners are usually Linux, so tests must not depend on Windows-only behavior.

---

## 6. Docker

Not used in this project: the agent runs no generated code, so there is nothing to sandbox. Docker first appears in project 06 (coding agent).
