# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->

- `llm-client` (2026-12-28): pinned `httpx==0.29.0` in `requirements.txt`; added `MAX_LLM_RESPONSE_BYTES` (5 MiB) in `src/study_buddy/config.py`; added `LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, and `_GeminiLLMClient` in `src/study_buddy/llm.py` (trailing-slash stripping, `Accept-Encoding: identity`, `follow_redirects=False`, thought signature replay, surrogate replacement, strict reply parsing, duplicate/oversized ID rejection, invalid/`NaN`/huge/deep argument JSON kept raw, bounded streaming read, capped backoff/`Retry-After` retries, unchained errors); added `tests/test_llm.py` (17 tests), `docs/llm-provider.md`, and proxy note in `README.md`; ruff/format/mypy clean. Spec: `context/specs/20-llm-client.md`.
- `replacement-notice` (2026-12-28): updated `src/study_buddy/tools/save_memory.py` so a save with `replaces_id` replies `Saved memory {new_id} ({category}). Memory {old_id} is now outdated: do not use its value.` without echoing either memory's text; updated 3 exact-reply asserts in `tests/test_save_memory.py` (44 passed), ruff/format/mypy clean. Spec: `context/specs/19-replacement-notice.md`.
- `dates-in-memory-tools` (2026-12-28): added `event_date` (`YYYY-MM-DD`, required for `exam_date`) validation and moved-date refusal/supersede handling in `src/study_buddy/tools/save_memory.py`; formatted dated lines in `src/study_buddy/tools/search_memory.py` as `[id] category YYYY-MM-DD (saved YYYY-MM-DD): text`; updated and added tests in `tests/test_save_memory.py` and `tests/test_search_memory.py`; 458 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/18-dates-in-the-memory-tools.md`.
- `default-registry` (2026-12-28): added `build_default_registry(settings, store) -> ToolRegistry` in `src/study_buddy/tools/__init__.py` (registers `save_memory` then `search_memory` with `settings.max_memory_chars`, `settings.max_saves_per_turn`, and `settings.top_k`, and nothing else; returns a new registry with an independent save counter on each call); added `tests/test_default_registry.py` (4 tests); 442 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/17-default-registry.md`.
- `search-memory-tool` (2026-12-28): added `make_search_memory(store, top_k, max_chars) -> ToolFunction` in `src/study_buddy/tools/search_memory.py` (strict JSON Schema with `additionalProperties: false`, clean-and-slice query capping without truncation marker, blank-query `InvalidArgumentsError`, `No matching memories.` when empty, single-line cleaned results with local saved date, fixed `ToolExecutionError` on `MemoryStoreError`/`EmbeddingError` with no cause text); added `tests/test_search_memory.py` (13 tests); 434 passed (2 deselected), ruff/format/mypy clean. Spec: `context/specs/16-search-memory-tool.md`.
