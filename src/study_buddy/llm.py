"""OpenAI-compatible Gemini LLM client with strict parsing, timeouts, and retries."""

from __future__ import annotations

import json
import logging
import math
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any, Protocol

import httpx

from study_buddy.config import MAX_LLM_RESPONSE_BYTES, Settings
from study_buddy.errors import APIError, LLMError, LLMTimeoutError, RateLimitError
from study_buddy.models import LLMResponse, Message, ToolRequest, ToolSchema

_LOGGER = logging.getLogger(__name__)
_MAX_RETRY_DELAY_SECONDS = 10.0
_MAX_IDENTIFIER_CHARS = 128
_MAX_ARGUMENT_JSON_BYTES = 65_536
# Far below Python's recursion limit, so replaying accepted arguments can never overflow.
_MAX_ARGUMENT_DEPTH = 32
_MALFORMED = "Malformed LLM response body."


class LLMClient(Protocol):
    """Protocol implemented by real and fake LLM clients."""

    def send(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
        system: str,
    ) -> LLMResponse:
        """Send a conversation turn and return the normalized model response."""


def quiet_http_client_loggers() -> None:
    """Keep httpx and httpcore loggers at WARNING to avoid leaking request details."""
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


@dataclass(frozen=True)
class _Failure:
    """One failed attempt: the error to raise, and whether another attempt may help."""

    error: LLMError
    outcome: str
    retryable: bool = False
    retry_after: float | None = None


def _serialize_message(message: Message) -> dict[str, Any]:
    """Convert an internal Message into an OpenAI-compatible chat message dict."""
    if message.role == "tool":
        return {"role": "tool", "tool_call_id": message.tool_call_id, "content": message.content}

    payload: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.role == "assistant" and message.tool_requests:
        calls: list[dict[str, Any]] = []
        for request in message.tool_requests:
            arguments = request.arguments
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments, ensure_ascii=False)
            call: dict[str, Any] = {
                "id": request.id,
                "type": "function",
                "function": {"name": request.name, "arguments": arguments},
            }
            if request.thought_signature is not None:
                call["extra_content"] = {"google": {"thought_signature": request.thought_signature}}
            calls.append(call)
        payload["tool_calls"] = calls
    return payload


