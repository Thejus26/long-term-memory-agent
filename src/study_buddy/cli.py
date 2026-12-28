"""Command-line interface for study_buddy."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import traceback
import unicodedata
from datetime import date
from typing import TextIO

from study_buddy.agent import SYSTEM_PROMPT, Agent
from study_buddy.config import DEFAULT_MODEL_CACHE_DIR, Settings, load_settings
from study_buddy.embeddings import FastEmbedClient
from study_buddy.errors import (
    ConfigError,
    EmbeddingError,
    LLMError,
    MaxIterationsError,
    MemoryStoreError,
)
from study_buddy.llm import build_llm_client, quiet_http_client_loggers
from study_buddy.models import Memory
from study_buddy.profile import build_profile
from study_buddy.store import MemoryStore
from study_buddy.tools import build_default_registry
from study_buddy.tools._text import clean_text

EXIT_OK = 0
EXIT_LLM_ERROR = 1
EXIT_USAGE_ERROR = 2
EXIT_CONFIG_ERROR = 3
EXIT_MAX_ITERATIONS = 4
EXIT_MEMORY_ERROR = 5
EXIT_INTERRUPTED = 130

_BLOCKED_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co"})
_EXIT_COMMANDS = frozenset({"exit", "quit"})
_MAX_DISPLAY_CHARS = 500
_MAX_ID_DIGITS = 19  # Longest ID SQLite can hold.

logger = logging.getLogger(__name__)


def _clean_answer(text: str) -> str:
    """Remove control/format/surrogate/private-use characters while preserving line breaks."""
    # A bare carriage return would let later text overwrite the start of the line.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(
        ch
        for ch in text
        if ch in ("\n", "\t") or unicodedata.category(ch) not in _BLOCKED_CATEGORIES
    )


def _write_line(text: str, stream: TextIO) -> None:
    """Write a line to ``stream``, replacing characters the console encoding cannot render."""
    try:
        stream.write(f"{text}\n")
    except UnicodeEncodeError:
        encoding = getattr(stream, "encoding", None) or "ascii"
        safe = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
        stream.write(f"{safe}\n")
    stream.flush()


def _configure_logging(verbosity: int) -> None:
    """Configure root logging to stderr based on ``-v`` count."""
    if verbosity >= 2:
        level = logging.DEBUG
    elif verbosity == 1:
        level = logging.INFO
    else:
        level = logging.WARNING

    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    root.handlers.clear()
    root.addHandler(handler)
    quiet_http_client_loggers()


def _parse_args(argv: list[str] | None) -> tuple[argparse.Namespace | None, int | None]:
    """Parse CLI arguments, converting argparse's SystemExit into a return code."""
    parser = argparse.ArgumentParser(
        prog="study_buddy",
        description="A study buddy agent with persistent long-term memory.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase log verbosity (-v for INFO, -vv for DEBUG).",
    )
    parser.add_argument(
        "--list-memories",
        action="store_true",
        help="List all stored memories and exit.",
    )
    parser.add_argument(
        "--export-memories",
        action="store_true",
        help="Export all stored memories as JSON to stdout and exit.",
    )
    parser.add_argument(
        "--delete-memory",
        metavar="ID",
        default=None,
        help="Delete a memory and its older versions after confirmation.",
    )
    parser.add_argument(
        "--wipe-memories",
        action="store_true",
        help="Delete all stored memories after typing confirmation.",
    )
    parser.add_argument(
        "request",
        nargs="?",
        default=None,
        help="Optional single question to answer and exit.",
    )

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_USAGE_ERROR
        return None, code

    memory_flags = sum(
        (
            bool(args.list_memories),
            bool(args.export_memories),
            args.delete_memory is not None,
            bool(args.wipe_memories),
        )
    )
    if memory_flags > 1:
        _write_line(
            "Error: --list-memories, --export-memories, --delete-memory,"
            " and --wipe-memories cannot be used together.",
            sys.stderr,
        )
        return None, EXIT_USAGE_ERROR
    if memory_flags and args.request is not None:
        _write_line("Error: a request cannot be combined with a memory flag.", sys.stderr)
        return None, EXIT_USAGE_ERROR
    if args.delete_memory is not None:
        raw_id = args.delete_memory
        # isdigit() alone accepts characters such as superscripts that int() rejects.
        if not (raw_id.isascii() and raw_id.isdigit() and len(raw_id) <= _MAX_ID_DIGITS):
            _write_line("Error: --delete-memory requires a positive numeric ID.", sys.stderr)
            return None, EXIT_USAGE_ERROR
        args.delete_memory = int(args.delete_memory)

    if args.request is not None and not args.request.strip():
        _write_line("Error: the request must not be blank.", sys.stderr)
        return None, EXIT_USAGE_ERROR

    return args, None


def _format_memory_line(memory: Memory) -> str:
    """Format a single memory record for list or delete display."""
    text = clean_text(memory.text, _MAX_DISPLAY_CHARS)
    date_part = (
        memory.event_date.isoformat()
        if memory.event_date is not None
        else memory.created_at.date().isoformat()
    )
    suffix = f" [replaced by #{memory.superseded_by}]" if memory.superseded_by is not None else ""
    return f"#{memory.id} [{memory.category.value}] ({date_part}) {text}{suffix}"


def _open_store(settings: Settings, *, check_model: bool = True) -> MemoryStore:
    """Open the SQLite memory store with a lazy FastEmbed client."""
    embedder = FastEmbedClient(settings.embedding_model, cache_dir=DEFAULT_MODEL_CACHE_DIR)
    return MemoryStore(settings.memory_db, embedder, check_model=check_model)


