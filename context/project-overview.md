# Project Overview: 05. Agent with long-term memory

- **Level:** Intermediate
- **Status:** In progress
- **Part of:** Agentic AI Learning Projects (see `../../README.md`)

## Purpose
Learn how an agent can persist and recall information across sessions: deciding what is worth remembering, how to get it back at the right moment, and what to do when it goes out of date.

## Goal
Build a **study buddy** that remembers facts about you (topics you are studying, weak spots, exam dates, preferences) and recalls them in later sessions.

For example: on Monday you say "My physics exam is on 14 January and I keep mixing up torque and momentum." The agent saves two facts. On Thursday, in a new session, you ask "What should I revise today?" It already knows the exam date from the profile loaded at startup, searches memory for your weak spots, and suggests torque and momentum. If you then say the exam moved to 21 January, it saves the new date and marks the old one as replaced, so it never quotes the old date again.

## What you'll learn
- Deciding what to remember (the model chooses, through a tool)
- Two ways to recall: facts loaded at session start, and search on demand
- How to retrieve by meaning with embeddings
- When to forget: superseding outdated facts, and letting the user delete them
- Treating remembered text as untrusted data, not instructions

## Scope
**In scope**
- Memory write path: a `save_memory` tool the agent calls during the chat, with an exam's real date (`event_date`, `YYYY-MM-DD`) required for `exam_date` facts
- Memory read path: a small profile of key facts loaded at session start (with today's date given to the model, and past exams marked "(past)" but kept), plus a `search_memory` tool
- Updating: a newer fact supersedes an older one; the old row is kept, reported to the model as outdated when replaced, and never recalled
- User control: CLI commands to list memories, export them as JSON to standard output (`--export-memories`, without embeddings), permanently delete one, or wipe all memories (`--wipe-memories`), deleting one after a confirmation prompt and wiping all only after a typed confirmation word
- A rule that secrets and sensitive personal details are never saved
- Persistence across separate sessions in SQLite, with local embeddings
- Caps on the number and size of memories passed to the model, on saves per turn, and on chat history (`MAX_HISTORY_TURNS`, default 10 user turns sent to the model)
- Graceful handling of failed calls (no memories yet, no hits, database errors, embedding and LLM API errors)

**Out of scope**
- Document RAG (project 04) and multi-agent coordination
- A tool that lets the model delete memories, automatic expiry, or a second "extract memories" LLM pass
- A journaling use case
- Any file, shell, network or other capability beyond the two memory tools
- Agent frameworks (LangGraph, CrewAI, LangChain, LlamaIndex, etc.)
- Web or GUI, voice, multiple users, sync, quizzes, study-plan generation, editing a fact, restoring a replaced fact, and a memory on/off comparison

## Stack
- Python 3.10+, hand-written tool-calling loop in `src/study_buddy/` (no agent framework), reusing the loop from project 01
- LLM provider: Google Gemini through its OpenAI-compatible endpoint, called with `httpx`. Starting model `gemini-3.5-flash-lite`, the one project 04 ran live on 2026-12-22. Gemini tool calls carry a thought signature that must be sent back unchanged (see `../04-agentic-rag/docs/llm-provider.md`)
- Embedding model: local `fastembed` with `BAAI/bge-small-en-v1.5`, so embedding sends nothing off the machine
- Memory store: stdlib `sqlite3` + `numpy`, one database file
- Tool argument validation with `jsonschema`
- Runtime dependencies in `requirements.txt`, dev dependencies in `requirements-dev.txt`; versions are pinned when each package is first added
- A git-ignored `data/` folder for manual runs; pytest `tmp_path` databases with a fake embedder for offline tests

> **Privacy:** Gemini's free tier uses submitted content to improve Google's products. Your messages and any recalled memories are sent to it. Use made-up study facts, not real personal ones, unless you have checked your plan's terms.

## Deliverables
- Working memory-enabled study buddy
- Offline tests, plus saved live runs across at least two separate sessions: recall in a new session, an updated fact, a deleted fact, a refused secret, and a saved memory containing injected instructions
- Success measures: the right fact in search results for 8 of 10 questions, and every cross-session scenario passing 3 of 3 live runs
- Notes in `../README.md` on failures and lessons

## Depends on
`01-tool-calling-assistant` (tool loop); retrieval ideas from `04-agentic-rag`.

## Open questions
- **Resolved:** Study buddy or journaling? Study buddy: recall is easy to test, facts change over time, and the data is less sensitive.
- **Resolved:** How are memories written and read? The agent calls `save_memory`; a profile loads at start and `search_memory` finds the rest.
- **Resolved:** Where are memories stored? SQLite with local embeddings.
- **Resolved:** How do forgetting and deletion work? Newer facts supersede older ones; only the user deletes, from the CLI.
- **Resolved:** What may never be stored? Passwords, keys, ID and payment numbers, and health or other sensitive personal details.
- **Resolved:** Which LLM provider? Google Gemini.
- **Resolved (2026-12-24):** What is worth remembering? Durable study facts only, in five categories: `goal`, `exam_date`, `weak_spot`, `subject`, `preference`. One-off chat is not saved.
- **Resolved (2026-12-24):** Which facts go in the startup profile? By category: `goal`, `exam_date`, `weak_spot` first, then `subject` and `preference`, newest first within each except `exam_date` which orders upcoming exams soonest first (past exams after upcoming ones, marked "(past)" and kept), up to `MAX_PROFILE_FACTS`. Predictable and testable.
- **Resolved (2026-12-28):** May one category fill the whole profile? No. Each category is capped at 2 in a first pass, in category order; a second pass fills any places left from the remaining facts in the same order, so no place is wasted.
- **Resolved (2026-12-24):** Where does the profile go? A delimited block, labelled as data, in the first user message, so stored text never gets system-role authority.
- **Resolved (2026-12-24):** How are duplicates and contradictions detected? The model searches first and passes the ID it replaces as `replaces_id`; code only rejects identical active text. Simple and visible; revisit if live runs show skipped searches.
