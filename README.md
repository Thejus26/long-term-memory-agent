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

## Notes: what failed / what I learned
- (fill in as you build)

