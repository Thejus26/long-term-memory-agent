# 05. Agent with long-term memory

**Level:** Intermediate

## Goal
A study buddy or journaling agent that stores facts about you (vector DB or SQLite) and recalls them across sessions.

## You'll learn
Deciding what to remember, how to retrieve it, and when to forget.

## Known limits
- A relative `MEMORY_DB` (including the default `data/memory.db`) is resolved against the current folder. Running the app from another folder uses a different database.
- Text cleaning and log sanitization remove zero-width joiners (Unicode category `Cf`), which changes how some emoji and scripts (including Indian scripts) are shaped.

## Notes: what failed / what I learned
- (fill in as you build)

