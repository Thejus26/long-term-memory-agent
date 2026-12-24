# 17. Default Registry

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.4 (subtasks 3.4.1 to 3.4.2)
- **Branch**: `feature/default-registry`
- **Estimate**: 1.5 h
- **Status**: Not started

## 1. Overview

This task adds `build_default_registry` to `tools/__init__.py`: the one place that decides which tools the model gets.

Business value: least privilege. The model can save and search, and nothing else.

Relation to the roadmap: fourth task of Sprint 3. It needs specs 15 and 16. The CLI (roadmap task 5.2) and end-to-end tests (5.3) use it.

## 2. Goals and Non-Goals

**Goals**
- Exactly `save_memory` and `search_memory` are registered.
- A test fails if another tool appears.

**Non-goals**
- A delete, export or wipe tool. These are CLI commands.
- Choosing tools at runtime.
- Changing either tool.

## 3. Functional Requirements

**Factory (subtask 3.4.1)**

1. `build_default_registry(settings, store)` returns a `ToolRegistry` with `save_memory` then `search_memory`.
2. Limits come from `Settings` and `config.py`.
3. Each call returns a new registry with its own save counter (inferred).
4. Both schemas pass the registry's checks.

**Least privilege (subtask 3.4.2)**

5. `tests/test_default_registry.py` asserts the set of names equals those two, that both schemas are valid and that two registries do not share a counter.

## 4. Non-Functional Requirements

- **Least privilege**: the test compares for equality, so an added tool fails it.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Wire the app**
- Given settings and a store
- When the factory runs
- Then both tools are ready.

**US-2: Catch an extra tool**
- Given someone registers a third tool in the factory
- When tests run
- Then the least-privilege test fails.

## 6. Dependencies

- Spec 15 and spec 16: the two tool factories.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

No new types. Files: `src/study_buddy/tools/__init__.py`, `tests/test_default_registry.py`.

## 8. Interface Contracts

```python
def build_default_registry(settings: Settings, store: MemoryStore) -> ToolRegistry: ...
```

## 9. Edge Cases and Error Handling

- **Bad limits**: refused earlier by `load_settings`.
- **Import cycle**: `profile.py` imports `tools._text`, which runs this module. `store.py` must not import from `tools`. If a cycle appears, move the helper as spec 04 describes.

## 10. Open Questions and Assumptions

- **Assumption**: the factory takes `Settings`, which `project-structure.md` allows by letting this module import `config`.
- **Assumption**: the test module name.

## 11. Milestones

1. **M1** (0.5 h): the factory (3.4.1).
2. **M2** (0.5 h): schema and wiring checks (3.4.1).
3. **M3** (0.5 h): least-privilege test (3.4.2).
