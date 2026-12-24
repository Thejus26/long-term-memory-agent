"""Tests for study_buddy.tools._text."""

import pytest

from study_buddy.tools._text import clean_text


def test_clean_text_normal_input() -> None:
    assert clean_text("Hello world", 100) == "Hello world"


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
def test_clean_text_empty_whitespace_and_all_invisible(raw: str) -> None:
    result = clean_text(raw, 100)
    assert result == ""
    assert result.encode("utf-8") == b""


def test_clean_text_removes_blocked_categories_and_encodes_utf8() -> None:
    raw = "a\x00b\u200bc\u202ed\ue000e\ud800f\u001bg"
    result = clean_text(raw, 100)
    assert result == "abcdefg"
    result.encode("utf-8")


def test_clean_text_collapses_whitespace_and_strips_ends() -> None:
    raw = "  hello\n\tworld  \u200b  again\r\n"
    assert clean_text(raw, 100) == "hello world again"


def test_clean_text_keeps_non_english_text() -> None:
    raw = "こんにちは  мир  नमस्ते  café"
    assert clean_text(raw, 100) == "こんにちは мир नमस्ते café"


def test_clean_text_fake_error_log_stays_one_line() -> None:
    raw = "user input\nERROR: fake injected log line"
    result = clean_text(raw, 200)
    assert "\n" not in result
    assert "\r" not in result
    assert result == "user input ERROR: fake injected log line"


def test_clean_text_exact_limit_unchanged_and_one_over_truncated() -> None:
    text = "a" * 50
    assert clean_text(text, 50) == text

    one_over = "a" * 51
    result = clean_text(one_over, 50)
    assert len(result) <= 50
    assert result.endswith(" more characters]")


@pytest.mark.parametrize(
    ("length", "max_chars", "kept", "dropped"),
    [(149, 85, 50, 99), (150, 85, 49, 101), (1050, 86, 49, 1001)],
)
def test_clean_text_marker_count_across_digit_boundaries(
    length: int, max_chars: int, kept: int, dropped: int
) -> None:
    expected = "x" * kept + f"... [truncated, {dropped} more characters]"
    assert clean_text("x" * length, max_chars) == expected


def test_clean_text_keeps_the_start_and_fills_the_limit() -> None:
    text = "abcdefghij" * 10
    assert clean_text(text, 50) == text[:15] + "... [truncated, 85 more characters]"


def test_clean_text_cleans_before_applying_the_limit() -> None:
    assert clean_text("\u200b" * 100 + "fact", 50) == "fact"


@pytest.mark.parametrize("brk", ["\v", "\f", "\x1c", "\x85", "\u2028", "\u2029"])
def test_clean_text_collapses_every_line_break(brk: str) -> None:
    assert clean_text(f"a{brk}ERROR: x", 100) == "a ERROR: x"


def test_clean_text_huge_input_stays_within_bound() -> None:
    raw = "a" * 100_000
    result = clean_text(raw, 100)
    assert len(result) <= 100
    assert result.endswith(" more characters]")


def test_clean_text_too_small_max_chars_raises_value_error() -> None:
    assert clean_text("a" * 99, 35) == "... [truncated, 99 more characters]"
    with pytest.raises(ValueError, match="max_chars"):
        clean_text("a" * 99, 34)


def test_clean_text_short_text_under_small_limit_returns_text() -> None:
    assert clean_text("hi", 5) == "hi"


def test_clean_text_is_idempotent_under_limit() -> None:
    raw = "  hello\u200b\n\tworld  \x07 "
    cleaned = clean_text(raw, 100)
    assert clean_text(cleaned, 100) == cleaned


def test_clean_text_marker_like_text_left_unchanged() -> None:
    raw = "note ... [truncated, 5 more characters]"
    assert clean_text(raw, 100) == raw
