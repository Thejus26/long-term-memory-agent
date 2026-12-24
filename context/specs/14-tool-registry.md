# 14. Tool Registry

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.1 (subtasks 3.1.1 to 3.1.5)
- **Branch**: `feature/tool-registry`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

This task builds `tools/registry.py`: the list of tools the model may call, with argument checking and uniform failures.

Business value: the model's arguments are untrusted. Nothing runs until they match the tool's schema.

Relation to the roadmap: first task of Sprint 3. It needs specs 02 and 03. Both memory tools (specs 15, 16), the default registry (17) and the agent (roadmap task 4.2) use it.

## 2. Goals and Non-Goals

**Goals**
- Tools are registered by name with a schema and a handler.
- Every failure arrives as a `ToolError`.
- Per-message limits can be reset without the agent knowing about any tool.

**Non-goals**
- Any specific tool.
- Turning errors into observations (roadmap task 4.3).
- Truncating observations (roadmap task 4.4) and logging (4.5).
- Running tools in parallel.

## 3. Functional Requirements

**Registration (subtask 3.1.1)**

1. `ToolFunction` holds a `ToolSchema`, a handler returning `str` and an optional per-turn reset callback.
2. `ToolRegistry.register` refuses a name already registered.
3. It refuses a parameter schema that is not valid JSON Schema, or that does not set `additionalProperties` to false (inferred).
4. `schemas()` returns the registered `ToolSchema` objects in registration order.

**Validation (subtask 3.1.2)**

5. `execute` validates arguments with `jsonschema.Draft202012Validator` before the handler runs.
6. Arguments that are a raw string (invalid JSON) or not an object raise `InvalidArgumentsError`.
7. The error message names the field and the rule broken. It never repeats a value, because a value may be a secret.

**Execution (subtask 3.1.3)**

8. An unknown name raises `UnknownToolError`.
9. A `ToolError` from a handler passes through unchanged.
10. Any other `Exception` from a handler becomes `ToolExecutionError` with a fixed message and the cause chained. `KeyboardInterrupt` and `SystemExit` are not caught.

**Per-turn reset (subtask 3.1.4)**

11. `start_turn()` calls every registered reset callback.
12. `project-structure.md` describes it.

**Tests (subtask 3.1.5)**

13. `tests/test_registry.py` covers: duplicate name, bad schema, unknown tool, missing, wrong-type and extra fields, a raw string, a list, a handler raising each kind of error, the reset, and a secret-like value absent from the message.

## 4. Non-Functional Requirements

- **Safety**: no `eval`, `exec` or dynamic import. A name is only looked up in the dictionary.
- **Least privilege**: the registry holds only what was registered.
- **Privacy**: messages hold no argument values or host paths.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Run a valid call**
- Given a registered tool
- When it is called with valid arguments
- Then its result text is returned.

**US-2: Refuse bad arguments**
- Given a missing required field
- When the tool is called
- Then `InvalidArgumentsError` is raised and the handler never runs.

**US-3: Contain a crash**
- Given a handler with a bug
- When it runs
- Then `ToolExecutionError` is raised with a safe message.

## 6. Dependencies

- Spec 02: the error classes. Spec 03: `ToolSchema`.
- Libraries: `jsonschema`.
- External: none.

## 7. Data Model and Key Entities

`ToolFunction` and `ToolRegistry`. Files: `src/study_buddy/tools/registry.py`, `tests/test_registry.py`, and a change to `context/project-structure.md`.

## 8. Interface Contracts

```python
@dataclass(frozen=True)
class ToolFunction:
    schema: ToolSchema
    handler: Callable[..., str]
    on_new_turn: Callable[[], None] | None = None


class ToolRegistry:
    def register(self, tool: ToolFunction) -> None: ...
    def schemas(self) -> list[ToolSchema]: ...
    def execute(self, name: str, arguments: dict[str, Any] | str) -> str: ...
    def start_turn(self) -> None: ...
```

`execute` raises `UnknownToolError`, `InvalidArgumentsError` or `ToolExecutionError`. Validated arguments are passed to the handler as keyword arguments (inferred).

## 9. Edge Cases and Error Handling

- **Very long unknown tool name**: shortened in the message.
- **A boolean where an integer is expected**: rejected by the validator.
- **Duplicate registration**: raises `ValueError`, a programming error rather than a tool failure (inferred).
- **A reset callback that raises**: it propagates, because it is a bug.

## 10. Open Questions and Assumptions

- **Assumption**: the names `on_new_turn` and `start_turn`.
- **Assumption**: handlers return text only.

## 11. Milestones

1. **M1** (1.5 h): registration (3.1.1).
2. **M2** (2 h): validation (3.1.2).
3. **M3** (2 h): execution and errors (3.1.3).
4. **M4** (1 h): per-turn reset (3.1.4).
5. **M5** (1 h): tests (3.1.5).
