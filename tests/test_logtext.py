"""Tests for study_buddy.logtext."""

import pytest

from study_buddy.logtext import MAX_LOG_CHARS, safe_log_text


def test_safe_log_text_normal_input() -> None:
    assert safe_log_text("Hello world") == "Hello world"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   \t\n\r  ",
        "\x00\x01\x07\x1b\x7f",
        "\u200b\u200c\u200d\ufeff",
        "\u202a\u202b\u202c\u202d\u202e\u2066\u2069",
        "\ue000\uf8ff",
        "\ud800\udfff",
    ],
)
def test_safe_log_text_empty_whitespace_and_all_invisible(raw: str) -> None:
    result = safe_log_text(raw)
    assert result == ""
    assert result.encode("utf-8") == b""


def test_safe_log_text_removes_blocked_categories_and_encodes_utf8() -> None:
    raw = "a\x00b\u200bc\u202ed\ue000e\ud800f\u001bg"
    result = safe_log_text(raw)
    assert result == "abcdefg"
    result.encode("utf-8")


def test_safe_log_text_keeps_non_english_text() -> None:
    raw = "こんにちは  мир  नमस्ते  café"
    assert safe_log_text(raw) == "こんにちは мир नमस्ते café"


def test_safe_log_text_fake_error_log_stays_one_line() -> None:
    raw = "user input\nERROR: fake injected log line"
    result = safe_log_text(raw)
    assert "\n" not in result
    assert "\r" not in result
    assert result == "user input ERROR: fake injected log line"


@pytest.mark.parametrize("brk", ["\v", "\f", "\x1c", "\x85", "\u2028", "\u2029"])
def test_safe_log_text_collapses_every_line_break(brk: str) -> None:
    assert safe_log_text(f"a{brk}ERROR: x") == "a ERROR: x"


def test_safe_log_text_cleans_before_applying_the_limit() -> None:
    assert safe_log_text("\u200b" * MAX_LOG_CHARS + "query") == "query"


def test_safe_log_text_cut_leaves_no_trailing_space() -> None:
    text = "a" * (MAX_LOG_CHARS - 1)
    assert safe_log_text(text + " b") == text


def test_safe_log_text_over_length_and_huge_input_bounded() -> None:
    exact = "a" * MAX_LOG_CHARS
    assert safe_log_text(exact) == exact

    over = "a" * (MAX_LOG_CHARS + 1)
    assert len(safe_log_text(over)) == MAX_LOG_CHARS

    huge = "b" * 100_000
    assert len(safe_log_text(huge)) == MAX_LOG_CHARS
