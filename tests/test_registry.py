"""Tests for study_buddy.tools.registry."""

from __future__ import annotations

from typing import Any

import pytest

from study_buddy.errors import (
    InvalidArgumentsError,
    ToolError,
    ToolExecutionError,
    UnknownToolError,
)
from study_buddy.logtext import MAX_LOG_CHARS
from study_buddy.models import ToolSchema
from study_buddy.tools.registry import ToolFunction, ToolRegistry


def _make_schema(
    name: str = "echo",
    *,
    properties: dict[str, Any] | None = None,
    required: list[str] | None = None,
    additional_properties: Any = False,
) -> ToolSchema:
    params: dict[str, Any] = {
        "type": "object",
        "properties": properties if properties is not None else {"text": {"type": "string"}},
        "required": required if required is not None else ["text"],
    }
    if additional_properties is not None:
        params["additionalProperties"] = additional_properties
    return ToolSchema(name=name, description="Test tool.", parameters=params)


def test_valid_call_passes_keyword_arguments() -> None:
    registry = ToolRegistry()
    received: dict[str, Any] = {}

    def handler(text: str, count: int = 1) -> str:
        received["text"] = text
        received["count"] = count
        return f"{text}:{count}"

    registry.register(
        ToolFunction(
            schema=_make_schema(
                properties={"text": {"type": "string"}, "count": {"type": "integer"}},
                required=["text"],
            ),
            handler=handler,
        )
    )

    result = registry.execute("echo", {"text": "hello", "count": 3})

    assert result == "hello:3"
    assert received == {"text": "hello", "count": 3}


def test_schemas_preserve_registration_order() -> None:
    registry = ToolRegistry()
    first = _make_schema("gamma")
    second = _make_schema("alpha")
    third = _make_schema("beta")

    for schema in (first, second, third):
        registry.register(ToolFunction(schema=schema, handler=lambda text: text))

    assert registry.schemas() == [first, second, third]


def test_register_rejects_duplicate_name() -> None:
    registry = ToolRegistry()
    registry.register(ToolFunction(schema=_make_schema("dup"), handler=lambda text: text))

    with pytest.raises(ValueError, match="already registered"):
        registry.register(ToolFunction(schema=_make_schema("dup"), handler=lambda text: text))


def test_register_rejects_invalid_json_schema() -> None:
    registry = ToolRegistry()
    bad_schema = ToolSchema(
        name="bad",
        description="Bad schema.",
        parameters={
            "type": "not-a-valid-type",
            "additionalProperties": False,
        },
    )

    with pytest.raises(ValueError, match="invalid JSON Schema"):
        registry.register(ToolFunction(schema=bad_schema, handler=lambda: "ok"))

    assert registry.schemas() == []


def test_register_rejects_schema_without_additional_properties_false() -> None:
    registry = ToolRegistry()

    with pytest.raises(ValueError, match="additionalProperties"):
        registry.register(
            ToolFunction(
                schema=_make_schema("missing_ap", additional_properties=None),
                handler=lambda text: text,
            )
        )

    with pytest.raises(ValueError, match="additionalProperties"):
        registry.register(
            ToolFunction(
                schema=_make_schema("true_ap", additional_properties=True),
                handler=lambda text: text,
            )
        )

    assert registry.schemas() == []


def test_unknown_tool_raises_and_bounds_long_name() -> None:
    registry = ToolRegistry()
    long_name = "x" * (MAX_LOG_CHARS + 50)

    with pytest.raises(UnknownToolError) as exc_info:
        registry.execute(long_name, {})

    message = str(exc_info.value)
    assert "Unknown tool:" in message
    assert len(message) <= len("Unknown tool: ") + MAX_LOG_CHARS


_NOT_OBJECT = "Invalid arguments: expected a JSON object."
_WRONG_TYPE = "Invalid arguments: field 'count' failed rule 'type'."


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        ({}, "Invalid arguments: missing required field 'count' (rule: required)."),
        ({"count": "not-an-int"}, _WRONG_TYPE),
        ({"count": True}, _WRONG_TYPE),
        (
            {"count": 1, "secret_extra_key": "super-secret-value"},
            "Invalid arguments: unexpected extra field.",
        ),
        ('{"count": 1}', _NOT_OBJECT),
        (["not", "an", "object"], _NOT_OBJECT),
    ],
)
def test_invalid_arguments_never_call_handler_and_hide_values(
    arguments: dict[str, Any] | str,
    expected: str,
) -> None:
    registry = ToolRegistry()
    called = False

    def handler(**kwargs: Any) -> str:
        nonlocal called
        called = True
        return "should not happen"

    registry.register(
        ToolFunction(
            schema=_make_schema(
                "count_tool",
                properties={"count": {"type": "integer"}},
                required=["count"],
            ),
            handler=handler,
        )
    )

    with pytest.raises(InvalidArgumentsError) as exc_info:
        registry.execute("count_tool", arguments)  # type: ignore[arg-type]

    assert not called
    assert str(exc_info.value) == expected


def test_handler_tool_error_passes_through_unchanged() -> None:
    registry = ToolRegistry()
    original = ToolError("custom tool error")

    def handler(text: str) -> str:
        raise original

    registry.register(ToolFunction(schema=_make_schema(), handler=handler))

    with pytest.raises(ToolError) as exc_info:
        registry.execute("echo", {"text": "hi"})

    assert exc_info.value is original


