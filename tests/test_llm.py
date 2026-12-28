"""Offline unit tests for study_buddy.llm using httpx.MockTransport."""

from __future__ import annotations

import gzip
import json
import logging
import traceback
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest

from study_buddy.config import MAX_LLM_RESPONSE_BYTES, Settings
from study_buddy.errors import APIError, LLMTimeoutError, RateLimitError
from study_buddy.llm import LLMClient, build_llm_client, quiet_http_client_loggers
from study_buddy.models import Message, ToolRequest, ToolSchema
from tests.fakes import FakeLLM


def _make_settings(
    *,
    api_key: str = "test-secret-key-xyz",
    base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/",
    model_name: str = "gemini-3.5-flash-lite",
    timeout: float = 30.0,
    max_retries: int = 2,
) -> Settings:
    return Settings(
        llm_api_key=api_key,
        llm_base_url=base_url,
        model_name=model_name,
        llm_timeout_seconds=timeout,
        llm_max_retries=max_retries,
    )


def _json_response(payload: dict[str, Any], status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        headers={"content-type": "application/json"},
        content=json.dumps(payload).encode("utf-8"),
    )


def _tool_schema() -> ToolSchema:
    return ToolSchema(
        name="save_memory",
        description="Save a fact about the user.",
        parameters={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
    )


def test_fake_llm_satisfies_protocol() -> None:
    fake: LLMClient = FakeLLM([])
    assert hasattr(fake, "send")


def test_quiet_http_client_loggers_sets_warning() -> None:
    logging.getLogger("httpx").setLevel(logging.INFO)
    logging.getLogger("httpcore").setLevel(logging.DEBUG)
    quiet_http_client_loggers()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_request_shape_signature_replay_and_surrogates() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return _json_response(
            {"choices": [{"message": {"role": "assistant", "content": "Hello back!"}}]}
        )

    client = build_llm_client(
        _make_settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    messages = [
        Message(role="user", content="hi \ud800 there"),
        Message(
            role="assistant",
            content="",
            tool_requests=(
                ToolRequest(
                    id="call_1",
                    name="save_memory",
                    arguments={"text": "Exam Friday"},
                    thought_signature="sig-abc-123",
                ),
            ),
        ),
        Message(role="tool", content="Saved memory 1 (exam_date).", tool_call_id="call_1"),
    ]
    result = client.send(messages, [_tool_schema()], system="You are a study buddy.")
    assert result.text == "Hello back!"
    assert result.tool_requests == ()

    assert len(captured) == 1
    req = captured[0]
    assert req.method == "POST"
    assert (
        str(req.url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    )
    assert req.headers["authorization"] == "Bearer test-secret-key-xyz"
    assert req.headers["accept-encoding"] == "identity"

    body = json.loads(req.content.decode("utf-8"))
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["messages"][0] == {"role": "system", "content": "You are a study buddy."}
    assert body["messages"][1]["content"] == "hi ? there"
    tool_call = body["messages"][2]["tool_calls"][0]
    assert tool_call["extra_content"] == {"google": {"thought_signature": "sig-abc-123"}}
    assert body["tools"][0]["function"]["name"] == "save_memory"


def test_tool_call_reply_and_invalid_argument_json_kept_raw() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return _json_response(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "c1",
                                    "type": "function",
                                    "function": {
                                        "name": "save_memory",
                                        "arguments": '{"text": "ok"}',
                                    },
                                    "extra_content": {"google": {"thought_signature": "sig-xyz"}},
                                },
                                {
                                    "id": "c2",
                                    "type": "function",
                                    "function": {
                                        "name": "save_memory",
                                        "arguments": "{not valid json",
                                    },
                                },
                                {
                                    "id": "c3",
                                    "type": "function",
                                    "function": {
                                        "name": "save_memory",
                                        "arguments": '{"x": NaN}',
                                    },
                                },
                            ],
                        }
                    }
                ]
            }
        )

    client = build_llm_client(
        _make_settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    resp = client.send([Message(role="user", content="hi")], [_tool_schema()], system="sys")
    assert resp.text == ""
    assert len(resp.tool_requests) == 3
    assert resp.tool_requests[0].arguments == {"text": "ok"}
    assert resp.tool_requests[0].thought_signature == "sig-xyz"
    assert resp.tool_requests[1].arguments == "{not valid json"
    assert resp.tool_requests[2].arguments == '{"x": NaN}'


@pytest.mark.parametrize(
    "raw_body",
    [
        b"not json",
        b"{}",
        json.dumps({"choices": []}).encode("utf-8"),
        json.dumps({"choices": [{"message": {"content": ""}}]}).encode("utf-8"),
        json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {"id": "dup", "function": {"name": "a", "arguments": "{}"}},
                                {"id": "dup", "function": {"name": "b", "arguments": "{}"}},
                            ]
                        }
                    }
                ]
            }
        ).encode("utf-8"),
        json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {"id": "x" * 129, "function": {"name": "a", "arguments": "{}"}},
                            ]
                        }
                    }
                ]
            }
        ).encode("utf-8"),
    ],
)
def test_malformed_empty_duplicate_and_oversized_ids_raise(raw_body: bytes) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, content=raw_body)

    client = build_llm_client(
        _make_settings(max_retries=0),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(APIError):
        client.send([Message(role="user", content="secret msg")], [], system="sys")


def test_auth_error_401_and_403_not_retried_and_no_key_leak() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code=401, content=b"bad key test-secret-key-xyz")

    client = build_llm_client(
        _make_settings(max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(APIError, match="authentication failed") as exc_info:
        client.send([Message(role="user", content="secret msg")], [], system="sys")
    assert calls == 1
    assert "test-secret-key-xyz" not in str(exc_info.value)
    assert exc_info.value.__cause__ is None


def test_two_429_then_success_and_retry_after_capped() -> None:
    sleeps: list[float] = []
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls <= 2:
            return httpx.Response(status_code=429, headers={"retry-after": "60"})
        return _json_response({"choices": [{"message": {"content": "Recovered"}}]})

    client = build_llm_client(
        _make_settings(max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    resp = client.send([Message(role="user", content="hi")], [], system="sys")
    assert resp.text == "Recovered"
    assert calls == 3
    assert sleeps == [10.0, 10.0]


def test_429_exhaustion_raises_rate_limit_error() -> None:
    sleeps: list[float] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=429)

    client = build_llm_client(
        _make_settings(max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    with pytest.raises(RateLimitError):
        client.send([Message(role="user", content="hi")], [], system="sys")
    assert sleeps == [1.0, 2.0]


def test_500_retried_and_raises_with_status() -> None:
    sleeps: list[float] = []
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code=503)

    client = build_llm_client(
        _make_settings(max_retries=1),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    with pytest.raises(APIError, match="503"):
        client.send([Message(role="user", content="hi")], [], system="sys")
    assert calls == 2
    assert sleeps == [1.0]


def test_redirect_not_followed() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            status_code=302,
            headers={"location": "https://evil.example/steal"},
        )

    client = build_llm_client(
        _make_settings(max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False),
    )
    with pytest.raises(APIError, match="302"):
        client.send([Message(role="user", content="hi")], [], system="sys")
    assert calls == 1


def test_timeout_retried_and_raises_without_chaining() -> None:
    sleeps: list[float] = []
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timed out with test-secret-key-xyz")

    client = build_llm_client(
        _make_settings(max_retries=1),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    with pytest.raises(LLMTimeoutError) as exc_info:
        client.send([Message(role="user", content="hi")], [], system="sys")
    assert calls == 2
    assert sleeps == [1.0]
    assert exc_info.value.__cause__ is None
    assert "test-secret-key-xyz" not in str(exc_info.value)


def test_oversize_response_raises_without_retry() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code=200, content=b"a" * (MAX_LLM_RESPONSE_BYTES + 1))

    client = build_llm_client(
        _make_settings(max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(APIError, match="maximum allowed size"):
        client.send([Message(role="user", content="hi")], [], system="sys")
    assert calls == 1


_OK = {"choices": [{"message": {"content": "good"}}]}
_HI = [Message(role="user", content="hi")]


def _client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    max_retries: int = 0,
    sleeps: list[float] | None = None,
    base_url: str = "https://llm.example/v1",
) -> LLMClient:
    recorded: list[float] = [] if sleeps is None else sleeps
    return build_llm_client(
        _make_settings(max_retries=max_retries, base_url=base_url),
        http_client=httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True),
        sleep=recorded.append,
    )


def _reply(message: dict[str, Any]) -> Callable[[httpx.Request], httpx.Response]:
    return lambda _request: _json_response({"choices": [{"message": message}]})


def _call(call_id: str = "c1", name: str = "save_memory", arguments: Any = "{}") -> dict[str, Any]:
    return {"id": call_id, "function": {"name": name, "arguments": arguments}}


class _Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 0.0
        monkeypatch.setattr("study_buddy.llm.time.monotonic", lambda: self.now)


class _Drip(httpx.SyncByteStream):
    def __init__(self, clock: _Clock) -> None:
        self.clock = clock
        self.pulled = 0

    def __iter__(self) -> Iterator[bytes]:
        for _ in range(100):
            self.pulled += 1
            self.clock.now += 20.0
            yield b" "


def test_dripped_body_hits_the_deadline_and_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = _Clock(monkeypatch)
    streams: list[_Drip] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        streams.append(_Drip(clock))
        return httpx.Response(200, stream=streams[-1])

    with pytest.raises(LLMTimeoutError):
        _client(handler, max_retries=1).send(_HI, [], "sys")
    assert [stream.pulled for stream in streams] == [2, 2]


def test_slow_headers_do_not_spend_the_body_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = _Clock(monkeypatch)

    def handler(_request: httpx.Request) -> httpx.Response:
        clock.now += 31.0
        return _json_response(_OK)

    assert _client(handler).send(_HI, [], "sys").text == "good"


@pytest.mark.parametrize(
    "arguments",
    [
        '{"a": ' + "[" * 600 + "]" * 600 + "}",
        '{"x": 1e400}',
        '{"x": "' + "y" * 70_000 + '"}',
    ],
    ids=["deeply-nested", "overflowing-number", "huge"],
)
def test_unsafe_arguments_stay_raw_and_replay(arguments: str) -> None:
    client = _client(_reply({"tool_calls": [_call(arguments=arguments)]}))
    reply = client.send(_HI, [], "sys")
    assert reply.tool_requests[0].arguments == arguments

    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return _json_response(_OK)

    history = [
        *_HI,
        Message(role="assistant", content="", tool_requests=reply.tool_requests),
        Message(role="tool", content="Error: bad \udcff", tool_call_id="c1"),
    ]
    _client(handler).send(history, [], "sys")
    sent = json.loads(captured[0].content)["messages"]
    assert sent[2]["tool_calls"][0]["id"] == "c1"
    assert sent[2]["tool_calls"][0]["function"] == {"name": "save_memory", "arguments": arguments}
    assert sent[3] == {"role": "tool", "tool_call_id": "c1", "content": "Error: bad ?"}


@pytest.mark.parametrize(
    "arguments",
    [{"x": float("nan")}, None, [1]],
    ids=["nan-object", "null", "list"],
)
def test_non_string_arguments_follow_the_same_rules(arguments: Any) -> None:
    client = _client(_reply({"tool_calls": [_call(arguments=arguments)]}))
    parsed = client.send(_HI, [], "sys").tool_requests[0].arguments
    assert parsed == json.dumps(arguments)


def test_dict_arguments_are_parsed_and_replayed() -> None:
    client = _client(_reply({"tool_calls": [_call(arguments={"text": "ok"})]}))
    assert client.send(_HI, [], "sys").tool_requests[0].arguments == {"text": "ok"}


@pytest.mark.parametrize(
    "message",
    [
        {"content": "  \n"},
        {"tool_calls": [_call(call_id="  ")]},
        {"tool_calls": [_call(call_id="a\ud800")]},
        {"tool_calls": [_call(name="n" * 129)]},
        {"tool_calls": [_call(name="  ")]},
    ],
    ids=["blank-text", "blank-id", "surrogate-id", "long-name", "blank-name"],
)
def test_blank_or_unsafe_replies_raise(message: dict[str, Any]) -> None:
    with pytest.raises(APIError):
        _client(_reply(message)).send(_HI, [], "sys")


def test_unencodable_thought_signature_is_dropped_not_altered() -> None:
    call = _call() | {"extra_content": {"google": {"thought_signature": "s\ud800"}}}
    reply = _client(_reply({"tool_calls": [call]})).send(_HI, [], "sys")
    assert reply.tool_requests[0].thought_signature is None


def test_only_the_first_choice_is_read() -> None:
    payload = {"choices": [{"message": {"content": "one"}}, {"message": {"content": "two"}}]}
    assert _client(lambda _r: _json_response(payload)).send(_HI, [], "sys").text == "one"


@pytest.mark.parametrize(
    ("header", "delay"),
    [
        ("3", 3.0),
        ("60", 10.0),
        ("Wed, 21 Oct 2015 07:28:00 GMT", 0.0),
        ("Fri, 21 Oct 2095 07:28:00 GMT", 10.0),
        ("Wed, 21 Oct 99999999999999999999 07:28:00 GMT", 1.0),
        ("nan", 1.0),
        ("soon", 1.0),
    ],
)
@pytest.mark.parametrize("status", [429, 503])
def test_retry_after(status: int, header: str, delay: float) -> None:
    replies = iter([httpx.Response(status, headers={"retry-after": header}), _json_response(_OK)])
    sleeps: list[float] = []
    client = _client(lambda _r: next(replies), max_retries=1, sleeps=sleeps)
    assert client.send(_HI, [], "sys").text == "good"
    assert sleeps == [delay]


def test_backoff_is_capped() -> None:
    sleeps: list[float] = []
    client = _client(lambda _r: httpx.Response(500), max_retries=5, sleeps=sleeps)
    with pytest.raises(APIError, match="500"):
        client.send(_HI, [], "sys")
    assert sleeps == [1.0, 2.0, 4.0, 8.0, 10.0]


@pytest.mark.parametrize(("status", "match"), [(400, "400"), (403, "authentication failed")])
def test_client_errors_are_not_retried(status: int, match: str) -> None:
    sleeps: list[float] = []
    client = _client(lambda _r: httpx.Response(status), max_retries=2, sleeps=sleeps)
    with pytest.raises(APIError, match=match):
        client.send(_HI, [], "sys")
    assert sleeps == []


def test_compressed_reply_is_refused() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-encoding": "gzip"},
            content=gzip.compress(json.dumps(_OK).encode()),
        )

    with pytest.raises(APIError, match="encoding"):
        _client(handler).send(_HI, [], "sys")


def _raising(error: type[httpx.RequestError]) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error(f"{request.url} {request.headers['authorization']}", request=request)

    return handler


@pytest.mark.parametrize(
    ("handler", "error"),
    [
        (lambda _r: httpx.Response(401, content=b"SENTINEL-BODY"), APIError),
        (lambda _r: httpx.Response(400, content=b"SENTINEL-BODY"), APIError),
        (lambda _r: httpx.Response(429, content=b"SENTINEL-BODY"), RateLimitError),
        (lambda _r: httpx.Response(500, content=b"SENTINEL-BODY"), APIError),
        (lambda _r: httpx.Response(200, content=b"SENTINEL-BODY"), APIError),
        (lambda _r: httpx.Response(302, headers={"location": "https://SENTINEL-HOP"}), APIError),
        (_raising(httpx.ReadTimeout), LLMTimeoutError),
        (_raising(httpx.ConnectError), APIError),
    ],
    ids=["401", "400", "429", "500", "bad-body", "redirect", "timeout", "network"],
)
def test_no_leak_in_errors_chains_tracebacks_or_logs(
    handler: Callable[[httpx.Request], httpx.Response],
    error: type[Exception],
    caplog: pytest.LogCaptureFixture,
) -> None:
    quiet_http_client_loggers()
    caplog.set_level(logging.DEBUG)
    client = _client(handler, max_retries=1, base_url="https://sentinel-host.example/v1")
    with pytest.raises(error) as exc_info:
        client.send([Message(role="user", content="SENTINEL-PROMPT")], [], "SENTINEL-SYSTEM")

    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    exposed = "".join(traceback.format_exception(exc_info.type, exc_info.value, exc_info.tb))
    # Traceback source lines of this test quote the sentinels, so check the message and logs.
    exposed = f"{exc_info.value!r}\n{caplog.text}\n{exposed.splitlines()[-1]}"
    for secret in ("test-secret-key-xyz", "Bearer", "SENTINEL", "sentinel-host"):
        assert secret not in exposed
    assert "LLM attempt 1/2 failed" in caplog.text


def test_success_logs_one_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="study_buddy.llm")
    _client(_reply({"content": "good"})).send(_HI, [], "sys")
    assert [r.getMessage()[:19] for r in caplog.records] == ["LLM attempt 1/1 ok "]
