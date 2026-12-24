# Embeddings Design & Research

Last verified: 2026-12-24, on Windows with Python 3.10, `fastembed` 0.9.1, `onnxruntime` 1.23.2 and
`huggingface_hub` 1.33.0. File paths below are inside `.venv/Lib/site-packages/`.

## Default model

- **Library:** `fastembed` (ONNX Runtime backend, no PyTorch).
- **Model:** `BAAI/bge-small-en-v1.5` (`EMBEDDING_MODEL`).
- **Vector size:** 384 (`fastembed/text/onnx_embedding.py`, model list; confirmed by the live test).
- **Language:** English only.
- Model card: <https://huggingface.co/BAAI/bge-small-en-v1.5>. Library: <https://github.com/qdrant/fastembed>.

## Download and cache

- The files come from the Hugging Face repo `Qdrant/bge-small-en-v1.5-onnx-Q`, a quantized ONNX
  conversion of about 67 MB, fetched as 5 separate files (same model list; observed on first load).
- They are cached in `data/models` (`DEFAULT_MODEL_CACHE_DIR`), which is git-ignored. The path is
  relative, so it depends on the working folder, like `MEMORY_DB`.
- **Cached model:** `fastembed` looks in the cache first and does not go online when the files are
  there (`fastembed/common/model_management.py`, `download_model`). The live test loads a cached
  model with the network blocked.
- **Missing or incomplete files:** it goes online and resumes or re-fetches them. If a broken cache
  still fails to load, delete `data/models`.
- **Offline with no cache:** it tries 3 times, sleeping 3, 9 and 27 seconds (about 39 s), then fails.
  The failure is not remembered, so the next call waits again. Setting `HF_HUB_OFFLINE=1` makes it
  fail at once (same function).

## Input length limit

- The model cuts input at **512 tokens** (model list in `onnx_embedding.py`, and the model card).
- Tokens counted with the downloaded tokenizer for 500 characters (`MAX_MEMORY_CHARS`):

  | Text | Tokens |
  |---|---|
  | English sentence | 97 |
  | Hindi | 162 |
  | Symbols, digits, Chinese, Japanese | 502 |
  | Korean | 715 |

- So English facts always fit. Some scripts, such as Korean, can be cut.

## Queries and passages

- **This model embeds both the same way.** `query_embed()` and `passage_embed()` add no prefix for it
  (`fastembed/text/text_embedding_base.py`), and the live test gets the same vector from both.
- The model card suggests a query prefix (`"Represent this sentence for searching relevant
  passages: "`), and the library's description calls prefixes "not so necessary". We add none. If
  the recall check (spec 10) is weak, try the prefix in `embed_query`.
- The two methods stay because other models do treat queries differently.

## Privacy

- No text is sent anywhere. Inference is local, and the model download is the only intended
  network use.
- `onnxruntime` says official Windows builds have telemetry **on** by default
  (`onnxruntime/Privacy.md`). The loader calls `disable_telemetry_events()` before building the
  model. We have not inspected network or trace traffic to confirm what that covers.
- The loader sets `HF_HUB_DISABLE_TELEMETRY=1` unless the variable is already set.

## Errors and logs

- Load and embed failures raise `EmbeddingError` with a fixed message. It is raised outside the
  `except` block, so the library exception is in neither `__cause__` nor `__context__`.
- The log gets the exception class name, never its text or the text being embedded.
- `fastembed` log messages and `huggingface_hub` warnings are switched off, because they can contain
  absolute cache paths. This also hides their download diagnostics.