def test_handler_unexpected_exception_wrapped_with_fixed_message() -> None:
    registry = ToolRegistry()
    secret = "sk-secret-value-123"

    def handler(text: str) -> str:
        raise RuntimeError(f"boom {secret}")

    registry.register(ToolFunction(schema=_make_schema(), handler=handler))

    with pytest.raises(ToolExecutionError) as exc_info:
        registry.execute("echo", {"text": "hi"})

    assert str(exc_info.value) == "Tool execution failed."
    assert secret not in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, RuntimeError)


@pytest.mark.parametrize("exception", [KeyboardInterrupt, SystemExit])
def test_handler_exit_signals_are_not_caught(exception: type[BaseException]) -> None:
    registry = ToolRegistry()

    def handler(text: str) -> str:
        raise exception()

    registry.register(ToolFunction(schema=_make_schema(), handler=handler))

    with pytest.raises(exception):
        registry.execute("echo", {"text": "hi"})


def test_start_turn_calls_every_callback_and_skips_none() -> None:
    registry = ToolRegistry()
    calls: list[str] = []

    registry.register(
        ToolFunction(
            schema=_make_schema("first"),
            handler=lambda text: text,
            on_new_turn=lambda: calls.append("first"),
        )
    )
    registry.register(
        ToolFunction(
            schema=_make_schema("second"),
            handler=lambda text: text,
            on_new_turn=None,
        )
    )
    registry.register(
        ToolFunction(
            schema=_make_schema("third"),
            handler=lambda text: text,
            on_new_turn=lambda: calls.append("third"),
        )
    )

    registry.start_turn()

    assert calls == ["first", "third"]


def test_start_turn_propagates_callback_exception() -> None:
    registry = ToolRegistry()

    def bad_reset() -> None:
        raise RuntimeError("reset failed")

    registry.register(
        ToolFunction(
            schema=_make_schema("failing"),
            handler=lambda text: text,
            on_new_turn=bad_reset,
        )
    )

    with pytest.raises(RuntimeError, match="reset failed"):
        registry.start_turn()


def _register(registry: ToolRegistry, properties: dict[str, Any]) -> list[dict[str, Any]]:
    """Register a tool named ``t`` and return the list its handler records calls in."""
    calls: list[dict[str, Any]] = []

    def handler(**kwargs: Any) -> str:
        calls.append(kwargs)
        return "ok"

    registry.register(
        ToolFunction(schema=_make_schema("t", properties=properties, required=[]), handler=handler)
    )
    return calls


def test_deeply_nested_value_raises_invalid_arguments() -> None:
    registry = ToolRegistry()
    calls = _register(registry, {"text": {"type": "string"}})
    deep: list[Any] = []
    for _ in range(100_000):
        deep = [deep]

    with pytest.raises(InvalidArgumentsError, match="could not be validated"):
        registry.execute("t", {"text": deep})

    assert not calls


def test_unresolvable_ref_raises_invalid_arguments() -> None:
    registry = ToolRegistry()
    calls = _register(registry, {"x": {"$ref": "#/$defs/missing"}})

    with pytest.raises(InvalidArgumentsError, match="could not be validated"):
        registry.execute("t", {"x": 1})

    assert not calls


def test_nested_model_key_is_not_echoed() -> None:
    registry = ToolRegistry()
    _register(
        registry,
        {"meta": {"type": "object", "additionalProperties": {"type": "integer"}}},
    )

    with pytest.raises(InvalidArgumentsError) as exc_info:
        registry.execute("t", {"meta": {"sk-made-up-123": "x"}})

    assert str(exc_info.value) == "Invalid arguments: field 'meta.<field>' failed rule 'type'."


def test_declared_nested_field_and_index_are_named() -> None:
    registry = ToolRegistry()
    item = {"type": "object", "properties": {"size": {"type": "integer"}}}
    _register(registry, {"items": {"type": "array", "items": item}})

    with pytest.raises(InvalidArgumentsError, match=r"'items\.0\.size'"):
        registry.execute("t", {"items": [{"size": "big"}]})


@pytest.mark.parametrize("result", [None, 42])
def test_non_string_result_raises_tool_execution_error(result: object) -> None:
    registry = ToolRegistry()

    def handler(text: str) -> Any:
        return result

    registry.register(ToolFunction(schema=_make_schema(), handler=handler))

    with pytest.raises(ToolExecutionError):
        registry.execute("echo", {"text": "hi"})


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
def test_remote_ref_is_refused_and_tool_not_stored(keyword: str) -> None:
    registry = ToolRegistry()

    with pytest.raises(ValueError, match="local"):
        _register(registry, {"x": {keyword: "https://example.invalid/schema.json"}})

    assert registry.schemas() == []


def test_mutating_returned_schema_does_not_loosen_validation() -> None:
    registry = ToolRegistry()
    calls = _register(registry, {"text": {"type": "string"}})

    del registry.schemas()[0].parameters["additionalProperties"]

    with pytest.raises(InvalidArgumentsError):
        registry.execute("t", {"text": "hi", "extra": 1})

    assert not calls


def test_unknown_tool_name_is_cleaned() -> None:
    registry = ToolRegistry()

    with pytest.raises(UnknownToolError) as exc_info:
        registry.execute("bad\nname\u202e", {})

    assert str(exc_info.value) == "Unknown tool: bad name"
