"""Tool registry with strict JSON Schema validation for untrusted model arguments."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator, SchemaError, ValidationError

from study_buddy.errors import (
    InvalidArgumentsError,
    ToolError,
    ToolExecutionError,
    UnknownToolError,
)
from study_buddy.logtext import safe_log_text
from study_buddy.models import ToolSchema


@dataclass(frozen=True)
class ToolFunction:
    """A registered tool combining its schema, handler, and optional turn-reset callback."""

    schema: ToolSchema
    handler: Callable[..., str]
    on_new_turn: Callable[[], None] | None = None


def _walk(node: Any) -> Iterator[dict[str, Any]]:
    """Yield every JSON object inside a schema, including the schema itself."""
    if isinstance(node, dict):
        yield node
        for child in node.values():
            yield from _walk(child)
    elif isinstance(node, list):
        for child in node:
            yield from _walk(child)


def _declared_names(schema: dict[str, Any]) -> frozenset[str]:
    """Collect the property names the schema author wrote, at any depth."""
    return frozenset(
        name
        for node in _walk(schema)
        if isinstance(node.get("properties"), dict)
        for name in node["properties"]
    )


def _has_external_ref(schema: dict[str, Any]) -> bool:
    """Return True if any reference points outside the schema itself."""
    return any(
        isinstance(ref := node.get(keyword), str) and not ref.startswith("#")
        for node in _walk(schema)
        for keyword in ("$ref", "$dynamicRef")
    )


def _format_validation_error(error: ValidationError, declared: frozenset[str]) -> str:
    """Format a validation error without quoting rejected values or model-chosen keys."""
    rule = str(error.validator)
    # A path part is either an array index or a key the model sent. Only echo a key
    # that the schema itself declares, because any other key could hold a secret.
    field_path = ".".join(
        str(part) if isinstance(part, int) or part in declared else "<field>" for part in error.path
    )

    if rule == "additionalProperties":
        if field_path:
            return f"Invalid arguments for '{field_path}': unexpected extra field."
        return "Invalid arguments: unexpected extra field."

    if (
        rule == "required"
        and isinstance(error.validator_value, list)
        and isinstance(error.instance, dict)
    ):
        missing = [
            key
            for key in error.validator_value
            if isinstance(key, str) and key not in error.instance
        ]
        if missing:
            target = f"{field_path}.{missing[0]}" if field_path else missing[0]
            return f"Invalid arguments: missing required field '{target}' (rule: required)."

    if field_path:
        return f"Invalid arguments: field '{field_path}' failed rule '{rule}'."
    return f"Invalid arguments: failed rule '{rule}'."


class ToolRegistry:
    """Registry that validates model-supplied tool calls before invoking handlers."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolFunction] = {}
        self._validators: dict[str, Draft202012Validator] = {}
        self._declared: dict[str, frozenset[str]] = {}

    def register(self, tool: ToolFunction) -> None:
        """Register a tool after verifying its name is unique and its schema is valid."""
        name = tool.schema.name
        if name in self._tools:
            raise ValueError(f"Tool already registered: {name}")

        parameters = tool.schema.parameters
        if not isinstance(parameters, dict):
            raise ValueError(f"Tool '{name}' parameters schema must be a JSON object.")

        if parameters.get("additionalProperties") is not False:
            raise ValueError(
                f"Tool '{name}' parameters schema must set 'additionalProperties: false'."
            )

        try:
            Draft202012Validator.check_schema(parameters)
        except SchemaError as exc:
            raise ValueError(f"Tool '{name}' has an invalid JSON Schema.") from exc

        # A remote reference would make validation fetch a URL, with no timeout or size cap.
        if _has_external_ref(parameters):
            raise ValueError(f"Tool '{name}' schema may only use local '#' references.")

        # Copy, so that changing the dict returned by schemas() cannot loosen validation.
        validated = deepcopy(parameters)
        self._tools[name] = tool
        self._validators[name] = Draft202012Validator(validated)
        self._declared[name] = _declared_names(validated)

    def schemas(self) -> list[ToolSchema]:
        """Return registered tool schemas in registration order."""
        return [tool.schema for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any] | str) -> str:
        """Validate ``arguments`` against the tool schema and execute the handler."""
        tool = self._tools.get(name)
        if tool is None:
            raise UnknownToolError(f"Unknown tool: {safe_log_text(name)}")

        if isinstance(arguments, str) or not isinstance(arguments, dict):
            raise InvalidArgumentsError("Invalid arguments: expected a JSON object.")

        try:
            error = next(self._validators[name].iter_errors(arguments), None)
        except Exception as exc:
            # Very deep input or a dangling "$ref" makes jsonschema raise instead of report.
            raise InvalidArgumentsError("Invalid arguments: could not be validated.") from exc
        if error is not None:
            raise InvalidArgumentsError(_format_validation_error(error, self._declared[name]))

        try:
            result = tool.handler(**arguments)
        except ToolError:
            raise
        except Exception as exc:
            raise ToolExecutionError("Tool execution failed.") from exc

        if not isinstance(result, str):
            raise ToolExecutionError("Tool execution failed.")
        return result

    def start_turn(self) -> None:
        """Invoke ``on_new_turn`` for every registered tool that provides one."""
        for tool in self._tools.values():
            if tool.on_new_turn is not None:
                tool.on_new_turn()
