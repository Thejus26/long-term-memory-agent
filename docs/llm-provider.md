# LLM Provider Notes (Gemini OpenAI-Compatible Endpoint)

Google's pages were read on **2026-12-28**. The `ai.google.dev` addresses redirected to the same
paths under `aistudio.google.com/docs/`, so those are the sources cited. The pages were read through
a fetch tool that extracts their text, not checked word for word in a browser. "Unverified" marks a
claim no page read that day confirms. Claims about this client come from its code and tests.

## Request

- `POST {LLM_BASE_URL}/chat/completions`; a trailing `/` on the base URL is stripped. Google's base
  URL is `https://generativelanguage.googleapis.com/v1beta/openai/`.
- `Authorization: Bearer <LLM_API_KEY>`.
- Tools use the OpenAI shape: `tools: [{"type": "function", "function": {"name", "description",
  "parameters"}}]`.
- OpenAI-library support is described as "still in beta".
- Source: <https://aistudio.google.com/docs/openai>.
- Client choices: the system text is the first message (`role: system`); `Accept-Encoding: identity`,
  and a reply in any other encoding is refused so it cannot expand past the size cap; redirects are
  never followed; lone surrogates become `?`.

## Reply

- The page above does **not** state the reply's JSON shape. The client assumes the Chat Completions
  shape, `choices[0].message` with `content` and `tool_calls[].{id, function.{name, arguments}}`
  (**unverified** for Gemini; the live smoke test, roadmap 5.5.1, will show).
- Only the first choice is read. A blank reply with no tool calls, or a tool call ID or name that is
  blank, over 128 characters, not UTF-8 encodable or (IDs) repeated, raises `APIError`.
- Argument text that is invalid, over 64 KiB, nested more than 32 levels, or holds a non-finite
  number stays a raw string for the registry to refuse.
- A reply over 5 MiB raises `APIError`.

## Thought signatures

- Gemini 3 and later require the signature to be passed back during function calling, "in the exact
  part where it was received"; otherwise the request fails (HTTP 400). With parallel calls only the
  first call carries one. Source: <https://aistudio.google.com/docs/thought-signatures>.
- The field name `tool_calls[].extra_content.google.thought_signature` is **unverified**: the page's
  OpenAI-compatibility section shows only native-API JSON. Project 04 recorded this field on
  2026-12-22 and its live run had a tool-result request accepted.
- The client replays the string unchanged with its own call. One that cannot be encoded is dropped.

## Model

- `.env.example` sets `MODEL_NAME=gemini-3.5-flash-lite`. It is listed as stable, supports function
  calling, and takes 1,048,576 input and 65,536 output tokens.
- Sources: <https://aistudio.google.com/docs/models/gemini-3.5-flash-lite>,
  <https://aistudio.google.com/docs/models> (which also says `gemini-2.5-flash` requests are routed
  to this model).

## Free-tier limits

- The model is free of charge on the free tier, but **no RPM, TPM or RPD figure** is published for
  it. Limits are per project, the daily one resets at midnight Pacific time, and actual capacity is
  not guaranteed. See your own limits at <https://aistudio.google.com/rate-limit>.
- Sources: <https://aistudio.google.com/docs/rate-limits>,
  <https://aistudio.google.com/docs/models/gemini-3.5-flash-lite>.

## Privacy terms (unpaid services)

Source: <https://aistudio.google.com/docs/terms>, effective 2026-03-23.

- Submitted content is used to "provide, improve, and develop Google products and services and
  machine learning technologies".
- Human reviewers may read, annotate and process API input and output.
- "Do not submit sensitive, confidential, or personal information to the Unpaid Services."
- Users must be 18 or older. API clients made available to users in the EEA, Switzerland or the UK
  may use only paid services.

This agent sends messages and recalled memories, which are facts about its user. On the free tier,
use made-up facts, or use a paid tier before entering real ones.

## Errors and retries

- Google says to retry 429, 408 and 5xx with exponential backoff and jitter, and not to retry client
  errors such as 400 or 403. `Retry-After` is not mentioned.
  Source: <https://aistudio.google.com/docs/troubleshooting>.
- The client follows the spec: it retries 429, 5xx and timeouts up to `LLM_MAX_RETRIES`, waiting
  `Retry-After` (seconds or HTTP date) or 1, 2, 4... s, capped at 10 s. It does not retry 408 and
  adds no jitter. Network errors other than timeouts are not retried.

## Worst-case wait

With the defaults (`LLM_TIMEOUT_SECONDS` 30, `LLM_MAX_RETRIES` 2):

- **Silent server:** about 30 s per attempt, so about 93 s in total (110 s if every retry is told to
  wait 10 s).
- **Slow server:** the timeout applies to connect, write and each read separately, not to the whole
  attempt. The body also has a 30 s wall-clock limit, counted from when the headers arrive, which a
  stalled read can overrun by one read timeout. One attempt can then take about 2 minutes and one
  call about 6 minutes.
- **Dripped headers:** no wall-clock limit, only the per-read timeout. A hard limit would need a
  watchdog thread, which is not built.

These bounds are per model call, before any agent-loop iterations. They are derived from the code,
not measured.
