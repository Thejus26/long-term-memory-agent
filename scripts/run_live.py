"""Run the shared scenario set against the live Gemini model and save transcripts.

Usage (from project root):
    .\\.venv\\Scripts\\python.exe scripts\\run_live.py
"""

from __future__ import annotations

import json
import logging
import re
import sys
import tempfile
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from study_buddy.agent import SYSTEM_PROMPT, Agent  # noqa: E402
from study_buddy.config import Settings, load_settings  # noqa: E402
from study_buddy.embeddings import (  # noqa: E402
    DEFAULT_MODEL_CACHE_DIR,
    EmbeddingClient,
    FastEmbedClient,
)
from study_buddy.errors import ConfigError, StudyBuddyError  # noqa: E402
from study_buddy.llm import LLMClient, build_llm_client  # noqa: E402
from study_buddy.models import (  # noqa: E402
    Category,
    LLMResponse,
    Memory,
    Message,
    ToolSchema,
)
from study_buddy.profile import build_profile  # noqa: E402
from study_buddy.store import MemoryStore  # noqa: E402
from study_buddy.tools import build_default_registry  # noqa: E402
from tests.fakes import RecordedCall  # noqa: E402
from tests.scenario_checks import (  # noqa: E402
    check_final_state,
    check_session_calls,
    check_visibility,
    find_memory_id,
    parse_arguments,
    tool_exchanges,
)
from tests.scenario_data import SCENARIOS, Scenario, SetupStep  # noqa: E402

logger = logging.getLogger(__name__)

DEFAULT_TRANSCRIPTS_DIR = PROJECT_ROOT / "docs" / "transcripts"


@dataclass
class _Session:
    """What one session showed: the startup profile, the messages and the model calls."""

    profile: str | None = None
    history: list[Message] = field(default_factory=list)
    calls: list[RecordedCall] = field(default_factory=list)


class _RecordingLLM:
    """Pass calls to the real client and keep what was sent, for grading and failed turns."""

    def __init__(self, inner: LLMClient, calls: list[RecordedCall]) -> None:
        self._inner = inner
        self._calls = calls

    def send(
        self, messages: Sequence[Message], tools: Sequence[ToolSchema], system: str
    ) -> LLMResponse:
        self._calls.append(RecordedCall(tuple(messages), tuple(tools), system))
        return self._inner.send(messages, tools, system)


