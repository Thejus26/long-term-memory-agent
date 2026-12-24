"""Tests for study_buddy.errors."""

import builtins

import pytest

from study_buddy import errors

EXPECTED_TREE: dict[type[Exception], type[Exception]] = {
    errors.StudyBuddyError: Exception,
    errors.ToolError: errors.StudyBuddyError,
    errors.UnknownToolError: errors.ToolError,
    errors.InvalidArgumentsError: errors.ToolError,
    errors.ToolExecutionError: errors.ToolError,
    errors.LLMError: errors.StudyBuddyError,
    errors.APIError: errors.LLMError,
    errors.RateLimitError: errors.LLMError,
    errors.LLMTimeoutError: errors.LLMError,
    errors.EmbeddingError: errors.StudyBuddyError,
    errors.MemoryStoreError: errors.StudyBuddyError,
    errors.MaxIterationsError: errors.StudyBuddyError,
    errors.ConfigError: errors.StudyBuddyError,
}


@pytest.mark.parametrize(("cls", "parent"), EXPECTED_TREE.items())
def test_inheritance_tree(cls: type[Exception], parent: type[Exception]) -> None:
    assert cls.__bases__ == (parent,)


def test_no_builtin_names() -> None:
    builtin_names = set(dir(builtins))
    for cls in EXPECTED_TREE:
        assert cls.__name__ not in builtin_names


def test_all_classes_have_docstrings() -> None:
    for cls in EXPECTED_TREE:
        assert cls.__doc__ and cls.__doc__.strip()


def test_max_iterations_error_stores_iterations() -> None:
    exc = errors.MaxIterationsError(10)
    assert exc.iterations == 10
    assert "10" in str(exc)


def test_exception_chaining_preserves_cause() -> None:
    original = ValueError("boom")
    with pytest.raises(errors.ToolExecutionError) as exc_info:
        try:
            raise original
        except ValueError as err:
            raise errors.ToolExecutionError("tool failed") from err

    assert exc_info.value.__cause__ is original