def _serialize_tool(tool: ToolSchema) -> dict[str, Any]:
    """Convert a ToolSchema into an OpenAI-compatible function tool definition."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


def _is_encodable(text: str) -> bool:
    """True if UTF-8 can encode the text (it holds no lone surrogate)."""
    return text.encode("utf-8", errors="ignore").decode("utf-8") == text


def _is_safe_identifier(value: object) -> bool:
    """True for a tool-call ID or name that is non-blank, short, and replayable unchanged."""
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= _MAX_IDENTIFIER_CHARS
        and _is_encodable(value)
    )


def _reject_constant(_token: str) -> Any:
    """Reject NaN, Infinity, and -Infinity, which JSON does not allow."""
    raise ValueError("non-finite number")


def _parse_finite_float(token: str) -> float:
    """Reject numbers such as 1e400 that overflow to infinity."""
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("non-finite number")
    return value


def _is_too_deep(value: object) -> bool:
    """True if containers nest deeper than the limit (iterative, so it cannot overflow)."""
    stack: list[tuple[object, int]] = [(value, 1)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, dict):
            children = list(item.values())
        elif isinstance(item, list):
            children = item
        else:
            continue
        if depth > _MAX_ARGUMENT_DEPTH:
            return True
        stack.extend((child, depth + 1) for child in children)
    return False


def _parse_arguments(raw_args: object) -> dict[str, Any] | str:
    """Parse tool-call arguments into a dict when safe, otherwise keep a raw string."""
    if not isinstance(raw_args, str):
        # Some providers send an object. Re-encode it so the same limits apply.
        encoded: str | None = None
        try:
            encoded = json.dumps(raw_args, ensure_ascii=False)
        except RecursionError:
            pass
        if encoded is None:
            raise APIError(_MALFORMED)
        raw_args = encoded
    if len(raw_args.encode("utf-8", errors="replace")) > _MAX_ARGUMENT_JSON_BYTES:
        return raw_args
    try:
        parsed = json.loads(
            raw_args, parse_constant=_reject_constant, parse_float=_parse_finite_float
        )
    except (ValueError, RecursionError):
        return raw_args
    if isinstance(parsed, dict) and not _is_too_deep(parsed):
        return parsed
    return raw_args


def _extract_thought_signature(call: Mapping[str, Any]) -> str | None:
    """Extract an optional Google thought signature from a tool call payload."""
    extra = call.get("extra_content")
    if not isinstance(extra, Mapping):
        return None
    google = extra.get("google")
    if not isinstance(google, Mapping):
        return None
    signature = google.get("thought_signature")
    # It must be replayed unchanged, so one that cannot be encoded is dropped, not altered.
    if isinstance(signature, str) and signature and _is_encodable(signature):
        return signature
    return None


def _parse_tool_call(call: object) -> ToolRequest:
    """Validate one tool call from a reply."""
    if not isinstance(call, Mapping):
        raise APIError(_MALFORMED)
    call_id = call.get("id")
    if not isinstance(call_id, str) or not _is_safe_identifier(call_id):
        raise APIError("Invalid tool call ID in LLM response.")
    function = call.get("function")
    if not isinstance(function, Mapping):
        raise APIError(_MALFORMED)
    name = function.get("name")
    if not isinstance(name, str) or not _is_safe_identifier(name):
        raise APIError(_MALFORMED)
    return ToolRequest(
        id=call_id,
        name=name,
        arguments=_parse_arguments(function.get("arguments", "")),
        thought_signature=_extract_thought_signature(call),
    )


def _parse_response_body(raw_bytes: bytes) -> LLMResponse:
    """Parse and validate a JSON response body from /chat/completions."""
    data: object = None
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (ValueError, RecursionError):
        # Raised below, outside this block: a JSONDecodeError holds the whole body.
        pass

    if not isinstance(data, Mapping):
        raise APIError(_MALFORMED)
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise APIError(_MALFORMED)
    first = choices[0]
    if not isinstance(first, Mapping):
        raise APIError(_MALFORMED)
    message = first.get("message")
    if not isinstance(message, Mapping):
        raise APIError(_MALFORMED)

    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise APIError(_MALFORMED)
    text = content or ""

    raw_tool_calls = message.get("tool_calls")
    if raw_tool_calls is not None and not isinstance(raw_tool_calls, list):
        raise APIError(_MALFORMED)
    requests = tuple(_parse_tool_call(call) for call in raw_tool_calls or [])
    if len({request.id for request in requests}) != len(requests):
        raise APIError("Duplicate tool call ID in LLM response.")

    if not text.strip() and not requests:
        raise APIError("Empty LLM response.")

    return LLMResponse(text=text, tool_requests=requests)


def _parse_retry_after(header_value: str | None) -> float | None:
    """Parse a Retry-After header (whole seconds or HTTP date) into a delay, or None."""
    if not header_value:
        return None
    stripped = header_value.strip()
    if stripped.isascii() and stripped.isdigit():
        return float(stripped)
    try:
        delay = parsedate_to_datetime(stripped).timestamp() - time.time()
    except (TypeError, ValueError, OverflowError, OSError):
        return None
    return max(0.0, delay)


def _retry_delay(attempt: int, retry_after: float | None) -> float:
    """Compute a capped delay after failed attempt number ``attempt`` (from 1)."""
    if retry_after is not None:
        return min(retry_after, _MAX_RETRY_DELAY_SECONDS)
    return min(float(2 ** (attempt - 1)), _MAX_RETRY_DELAY_SECONDS)


def _status_failure(status: int, retry_after_header: str | None) -> _Failure:
    """Map a non-200 status to the error to raise and its retry rule."""
    outcome = f"HTTP {status}"
    retry_after = _parse_retry_after(retry_after_header)
    if status == 429:
        error = RateLimitError("LLM rate limit exceeded (HTTP 429).")
        return _Failure(error, outcome, retryable=True, retry_after=retry_after)
    if status in (401, 403):
        return _Failure(APIError("authentication failed"), outcome)
    return _Failure(
        APIError(f"LLM API returned HTTP {status}."),
        outcome,
        retryable=500 <= status <= 599,
        retry_after=retry_after,
    )


class _GeminiLLMClient:
    """HTTP client targeting an OpenAI-compatible Gemini chat completions endpoint."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        max_response_bytes: int = MAX_LLM_RESPONSE_BYTES,
    ) -> None:
        self._api_key = settings.llm_api_key
        self._endpoint = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
        self._model = settings.model_name
        self._timeout = settings.llm_timeout_seconds
        self._max_retries = settings.llm_max_retries
        self._max_response_bytes = max_response_bytes
        self._sleep = sleep
        self._client = http_client or httpx.Client(timeout=self._timeout)

    def _read_bounded_body(self, response: httpx.Response) -> bytes:
        """Read the body within the size cap and a wall-clock deadline."""
        # The budget starts once the headers are in, so a slow model is not penalised.
        deadline = time.monotonic() + self._timeout
        chunks: list[bytes] = []
        total = 0
        # No chunk_size: httpx would hold data back until a chunk filled, and the
        # deadline and size checks would not run while a server dripped bytes.
        for chunk in response.iter_bytes():
            if time.monotonic() > deadline:
                raise LLMTimeoutError("LLM request timed out while reading response.")
            total += len(chunk)
            if total > self._max_response_bytes:
                raise APIError("LLM response exceeded maximum allowed size.")
            chunks.append(chunk)
        return b"".join(chunks)

    def _attempt(self, headers: Mapping[str, str], body: bytes) -> LLMResponse | _Failure:
        """Make one request.

        Failures are returned rather than raised so that no httpx exception, which can
        hold the URL and the key header, is ever attached to the error the caller sees.
        """
        try:
            with self._client.stream(
                "POST",
                self._endpoint,
                headers=headers,
                content=body,
                timeout=self._timeout,
                follow_redirects=False,
            ) as response:
                status = response.status_code
                if status != 200:
                    return _status_failure(status, response.headers.get("retry-after"))
                encoding = response.headers.get("content-encoding", "identity")
                if encoding.strip().lower() != "identity":
                    # httpx would expand it in memory before the size cap could act.
                    error = APIError("LLM response used an unsupported encoding.")
                    return _Failure(error, "compressed reply")
                return _parse_response_body(self._read_bounded_body(response))
        except httpx.TimeoutException as exc:
            error_name = type(exc).__name__
            return _Failure(LLMTimeoutError("LLM request timed out."), error_name, retryable=True)
        except LLMTimeoutError as exc:
            return _Failure(exc, "slow body", retryable=True)
        except APIError as exc:
            return _Failure(exc, "unusable reply")
        except (httpx.RequestError, httpx.InvalidURL) as exc:
            error = APIError("LLM request failed due to a network error.")
            return _Failure(error, type(exc).__name__)

    def send(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
        system: str,
    ) -> LLMResponse:
        """Send messages and tool schemas to the LLM endpoint with bounded retries."""
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                *(_serialize_message(m) for m in messages),
            ],
        }
        if tools:
            payload["tools"] = [_serialize_tool(t) for t in tools]
        # "replace" turns lone surrogates anywhere in the request into "?".
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8", errors="replace")
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept-Encoding": "identity",
        }

        attempts = self._max_retries + 1
        attempt = 0
        while True:
            attempt += 1
            start = time.monotonic()
            result = self._attempt(headers, body)
            elapsed = time.monotonic() - start
            if isinstance(result, LLMResponse):
                _LOGGER.info("LLM attempt %d/%d ok in %.3fs", attempt, attempts, elapsed)
                return result
            _LOGGER.warning(
                "LLM attempt %d/%d failed (%s) in %.3fs",
                attempt,
                attempts,
                result.outcome,
                elapsed,
            )
            if not result.retryable or attempt >= attempts:
                raise result.error
            delay = _retry_delay(attempt, result.retry_after)
            _LOGGER.warning("Retrying LLM request in %.2fs.", delay)
            self._sleep(delay)


def build_llm_client(
    settings: Settings,
    http_client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> LLMClient:
    """Create a configured Gemini-compatible LLMClient."""
    return _GeminiLLMClient(settings, http_client=http_client, sleep=sleep)