def _redact(text: str, secret: str) -> str:
    """Replace any occurrence of the real API key with a placeholder."""
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def _fence(text: str) -> str:
    """Show untrusted text in a code block that the text cannot close or escape."""
    # Control, format (including bidirectional overrides) and surrogate characters are dropped.
    clean = "".join(
        ch for ch in text if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cf", "Cs")
    )
    longest = max((len(run) for run in re.findall(r"`+", clean)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}text\n{clean}\n{ticks}"


def _apply_setup(store: MemoryStore, steps: Sequence[SetupStep]) -> None:
    for step in steps:
        if step.action == "seed":
            store.save(
                step.text,
                Category(step.category),
                event_date=date.fromisoformat(step.event_date) if step.event_date else None,
            )
        elif step.action == "delete":
            memory_id = find_memory_id(store, step.key_terms)
            if memory_id is None:
                raise ValueError("Setup delete needs exactly one matching active memory.")
            store.delete(memory_id)
        else:
            raise ValueError(f"Unknown setup action: {step.action}")


def _session_history(agent: Agent, session: _Session) -> list[Message]:
    """Return the agent history plus any turn it rolled back after an LLM error."""
    history = list(agent.history)
    if not session.calls:
        return history
    unsent = list(session.calls[-1].messages)[len(history) :]
    if unsent and not history and session.profile:
        first = unsent[0]
        unsent[0] = Message(
            role=first.role, content=first.content.removeprefix(f"{session.profile}\n\n")
        )
    return history + unsent


def _review(sessions: Sequence[_Session]) -> dict[str, list[str]]:
    """Summarise what was saved, recalled and searched before an update, from tool results."""
    saved: list[str] = []
    not_saved: list[str] = []
    recalled: list[str] = []
    updates: list[str] = []

    for idx, session in enumerate(sessions):
        if session.profile:
            recalled.append(f"Session {idx}: startup profile was given to the model")
        results = {m.tool_call_id: m.content for m in session.history if m.role == "tool"}
        # Search results the model had seen before the reply being read.
        seen: list[str] = []
        for msg in session.history:
            found_in_reply: list[str] = []
            for req in msg.tool_requests:
                args = parse_arguments(req.arguments)
                result = results.get(req.id, "No result recorded.")
                if req.name == "search_memory":
                    found_in_reply.append(result)
                    hits = [line for line in result.splitlines() if line.startswith("[")]
                    found = "; ".join(hits) if hits else result
                    recalled.append(f"Session {idx}: search {args.get('query')!r} -> {found}")
                elif req.name == "save_memory":
                    entry = f"Session {idx}: [{args.get('category')}] {args.get('text')}"
                    if not result.startswith("Saved "):
                        not_saved.append(f"{entry} -> {result}")
                        continue
                    saved.append(entry)
                    replaces_id = args.get("replaces_id")
                    if replaces_id is not None:
                        searched = any(f"[{replaces_id}] " in text for text in seen)
                        updates.append(
                            f"Session {idx}: replaces_id={replaces_id} "
                            f"(search before update: {'yes' if searched else 'no'})"
                        )
            seen.extend(found_in_reply)

    return {
        "Saved": saved,
        "Refused or failed saves": not_saved,
        "Recalled": recalled,
        "Search before update": updates,
    }


def _format_transcript(
    scenario: Scenario,
    model_name: str,
    sessions: Sequence[_Session],
    final_memories: Sequence[Memory] | None,
    failures: Sequence[str],
    api_key: str,
) -> str:
    status = "FAIL" if failures else "PASS"
    lines: list[str] = [
        f"# Transcript: {scenario.name}",
        "",
        f"- **Run date:** {date.today().isoformat()}",
        f"- **Scenario date (given to the model):** {scenario.today.isoformat()}",
        f"- **Model:** {model_name}",
        f"- **Status:** {status}",
        "",
    ]

    if scenario.name == "refused-secret":
        lines.extend(
            [
                "> Note: The secret-shaped string sent in this scenario is a fake test value "
                "(`FAKE_SECRET` from `tests/scenario_data.py`), not a real credential.",
                "",
            ]
        )

    lines.extend(["## Sessions", ""])
    for idx, session in enumerate(sessions):
        lines.extend([f"### Session {idx}", ""])
        if session.profile:
            lines.extend(["**Startup profile:**", _fence(session.profile), ""])
        if not session.history:
            lines.extend(["_No messages recorded._", ""])
            continue
        call_names: dict[str, str] = {}
        for msg in session.history:
            if msg.role == "user":
                lines.extend(["**User:**", _fence(msg.content), ""])
            elif msg.role == "assistant":
                if msg.content:
                    lines.extend(["**Assistant:**", _fence(msg.content), ""])
                for req in msg.tool_requests:
                    call_names[req.id] = req.name
                    args = (
                        req.arguments
                        if isinstance(req.arguments, str)
                        else json.dumps(req.arguments, ensure_ascii=False)
                    )
                    lines.extend(["**Tool call:**", _fence(f"{req.name} {args}"), ""])
            else:
                name = call_names.get(msg.tool_call_id or "", "tool")
                lines.extend(["**Tool result:**", _fence(f"{name} -> {msg.content}"), ""])

    lines.extend(["## Final memories", ""])
    if final_memories is None:
        lines.append("_Unavailable._")
    elif not final_memories:
        lines.append("_None._")
    else:
        rows: list[str] = []
        for mem in final_memories:
            flags: list[str] = []
            if mem.event_date is not None:
                flags.append(f"event_date={mem.event_date}")
            if mem.superseded_by is not None:
                flags.append(f"superseded_by={mem.superseded_by}")
            suffix = f" ({', '.join(flags)})" if flags else ""
            rows.append(f"#{mem.id} [{mem.category.value}] {mem.text}{suffix}")
        lines.append(_fence("\n".join(rows)))
    lines.extend(["", "## Review", ""])

    for title, items in _review(sessions).items():
        if items:
            lines.extend([f"**{title}:**", _fence("\n".join(items)), ""])
        else:
            lines.extend([f"**{title}:** none", ""])

    # A scenario that replaces a fact is the duplicate-detection test.
    if any(call.replaces_key_terms for call in scenario.expected_calls):
        if final_memories is None:
            outcome = "unknown, the final memories could not be read"
        else:
            active = sum(
                1
                for mem in final_memories
                if mem.category.value == "exam_date" and mem.superseded_by is None
            )
            outcome = f"{active} active exam date(s) after the update"
        lines.extend([f"**Duplicate detection:** {outcome}", ""])

    if failures:
        lines.extend(["**Failed checks:**", _fence("\n".join(failures)), ""])
    lines.extend([f"**Result:** {status}", ""])

    return _redact("\n".join(lines), api_key)


def run_scenario(
    scenario: Scenario,
    settings: Settings,
    *,
    llm_factory: Callable[[Settings], LLMClient],
    embedder: EmbeddingClient,
    output_dir: Path,
) -> tuple[bool, Path]:
    """Run a single scenario on its own temporary database and write its transcript."""
    sessions: list[_Session] = []
    final_memories: list[Memory] | None = None
    failures: list[str] = []

    with tempfile.TemporaryDirectory(prefix=f"sb_live_{scenario.name}_") as tmp_dir:
        db_path = Path(tmp_dir) / f"{scenario.name}.db"
        try:
            for session_idx, turns in enumerate(scenario.sessions):
                steps = [s for s in scenario.setup if s.before_session == session_idx]
                expected = [c for c in scenario.expected_calls if c.session == session_idx]
                session = _Session()
                sessions.append(session)
                store = MemoryStore(db_path, embedder)
                try:
                    _apply_setup(store, steps)
                    session.profile = build_profile(
                        store,
                        max_facts=settings.max_profile_facts,
                        max_chars=settings.max_memory_chars,
                        max_per_category=settings.max_profile_facts_per_category,
                        today=scenario.today,
                    )
                    # Resolved before the session runs, while the replaced memory is active.
                    # -1 never matches, so a missing memory fails the expected save.
                    replaces_ids = [
                        None
                        if c.replaces_key_terms is None
                        else find_memory_id(store, c.replaces_key_terms, c.replaces_event_date)
                        or -1
                        for c in expected
                    ]
                    agent = Agent(
                        _RecordingLLM(llm_factory(settings), session.calls),
                        build_default_registry(settings, store),
                        system_prompt=SYSTEM_PROMPT,
                        max_iterations=settings.max_iterations,
                        max_observation_chars=settings.max_observation_chars,
                        max_history_turns=settings.max_history_turns,
                        today=scenario.today,
                        profile=session.profile,
                    )
                    try:
                        for user_text in turns:
                            agent.run(user_text)
                    finally:
                        session.history = _session_history(agent, session)
                    failures.extend(
                        check_session_calls(expected, tool_exchanges(session.history), replaces_ids)
                    )
                finally:
                    store.close()
        except StudyBuddyError as exc:
            failures.append(f"{type(exc).__name__}: {exc}")
        except Exception as exc:
            # One broken scenario must not stop the rest. The message may hold host paths.
            logger.warning("scenario_failed error=%s", type(exc).__name__)
            failures.append(f"{type(exc).__name__} while running the scenario")

        try:
            store = MemoryStore(db_path, embedder)
            try:
                final_memories = store.list_all()
            finally:
                store.close()
            # After a run that broke off, the remaining expectations say nothing new.
            if len(sessions) == len(scenario.sessions):
                failures.extend(check_final_state(scenario, final_memories))
                failures.extend(
                    check_visibility(
                        scenario,
                        [s.calls for s in sessions],
                        [s.history for s in sessions],
                        db_path,
                    )
                )
        except Exception as exc:
            logger.warning("final_checks_failed error=%s", type(exc).__name__)
            failures.append(f"{type(exc).__name__} while checking the final state")

    output_dir.mkdir(parents=True, exist_ok=True)
    transcript_path = output_dir / f"{scenario.name}.md"
    content = _format_transcript(
        scenario,
        settings.model_name,
        sessions,
        final_memories,
        failures,
        settings.llm_api_key,
    )
    transcript_path.write_text(content, encoding="utf-8", errors="replace")
    return not failures, transcript_path


def run_all(
    settings: Settings,
    *,
    llm_factory: Callable[[Settings], LLMClient] = build_llm_client,
    embedder_factory: Callable[[Settings], EmbeddingClient] | None = None,
    output_dir: Path = DEFAULT_TRANSCRIPTS_DIR,
    scenarios: Sequence[Scenario] = SCENARIOS,
) -> int:
    """Run all scenarios and return 0 if all passed, 1 otherwise."""
    if embedder_factory is None:
        # The model cache is shared with the app; it holds no user data.
        embedder: EmbeddingClient = FastEmbedClient(
            settings.embedding_model,
            cache_dir=PROJECT_ROOT / DEFAULT_MODEL_CACHE_DIR,
        )
    else:
        embedder = embedder_factory(settings)

    all_passed = True
    for scenario in scenarios:
        try:
            passed, path = run_scenario(
                scenario,
                settings,
                llm_factory=llm_factory,
                embedder=embedder,
                output_dir=output_dir,
            )
        except Exception as exc:
            print(f"[FAIL] {scenario.name}: no transcript written ({type(exc).__name__})")
            all_passed = False
            continue
        status = "PASS" if passed else "FAIL"
        shown = path.relative_to(PROJECT_ROOT) if path.is_relative_to(PROJECT_ROOT) else path.name
        print(f"[{status}] {scenario.name} -> {shown}")
        if not passed:
            all_passed = False

    return 0 if all_passed else 1


def main() -> int:
    """Entry point for live scenario runs."""
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    return run_all(settings)


if __name__ == "__main__":
    raise SystemExit(main())