def _cmd_list_memories(settings: Settings) -> int:
    store = _open_store(settings)
    try:
        memories = store.list_all()
    finally:
        store.close()

    if not memories:
        _write_line("No memories stored.", sys.stdout)
        return EXIT_OK

    for memory in memories:
        _write_line(_format_memory_line(memory), sys.stdout)
    return EXIT_OK


def _cmd_export_memories(settings: Settings) -> int:
    store = _open_store(settings, check_model=False)
    try:
        memories = store.list_all()
    finally:
        store.close()

    payload = [
        {
            "id": memory.id,
            "text": memory.text,
            "category": memory.category.value,
            "created_at": memory.created_at.isoformat(),
            "event_date": memory.event_date.isoformat() if memory.event_date is not None else None,
            "superseded_by": memory.superseded_by,
        }
        for memory in memories
    ]
    _write_line(json.dumps(payload, ensure_ascii=True), sys.stdout)
    return EXIT_OK


def _cmd_delete_memory(settings: Settings, memory_id: int) -> int:
    store = _open_store(settings)
    try:
        chain = store.versions(memory_id)
        if not chain:
            _write_line(f"Error: memory #{memory_id} not found.", sys.stderr)
            return EXIT_USAGE_ERROR

        _write_line("The following memories will be deleted:", sys.stdout)
        for memory in chain:
            _write_line(f"  {_format_memory_line(memory)}", sys.stdout)

        try:
            answer = input("Type 'yes' to delete: ")
        except EOFError:
            _write_line("Deletion cancelled.", sys.stdout)
            return EXIT_OK

        if answer.strip().lower() != "yes":
            _write_line("Deletion cancelled.", sys.stdout)
            return EXIT_OK

        deleted_ids = store.delete(memory_id)
        _write_line(f"Deleted {len(deleted_ids)} memory record(s).", sys.stdout)
        return EXIT_OK
    finally:
        store.close()


def _cmd_wipe_memories(settings: Settings) -> int:
    store = _open_store(settings, check_model=False)
    try:
        total = store.count()
        if total == 0:
            _write_line("No memories to delete.", sys.stdout)
            return EXIT_OK

        _write_line(f"This will permanently delete all {total} memory record(s).", sys.stdout)
        try:
            answer = input("Type 'wipe' to delete all memories: ")
        except EOFError:
            _write_line("Wipe cancelled.", sys.stdout)
            return EXIT_OK

        if answer.strip().lower() != "wipe":
            _write_line("Wipe cancelled.", sys.stdout)
            return EXIT_OK

        deleted = store.delete_all()
        _write_line(f"Deleted {deleted} memory record(s).", sys.stdout)
        return EXIT_OK
    finally:
        store.close()


def _run_chat(settings: Settings, request: str | None) -> int:
    store = _open_store(settings)
    try:
        today = date.today()
        profile = build_profile(
            store,
            max_facts=settings.max_profile_facts,
            max_chars=settings.max_memory_chars,
            max_per_category=settings.max_profile_facts_per_category,
            today=today,
        )
        registry = build_default_registry(settings, store)
        llm = build_llm_client(settings)
        agent = Agent(
            llm,
            registry,
            system_prompt=SYSTEM_PROMPT,
            max_iterations=settings.max_iterations,
            max_observation_chars=settings.max_observation_chars,
            max_history_turns=settings.max_history_turns,
            today=today,
            profile=profile,
        )

        if request is not None:
            answer = agent.run(request)
            _write_line(_clean_answer(answer), sys.stdout)
            return EXIT_OK

        while True:
            try:
                user_input = input("You: ")
            except EOFError:
                return EXIT_OK

            stripped = user_input.strip()
            if not stripped:
                continue
            if stripped.lower() in _EXIT_COMMANDS:
                return EXIT_OK

            try:
                answer = agent.run(stripped)
            except LLMError:
                _write_line("Error: LLM request failed.", sys.stderr)
                continue
            except MaxIterationsError as exc:
                _write_line(f"Error: {exc}", sys.stderr)
                continue

            _write_line(_clean_answer(answer), sys.stdout)
    finally:
        store.close()


def main(argv: list[str] | None = None) -> int:
    """Entry point for the study_buddy CLI."""
    args, exit_code = _parse_args(argv)
    if exit_code is not None or args is None:
        return exit_code if exit_code is not None else EXIT_USAGE_ERROR

    _configure_logging(args.verbose)
    require_llm = not (
        args.list_memories
        or args.export_memories
        or args.delete_memory is not None
        or args.wipe_memories
    )

    try:
        settings = load_settings(require_llm=require_llm)
        if args.list_memories:
            return _cmd_list_memories(settings)
        if args.export_memories:
            return _cmd_export_memories(settings)
        if args.delete_memory is not None:
            return _cmd_delete_memory(settings, args.delete_memory)
        if args.wipe_memories:
            return _cmd_wipe_memories(settings)
        return _run_chat(settings, args.request)
    except KeyboardInterrupt:
        _write_line("Interrupted.", sys.stderr)
        return EXIT_INTERRUPTED
    except ConfigError as exc:
        # ConfigError messages name settings and limits, never their values or paths.
        _write_line(f"Error: {exc}", sys.stderr)
        return EXIT_CONFIG_ERROR
    except LLMError:
        _write_line("Error: LLM request failed.", sys.stderr)
        return EXIT_LLM_ERROR
    except MaxIterationsError as exc:
        _write_line(f"Error: {exc}", sys.stderr)
        return EXIT_MAX_ITERATIONS
    except (MemoryStoreError, EmbeddingError):
        _write_line("Error: memory store operation failed.", sys.stderr)
        return EXIT_MEMORY_ERROR
    except Exception:
        if args.verbose >= 2:
            traceback.print_exc(file=sys.stderr)
        _write_line("Error: an unexpected error occurred.", sys.stderr)
        return 1
