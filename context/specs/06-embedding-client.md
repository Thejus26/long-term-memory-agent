# 06. Embedding Client

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.1 (subtasks 2.1.1 to 2.1.3)
- **Branch**: `feature/embedding-client`
- **Estimate**: 4.5 h
- **Status**: Not started

## 1. Overview

This task builds `embeddings.py`: a replaceable `EmbeddingClient` protocol and a local implementation using `fastembed`. It turns text into a vector so facts can be found by meaning.

Business value: a question such as "what do I keep getting wrong?" can find a fact that shares none of its words, and no fact text leaves the machine to do it.

Relation to the roadmap: first task of Sprint 2. It needs specs 02 and 03. The store (spec 07) and the recall check (spec 10) use it.

## 2. Goals and Non-Goals

**Goals**
- A small protocol that the fake embedder also satisfies.
- Local embedding with `BAAI/bge-small-en-v1.5`.
- The model loads only when first needed.
- Failures arrive as `EmbeddingError`.

**Non-goals**
- Storing or comparing vectors (spec 07).
- A hosted embedding API.
- Batching many texts.
- Judging recall quality (spec 10).

## 3. Functional Requirements

**Research (subtask 2.1.1)**

1. `docs/embeddings.md` records, with sources and dates: how the model downloads, where it is cached, its vector size, its input length limit and whether queries and passages are embedded differently.
2. `fastembed` and `numpy` are pinned in `requirements.txt`.

**Client (subtask 2.1.2)**

3. `EmbeddingClient` has `model_name`, `embed_passage(text)` and `embed_query(text)` (inferred).
4. The `fastembed` implementation loads the model on the first embed call, not when it is created. Reading `model_name` loads nothing.
5. The model name comes from `Settings` (`EMBEDDING_MODEL`).
6. The model cache is a git-ignored folder under `data/` (inferred). The exact path is chosen at implementation and recorded in `config.py`.
7. Any load or embedding failure raises `EmbeddingError` with a fixed message and no host path.
8. `FakeEmbedder` from spec 03 is updated to satisfy the protocol under mypy.

**Tests (subtask 2.1.3)**

9. `tests/test_embeddings.py` stubs the model and covers: a returned vector, lazy loading, one load for many calls, a load failure and an embed failure.

## 4. Non-Functional Requirements

- **Privacy**: no text is sent anywhere. The only network use is the model download.
- **Isolation**: default tests download nothing.
- **Typing**: `mypy --strict` passes. A narrow override is added if `fastembed` has no type hints.

## 5. User Stories

**US-1: Embed a fact**
- Given a downloaded model
- When a fact is embedded
- Then a vector of fixed length comes back.

**US-2: Fail clearly**
- Given no network and no cached model
- When the first embedding is asked for
- Then `EmbeddingError` says the model could not be loaded.

**US-3: Pay only when needed**
- Given a session that only lists memories
- When it runs
- Then the model is never loaded.

## 6. Dependencies

- Spec 02: `Settings` and `EmbeddingError`. Spec 03: `FakeEmbedder`.
- Libraries: `fastembed`, `numpy`.
- External: PyPI, and one model download.

## 7. Data Model and Key Entities

The `EmbeddingClient` protocol. Files: `src/study_buddy/embeddings.py`, `tests/test_embeddings.py`, `docs/embeddings.md`, and changes to `requirements.txt`, `config.py` and `tests/fakes.py`.

## 8. Interface Contracts

```python
class EmbeddingClient(Protocol):
    @property
    def model_name(self) -> str: ...
    def embed_passage(self, text: str) -> list[float]: ...  # raises EmbeddingError
    def embed_query(self, text: str) -> list[float]: ...  # raises EmbeddingError
```

## 9. Edge Cases and Error Handling

- **Empty text**: allowed here. Callers refuse empty facts.
- **Text over the model's input limit**: the model cuts it. Facts are capped at 500 characters, which the research notes must confirm is safe.
- **Unknown model name**: `EmbeddingError` on first use.
- **Half-downloaded cache**: reported as a load failure. The user deletes the cache folder.
- **Non-English text**: accepted, but this model is English. Recorded in `README.md` as a known limit.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: spec 03 assumed one `embed(text)` method. This spec uses two, because some models treat queries differently. If subtask 2.1.1 shows no difference, both methods may do the same work.
- **Assumption**: vectors are returned as `list[float]`, so the protocol does not depend on `numpy`.
- **Assumption**: `project-structure.md` lets `embeddings.py` import `config`. The model name may also be passed in as an argument.

## 11. Milestones

1. **M1** (1.5 h): research notes and pinned packages (2.1.1).
2. **M2** (2 h): protocol and implementation (2.1.2).
3. **M3** (1 h): tests (2.1.3).
