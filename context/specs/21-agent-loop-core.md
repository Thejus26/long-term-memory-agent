# 21. Agent Loop Core and Dispatch

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.2 (subtasks 4.2.1 to 4.2.5)
- **Branch**: `feature/agent-loop-core`
- **Estimate**: 8 h
- **Status**: Not started

## 1. Overview

This task builds `agent.py`: the loop that sends the conversation to the model, runs the tools it asks for and returns the final answer, with the startup profile in the first user message.

Business value: this is where the model decides to save or search.

Relation to the roadmap: second task of Sprint 4. It needs specs 20 and 14. Specs 22 to 26 extend it, and the CLI (roadmap task 5.2) runs it.

## 2. Goals and Non-Goals

**Goals**
- Direct answers and tool calls both work.
- The history is always valid.
- The profile reaches the model in the user role only.

**Non-goals**
- Guards and error observations (spec 22), truncation (23) and logging (24).
- Today's date (spec 25) and the history cap (26).
- The system prompt wording (roadmap task 5.1).
- Saving the chat between sessions.

## 3. Functional Requirements

**Core (subtask 4.2.1)**

1. `Agent` takes an `LLMClient`, a `ToolRegistry`, a system prompt, the limits and an optional profile block.
2. An empty system prompt or a limit below 1 raises `ValueError`.
3. `run(user_input)` returns the reply text when it has no tool request. Blank input raises `ValueError`.
4. `history` is a read-only snapshot.

**Dispatch (subtask 4.2.2)**

5. For a reply with tool requests, the history gains the assistant turn, then one result per request with the same ID, in the same order, before the next model call.
6. The turn and its results are added together, after the tools ran (inferred, as project 04 does), so an interrupted tool leaves no half turn.

**Several calls (subtask 4.2.3)**

7. All requests in one reply run one after another, and the loop continues over several replies.
8. `run` calls `registry.start_turn()` once for each user message.

**Profile (subtask 4.2.4)**

9. When there is a profile block, the first user message sent to the model starts with it. It is never in `system`.
10. It is added to the request when sending, not stored in `history` (inferred), so it appears once and survives rollback and trimming.
11. Without a block, messages are sent unchanged.

**Tests (subtask 4.2.5)**

12. `tests/test_agent.py` covers: a direct answer, one call, several in one reply, several replies in a row, search then save with `replaces_id` then answer, the profile's place with two turns, no profile, and `assert_history_valid` after each.

## 4. Non-Functional Requirements

- **Safety**: tool output goes only into tool messages.
- **Isolation**: tests use `FakeLLM` and test tools.
- **Least privilege**: the agent imports no tool module, store or config.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Direct answer**
- Given a greeting
- When the model replies with text only
- Then it is returned and no tool runs.

**US-2: Update a fact**
- Given a moved exam date
- When the model searches, saves with `replaces_id`, then answers
- Then both calls have matching results in the history.

**US-3: Profile once**
- Given a profile block and two messages
- When both run
- Then only the first user message carries the block.

## 6. Dependencies

- Spec 20: `LLMClient`. Spec 14: `ToolRegistry`.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

The `Agent` class and its history. Files: `src/study_buddy/agent.py`, `tests/test_agent.py`.

## 8. Interface Contracts

```python
class Agent:
    def __init__(
        self,
        llm: LLMClient,
        registry: ToolRegistry,
        *,
        system_prompt: str,
        max_iterations: int,
        max_observation_chars: int,
        profile: str | None = None,
    ) -> None: ...

    @property
    def history(self) -> tuple[Message, ...]: ...

    def run(self, user_input: str) -> str: ...
```

## 9. Edge Cases and Error Handling

- **Text and tool requests together**: both are kept and the loop continues.
- **A tool saves, then a later step fails**: the memory stays saved. See spec 22.
- **Profile holding injected text**: stays in the user message as labelled data.
- **Same tool twice in one reply**: both run and count toward the save limit.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: subtask 4.2.2 and `coding-standards.md` say the assistant turn is appended first. The order in the history is as stated, but both are appended after the tools run (requirement 6).
- **Assumption**: requirement 10. Project 04's loop stored nothing extra, and this keeps trimming in spec 26 simple.
- **Assumption**: `SYSTEM_PROMPT` is passed in until roadmap task 5.1 writes it in `agent.py`.

## 11. Milestones

1. **M1** (1.5 h): no-tool path (4.2.1).
2. **M2** (2 h): dispatch (4.2.2).
3. **M3** (1.5 h): several calls and turns (4.2.3).
4. **M4** (1.5 h): profile placement (4.2.4).
5. **M5** (1.5 h): tests (4.2.5).
