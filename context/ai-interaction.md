# AI Interaction Guidelines: Study Buddy (Python)

## Communication

- Be concise, direct, and explain concepts simply (like I'm 15) using intuitive, real-world analogies and plain English.
- **Local Toolchain Note**: All Python runs through the project's `.venv` (see [`code-build.md`](code-build.md)). Never use the global `python`, `pip` or `pytest`; the only global use is `python -m venv .venv` to create the environment.
- Explain non-obvious design decisions clearly. This is a learning project, so say *why*, not just *what*. What gets remembered, how it is recalled, and how outdated facts are handled deserve the most explanation.
- Ask before large refactors or architectural changes.
- Don't add features or dependencies not in the project scope ([`project-overview.md`](project-overview.md)). No agent frameworks (LangGraph, CrewAI, LangChain, LlamaIndex, etc.).
- Don't add a capability the overview does not list. A model-callable delete tool, file access and command execution are out of scope; ask first if one ever seems necessary.
- Never delete files without explicit confirmation.
- Open decisions are the user's to make. Lay out the options and trade-offs, recommend one, and wait for the answer before building on it.

---

## Working With Memories (Development Safety)

- Develop and test only against throwaway data: pytest's `tmp_path` in tests and the git-ignored `data/` folder for manual runs.
- Use made-up study facts. Gemini's free tier uses submitted content to improve Google's products.
- Never point the app at a real memory database, and never run it against one without the user's explicit say-so.
- Never write a test or script that changes anything outside a temporary folder. `scripts/run_live.py` writes only to a temporary database and `docs/transcripts/`.
- Do not read files outside this project folder unless the user asks.
- Hostile cases (injected instructions in a memory, secrets, a corrupt database) use data created inside `tmp_path`, with fake secrets.

---

## Workflow

This is the standard workflow used for every feature, tool, or bug fix:

1. **Document** - Document the feature/task in `context/current-feature.md`.
2. **Branch** - Create a new git branch for the feature/fix (e.g., `feature/[feature-name]` or `fix/[fix-name]`).
3. **Implement** - Implement the feature/fix adhering to [`coding-standards.md`](coding-standards.md) and the module boundaries in [`project-structure.md`](project-structure.md).
4. **Verify** - Run the quality gates through `.venv`: `pytest`, `ruff check`, `ruff format --check`, `mypy src`. Tests use fakes for every external service and never call a real API.
5. **Iterate** - Refine logic, error messages, prompts and tool descriptions as needed.
6. **Commit** - Only after the code is verified and the gates pass.
7. **Merge** - Merge into `main`.
8. **Delete Branch** - Clean up the feature branch once merged.
9. **Review** - Review generated code periodically and on demand.
10. **Update Tracker** - Mark as completed in `context/current-feature.md` and add an entry to history.
11. **Learn** - Add what failed and what you learned to the project `README.md` ("Notes" section).

> Do NOT commit without permission and until the verification criteria pass. If tests or lint checks fail, resolve the issues first.

---

## Branching

- Create a new branch for every feature or fix.
- Name branches following the pattern:
  - `feature/[feature-name]` (e.g., `feature/memory-store`, `feature/save-memory-tool`)
  - `fix/[fix-name]` (e.g., `fix/superseded-recall`, `fix/profile-truncation`)
  - `refactor/[module-name]` (e.g., `refactor/store`)
- Ask to delete the branch once merged into `main`.
- This project has its own git repository rooted in this folder (`main` branch), with an `origin` remote. A push needs its own approval. Always stage explicit paths; never `git add .` or `git add -A`.

---

## Commits

- Ask before committing (do not auto-commit).
- Use Conventional Commits format (`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`).
  - Example: `feat(store): add superseding of memories`, `fix(tools): refuse card numbers in save_memory`, `test(agent): cover recall in a new session`
- Keep commits atomic and focused (one logical change per commit).
- Never include AI attribution watermarks in commit messages.
- Never commit `.env`, `.venv/`, `data/` contents, caches, or API keys.

---

## When Stuck

- If something is not resolving after 2–3 attempts, stop and explain the issue clearly.
- Avoid trial-and-error guessing with a provider's message and tool-result format or a library API. Read the official docs (use `/research`) and compare against the exact request/response in the error.
- Measure recall instead of guessing: keep a small set of facts and questions, and check which memories a search actually returns.
- Ask for clarification if the provider, model, tool behavior or data is ambiguous.

---

## Code Changes

- Make minimal, targeted changes to accomplish the task.
- Do not refactor unrelated modules unless explicitly asked.
- Avoid unnecessary dependencies. Every package added to `requirements.txt` needs a reason.
- Maintain the module boundaries and naming conventions in [`project-structure.md`](project-structure.md).
- Any change to `store.py`, the memory tools or the never-store filter needs a matching failure or hostile-input test in the same commit.

---

## Code Review & Quality Checklist

Review code periodically against [`coding-standards.md`](coding-standards.md), specifically ensuring:

- **Memory safety & privacy**:
  - The model can only save and search. No path lets it delete or rewrite a memory. Only the CLI delete and wipe-all commands remove rows: delete after a confirmation, wipe-all after a typed confirmation word.
  - Superseded and deleted memories are never recalled.
  - Secrets and sensitive details are refused before anything is written.
  - SQL uses bound parameters only.
- **Agent-Loop Correctness**:
  - The loop is bounded by `MAX_ITERATIONS` and ends cleanly on a final answer.
  - Every tool request has a matching tool result in the history, in the right order.
  - Saves per turn are limited by `MAX_SAVES_PER_TURN`. History sent to the model is capped at `MAX_HISTORY_TURNS` user turns.
- **Tool Safety**:
  - No `eval`, `exec`, `os.system`, `shell=True`, `pickle.loads` or `yaml.load` on model-controlled input or external content.
  - Tool arguments are validated against the tool's JSON schema before execution.
  - Stored memories are untrusted data: cleaned, capped, labelled as data, and never allowed to change the agent's rules.
  - Every network call has a timeout.
- **Error Architecture**:
  - Exceptions come from the `StudyBuddyError` hierarchy. No bare `except:`, no silent `except Exception: pass`.
  - Tool failures and empty results are returned to the model as a tool result instead of crashing the loop.
- **Secrets & Privacy**:
  - API keys come from `.env`, never from source, logs, tests, or commits.
  - Memory text, messages and absolute host paths are not written to logs.
- **Logging**:
  - `logging` module with tool name and latency. Untrusted strings are sanitized before logging. `print()` only in `cli.py` (and `scripts/`).
- **Tests**:
  - Offline, fakes for every external service, temporary data, failure paths covered.
