# 20. LLM Client

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.1 (subtasks 4.1.1 to 4.1.5)
- **Branch**: `feature/llm-client`
- **Estimate**: 10 h
- **Status**: Not started

## 1. Overview

This task builds `llm.py`: an `LLMClient` protocol and a `httpx` client for Gemini's OpenAI-compatible endpoint. It starts from project 04's client and tests.

Business value: the agent can talk to a real model, and provider failures cannot leak your key or your memories.

Relation to the roadmap: first task of Sprint 4. It needs specs 02 and 03. The agent (spec 21) and the live runs (roadmap task 5.5) use it.

## 2. Goals and Non-Goals

**Goals**
- A replaceable protocol that `FakeLLM` satisfies.
- Tool calls and Gemini thought signatures pass through correctly.
- Bounded time, size and retries.
- Errors that hold no key, URL, header or message text.

**Non-goals**
- The agent loop (spec 21).
- Streaming replies or token counting.
- Choosing a different provider (Gemini is decided).
- A live smoke test (roadmap subtask 5.5.1).

## 3. Functional Requirements

**Research (subtask 4.1.1)**

1. `docs/llm-provider.md` records, with sources and dates: the request and reply shapes, thought signatures, the model name, free-tier limits and the privacy terms.
2. `httpx` is pinned in `requirements.txt`.

**Request (subtask 4.1.2)**

3. `LLMClient.send(messages, tools, system)` returns an `LLMResponse`.
4. The request is `POST {LLM_BASE_URL}/chat/completions` with a bearer key and `Accept-Encoding: identity`. Redirects are not followed.
5. `system` is sent as the system message. A thought signature is replayed unchanged with its own tool call.
6. Characters that UTF-8 cannot encode are replaced before sending.
7. `build_llm_client(settings)` builds the client. A test can pass its own HTTP client and sleep function.

**Reply (subtask 4.1.3)**

8. Text and tool requests are read from the first choice. Invalid argument JSON stays a raw string.
9. A malformed body, an empty reply, duplicate or oversized tool call IDs raise `APIError`.

**Failures (subtask 4.1.4)**

10. 429 raises `RateLimitError`, a timeout raises `LLMTimeoutError`, 401 and 403 raise `APIError("authentication failed")`, other statuses raise `APIError` naming the status.
11. 429, 5xx and timeouts are retried up to `LLM_MAX_RETRIES`, with backoff or `Retry-After`, capped at 10 s.
12. A reply over 5 MiB raises `APIError`. The limit is a constant in `config.py` (inferred).
13. A raised error never chains the `httpx` exception.
14. The `httpx` and `httpcore` loggers are kept at WARNING by a function the CLI calls.

**Tests (subtask 4.1.5)**

15. `tests/test_llm.py` uses `httpx.MockTransport` and covers: request shape, signature replay, text, tool and malformed replies, each status, timeout, retry exhaustion, `Retry-After`, oversize, a redirect, and no key, header or message text in logs or errors.

## 4. Non-Functional Requirements

- **Privacy**: only the messages, tool schemas and system text are sent.
- **Boundedness**: every attempt has a timeout and every retry loop an end.
- **Isolation**: tests use no network.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Tool request**
- Given a reply asking for `search_memory`
- When it is parsed
- Then the request holds the name, arguments and signature.

**US-2: Rate limited**
- Given two 429 replies then a success
- When `send` runs
- Then it waits and returns the reply.

**US-3: Bad key**
- Given a 401
- When `send` runs
- Then `APIError` is raised at once without the key.

## 6. Dependencies

- Spec 02: `Settings` and errors. Spec 03: the message types and `FakeLLM`.
- Libraries: `httpx`, standard library.
- External: a Gemini API key for real use. Project 04's `llm.py` as the starting point.

## 7. Data Model and Key Entities

A response size constant. Files: `src/study_buddy/llm.py`, `tests/test_llm.py`, `docs/llm-provider.md`, and changes to `requirements.txt` and `config.py`.

## 8. Interface Contracts

```python
class LLMClient(Protocol):
    def send(
        self, messages: Sequence[Message], tools: Sequence[ToolSchema], system: str
    ) -> LLMResponse: ...  # raises APIError, RateLimitError, LLMTimeoutError


def build_llm_client(
    settings: Settings,
    http_client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> LLMClient: ...
```

## 9. Edge Cases and Error Handling

- **Slow body**: a wall-clock deadline ends it and it counts as a timeout.
- **Huge or deeply nested arguments, `NaN`**: kept as a raw string, refused later by the registry.
- **Proxy variables**: `httpx` obeys them, so the key passes through the proxy. Recorded in `README.md`.
- **Free-tier limit reached**: `RateLimitError` after the retries.
- **Worst-case wait**: several minutes with a very slow server. Recorded in `docs/llm-provider.md`.

## 10. Open Questions and Assumptions

- **Open** (spec 02): the recommendation is to require the API key here, not at startup.
- **Contradiction flagged**: spec 02 lists no response size constant, but the copied client needs one.
- **Note**: `send(messages, tools, system)` matches project 04 and the signature spec 03 assumed.
- **Open** (roadmap question 6): the model name is confirmed by requirement 1.

## 11. Milestones

1. **M1** (2 h): research notes and pin (4.1.1).
2. **M2** (2 h): protocol and request (4.1.2).
3. **M3** (2 h): reply parsing (4.1.3).
4. **M4** (2.5 h): failures and retries (4.1.4).
5. **M5** (1.5 h): tests (4.1.5).
