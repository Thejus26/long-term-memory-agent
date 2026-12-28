# 05. Agent with long-term memory

**Level:** Intermediate

## Goal
A study buddy or journaling agent that stores facts about you (vector DB or SQLite) and recalls them across sessions.

## You'll learn
Deciding what to remember, how to retrieve it, and when to forget.

## Known limits
- A relative `MEMORY_DB` (including the default `data/memory.db`) is resolved against the current folder. Running the app from another folder uses a different database.
- Text cleaning and log sanitization remove zero-width joiners (Unicode category `Cf`), which changes how some emoji and scripts (including Indian scripts) are shaped.
- The default embedding model (`BAAI/bge-small-en-v1.5`) is English only.
- Some scripts (for example Korean) can exceed the model's 512-token limit within 500 characters; the rest is cut.
- With no network and no cached model, each embedding attempt waits about 40 seconds before failing.
- Supported Python is 3.10 to 3.13: the pinned `numpy` does not work with `fastembed` on 3.14.
- Backups of `data/` still hold deleted facts (only the active database file overwrites deleted rows).
- `httpx` obeys system proxy environment variables (`HTTP_PROXY`, `HTTPS_PROXY`, etc.), so the LLM API key and request content pass through any configured proxy.
- The never-store filter (`study_buddy.privacy.find_sensitive`) is best-effort and only controls what is stored (what you type still goes to the LLM provider). It detects API keys with the `sk-`, `gsk_`, `AIza` and `ghp_` prefixes, private key blocks, passwords and PINs written with a value, card numbers that pass the Luhn check, and a few first-person health statements. Known gaps: disguised, split or encoded secrets; other key formats; non-English text; ID numbers; and sensitive sentences outside its short lists. It can also refuse harmless text, such as "my password is long" or a random number that passes the Luhn check.
- Only the latest `MAX_HISTORY_TURNS` (default 10) user turns are sent to the model. A fact mentioned in an older, dropped turn and never saved to memory is lost.

## Notes: what failed / what I learned
- (fill in as you build)

