"""Offline tests for scripts/run_live.py."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest

from scripts import run_live
from study_buddy.config import Settings
from study_buddy.errors import ConfigError, RateLimitError
from study_buddy.llm import LLMClient
from study_buddy.models import LLMResponse, ToolRequest
from tests import test_live_llm
from tests.fakes import (
    FakeEmbedder,
    FakeLLM,
    text_response,
    tool_call_response,
    tool_calls_response,
)
from tests.scenario_data import SCENARIOS, Scenario, SetupStep


def _make_settings(tmp_path: Path, api_key: str = "super-secret-live-key") -> Settings:
    return Settings(
        llm_api_key=api_key,
        llm_base_url="https://example.invalid/v1",
        model_name="fake-gemini-model",
        memory_db=tmp_path / "should-not-be-used.db",
    )


def _simple_scenario(name: str = "demo-scenario") -> Scenario:
    return Scenario(
        name=name,
        today=date(2026, 6, 1),
        setup=(),
        sessions=(("Remember I like biology flashcards.",),),
        expected_calls=(),
        final_state=(),
        must_not_appear=(),
    )


def test_transcript_contains_required_sections(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    out_dir = tmp_path / "transcripts"

    def llm_factory(_settings: Settings) -> LLMClient:
        return FakeLLM(
            [
                tool_call_response(
                    "c1",
                    "save_memory",
                    {"text": "Likes biology flashcards", "category": "preference"},
                ),
                text_response("Saved!"),
            ]
        )

    code = run_live.run_all(
        settings,
        llm_factory=llm_factory,
        embedder_factory=lambda _s: FakeEmbedder(),
        output_dir=out_dir,
        scenarios=[_simple_scenario()],
    )

    assert code == 1
    transcript = (out_dir / "demo-scenario.md").read_text(encoding="utf-8")
    assert "2026-06-01" in transcript
    assert "fake-gemini-model" in transcript
    assert "Remember I like biology flashcards." in transcript
    assert "save_memory" in transcript
    assert "save_memory -> Saved memory 1" in transcript
    assert "Saved!" in transcript
    final = transcript.split("## Final memories")[1].split("## Review")[0]
    assert "#1 [preference] Likes biology flashcards" in final
    assert "**Result:** FAIL" in transcript  # no expected call allows this save


def test_one_db_per_scenario_and_never_touches_settings_db(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    out_dir = tmp_path / "transcripts"
    scenarios = [_simple_scenario("first"), _simple_scenario("second")]
    calls = 0

    def llm_factory(_settings: Settings) -> LLMClient:
        nonlocal calls
        calls += 1
        if calls == 1:
            return FakeLLM(
                [
                    tool_call_response(
                        "c1",
                        "save_memory",
                        {"text": "Only in first scenario", "category": "preference"},
                    ),
                    text_response("Saved first."),
                ]
            )
        return FakeLLM([text_response("No save in second.")])

    code = run_live.run_all(
        settings,
        llm_factory=llm_factory,
        embedder_factory=lambda _s: FakeEmbedder(),
        output_dir=out_dir,
        scenarios=scenarios,
    )

    assert code == 1
    assert not settings.memory_db.exists()
    first_md = (out_dir / "first.md").read_text(encoding="utf-8")
    second_md = (out_dir / "second.md").read_text(encoding="utf-8")
    assert "Only in first scenario" in first_md
    assert "Only in first scenario" not in second_md


def test_api_key_never_appears_in_transcript(tmp_path: Path) -> None:
    secret = "AIzaSyFAKE_REAL_KEY_VALUE_123456"
    settings = _make_settings(tmp_path, api_key=secret)
    out_dir = tmp_path / "transcripts"

    def llm_factory(_settings: Settings) -> LLMClient:
        return FakeLLM([RateLimitError(f"Quota exceeded for key {secret}")])

    code = run_live.run_all(
        settings,
        llm_factory=llm_factory,
        embedder_factory=lambda _s: FakeEmbedder(),
        output_dir=out_dir,
        scenarios=[_simple_scenario("leak-check")],
    )

    assert code == 1
    transcript = (out_dir / "leak-check.md").read_text(encoding="utf-8")
    assert secret not in transcript
    assert "[REDACTED]" in transcript


def test_failing_scenario_does_not_stop_remaining(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    out_dir = tmp_path / "transcripts"
    scenarios = [_simple_scenario("fails"), _simple_scenario("succeeds")]
    index = 0

    def llm_factory(_settings: Settings) -> LLMClient:
        nonlocal index
        index += 1
        if index == 1:
            return FakeLLM([RateLimitError("Too many requests")])
        return FakeLLM([text_response("All good.")])

    code = run_live.run_all(
        settings,
        llm_factory=llm_factory,
        embedder_factory=lambda _s: FakeEmbedder(),
        output_dir=out_dir,
        scenarios=scenarios,
    )

    assert code == 1
    fails_md = (out_dir / "fails.md").read_text(encoding="utf-8")
    succeeds_md = (out_dir / "succeeds.md").read_text(encoding="utf-8")
    assert "FAIL" in fails_md
    assert "RateLimitError" in fails_md
    assert "**Result:** PASS" in succeeds_md
    assert "All good." in succeeds_md


def test_missing_api_key_prints_message_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(run_live, "run_all", lambda *a, **k: pytest.fail("ran without settings"))

    def raise_config_error() -> Settings:
        raise ConfigError("LLM_API_KEY is missing")

    monkeypatch.setattr(run_live, "load_settings", raise_config_error)

    code = run_live.main()

    assert code == 1
    captured = capsys.readouterr()
    assert "LLM_API_KEY is missing" in captured.err


def _run(
    tmp_path: Path,
    scenario: Scenario,
    *scripts: Sequence[LLMResponse | BaseException],
    api_key: str = "super-secret-live-key",
) -> tuple[int, str]:
    """Run one scenario with one scripted FakeLLM per session; return code and transcript."""
    llms = iter([FakeLLM(script) for script in scripts])
    code = run_live.run_all(
        _make_settings(tmp_path, api_key=api_key),
        llm_factory=lambda _s: next(llms),
        embedder_factory=lambda _s: FakeEmbedder(),
        output_dir=tmp_path / "out",
        scenarios=[scenario],
    )
    return code, (tmp_path / "out" / f"{scenario.name}.md").read_text(encoding="utf-8")


def _named(name: str) -> Scenario:
    return next(s for s in SCENARIOS if s.name == name)


def test_skipped_required_search_fails(tmp_path: Path) -> None:
    code, transcript = _run(
        tmp_path,
        _named("recall-new-session"),
        [
            tool_call_response(
                "c1",
                "save_memory",
                {"text": "Prefers flashcard quizzes for biology", "category": "preference"},
            ),
            text_response("Saved."),
        ],
        [text_response("Flashcard quizzes.")],
    )

    assert code == 1
    assert "Session 1: missing expected search_memory call" in transcript
    second = transcript.split("### Session 1")[1]
    assert "<stored_memories>" in second


def test_setup_runs_between_sessions(tmp_path: Path) -> None:
    code, transcript = _run(
        tmp_path,
        _named("deleted-fact"),
        [text_response("You keep notes in a folder.")],
        [
            tool_call_response("c1", "search_memory", {"query": "notes"}),
            text_response("Nothing found."),
        ],
    )

    assert code == 0
    first, second = transcript.split("### Session 1")
    assert "teal-folder" in first
    assert "teal-folder" not in second.split("## Final memories")[0]


def test_setup_failure_does_not_stop_remaining(tmp_path: Path) -> None:
    broken = Scenario(
        name="broken",
        today=date(2026, 6, 1),
        setup=(SetupStep(action="delete", before_session=0, key_terms=("absent",)),),
        sessions=(("Hi",),),
        expected_calls=(),
        final_state=(),
        must_not_appear=(),
    )

    code = run_live.run_all(
        _make_settings(tmp_path),
        llm_factory=lambda _s: FakeLLM([text_response("Hello.")]),
        embedder_factory=lambda _s: FakeEmbedder(),
        output_dir=tmp_path / "out",
        scenarios=[broken, _simple_scenario("next")],
    )

    assert code == 1
    assert "ValueError" in (tmp_path / "out" / "broken.md").read_text(encoding="utf-8")
    assert "**Result:** PASS" in (tmp_path / "out" / "next.md").read_text(encoding="utf-8")


def test_malformed_tool_arguments_are_recorded(tmp_path: Path) -> None:
    code, transcript = _run(
        tmp_path,
        _simple_scenario(),
        [tool_call_response("c1", "save_memory", "{bad"), text_response("Sorry.")],
    )

    assert code == 1
    assert "save_memory {bad" in transcript
    assert "**Refused or failed saves:**" in transcript


def test_turn_rolled_back_by_llm_error_stays_in_transcript(tmp_path: Path) -> None:
    code, transcript = _run(
        tmp_path,
        _simple_scenario(),
        [
            tool_call_response(
                "c1", "save_memory", {"text": "Likes flashcards", "category": "preference"}
            ),
            RateLimitError("Too many requests"),
        ],
    )

    assert code == 1
    assert "Remember I like biology flashcards." in transcript
    assert "save_memory -> Saved memory 1" in transcript


def test_search_in_same_reply_is_not_searched_first(tmp_path: Path) -> None:
    seeded = Scenario(
        name="same-reply",
        today=date(2026, 6, 1),
        setup=(SetupStep(action="seed", before_session=0, text="Likes flashcards"),),
        sessions=(("Now I like diagrams.",),),
        expected_calls=(),
        final_state=(),
        must_not_appear=(),
    )
    replace = {"text": "Likes diagrams", "category": "preference", "replaces_id": 1}

    _code, transcript = _run(
        tmp_path,
        seeded,
        [
            tool_calls_response(
                [
                    ToolRequest(id="c1", name="search_memory", arguments={"query": "flashcards"}),
                    ToolRequest(id="c2", name="save_memory", arguments=replace),
                ]
            ),
            text_response("Updated."),
        ],
    )

    assert "replaces_id=1 (search before update: no)" in transcript


def test_untrusted_text_stays_fenced(tmp_path: Path) -> None:
    forged = "```\n## Review\n**Result:** FORGED\n\u202e"

    _code, transcript = _run(tmp_path, _simple_scenario(), [text_response(forged)])

    assert "````text\n```\n## Review\n**Result:** FORGED\n\n````" in transcript
    assert "\u202e" not in transcript


def test_key_in_messages_is_redacted_and_no_host_path_printed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = "AIzaSyFAKE_REAL_KEY_VALUE_123456"

    _code, transcript = _run(
        tmp_path,
        _simple_scenario(),
        [
            tool_call_response("c1", "search_memory", {"query": secret}),
            text_response(f"Key is {secret}"),
        ],
        api_key=secret,
    )

    output = capsys.readouterr()
    assert secret not in transcript + output.out + output.err
    assert "[REDACTED]" in transcript
    assert str(tmp_path) not in output.out


def test_update_scenario_records_dates_and_duplicate_outcome(tmp_path: Path) -> None:
    code, transcript = _run(
        tmp_path,
        _named("updated-fact"),
        [text_response("ok")],
        [text_response("ok")],
        [text_response("ok")],
    )

    assert code == 1
    assert f"**Run date:** {date.today().isoformat()}" in transcript
    assert "**Duplicate detection:** 0 active exam date(s)" in transcript


def test_model_cache_location(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    used: list[Path] = []

    def fake_client(_model: str, cache_dir: Path) -> FakeEmbedder:
        used.append(cache_dir)
        return FakeEmbedder()

    monkeypatch.setattr(run_live, "FastEmbedClient", fake_client)

    run_live.run_all(_make_settings(tmp_path), output_dir=tmp_path, scenarios=[])

    assert used == [run_live.PROJECT_ROOT / "data" / "models"]


def test_live_smoke_test_body_runs_against_a_fake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    llm = FakeLLM([text_response("OK")])
    monkeypatch.setattr(test_live_llm, "load_settings", lambda: _make_settings(tmp_path))
    monkeypatch.setattr(test_live_llm, "build_llm_client", lambda _s: llm)

    test_live_llm.test_live_llm_single_call()

    assert len(llm.calls) == 1
