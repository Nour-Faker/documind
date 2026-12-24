# The Models Behind DocuMind — Math, Weights, and Worked Examples

DocuMind is a *composite* system: several small, specialized models work together. None of them is a "giant AI" doing everything. This document explains **each model, what it computes, why it is there, and what happens when it is wrong**.

> For the call order and file-by-file logic, see [`DEEP_DIVE.md`](DEEP_DIVE.md). For plain-English definitions, see [`GLOSSARY.md`](GLOSSARY.md).

## Model inventory

| # | Role | Default | Provider / library | Loaded | Input → Output |
|---|---|---|---|---|---|
| 1 | PDF text extraction | `pypdf.PdfReader` | pypdf | On upload | PDF bytes → text per page |
| 2 | Page rendering | `pypdfium2` (scale 2) | pypdfium2 | On OCR fallback | PDF page → PIL bitmap |
| 3 | OCR | `RapidOCR` | rapidocr-onnxruntime (ONNX) | On OCR fallback | Bitmap → text lines + confidence |
| 4 | Document/query embeddings | `nomic-embed-text` | Ollama | First embed call | Text → float vector |
| 4b | Alternative embeddings | `sentence-transformers/all-MiniLM-L6-v2` | Hugging Face | First embed call | Text → normalized float vector (384-d) |
| 5 | Keyword scoring | Okapi BM25 (`k1=1.5`, `b=0.75`) | `app/services/bm25.py` | Per hybrid query | Chunk texts + question → scores |
| 6 | Candidate fusion | Min-max + `0.7 vector / 0.3 BM25` | `app/services/retriever.py` | Per hybrid query | Two score lists → `hybrid_score` |
| 7 | Reranking | `cross-encoder/ms-marco-MiniLM-L-6-v2` | sentence-transformers | First query | `(question, chunk)` pairs → logits |
| 8 | Answer generation | `tinyllama` (`temperature=0.1`) | Ollama | First ask | Grounded prompt → answer text |
| 8b | Alternative generation | `Qwen/Qwen2.5-0.5B-Instruct` | Hugging Face `transformers` | First ask | Grounded prompt → answer text |
| 9 | Grounding check | Refusal-marker heuristic | `app/routers/ask.py` | Every answer | Answer string → `bool` |

All heavy model libraries are **lazily imported** (loaded on first use), so starting the server or running unit tests does not download gigabytes of weights.

---

## 1. Text extraction model (pypdf) and OCR fallback

### Why two extractors?

A digital PDF contains a real text layer — `pypdf` reads it directly in milliseconds with near-perfect accuracy. A scanned PDF is just images; `pypdf` returns almost nothing. DocuMind detects this automatically and switches to local OCR.

### Decision constants (`app/services/pdf.py`)

```python
MIN_CHARS_PER_PAGE = 40   # a "good" page has at least 40 extracted chars
MIN_TOTAL_CHARS   = 120   # below this, the whole document is considered scanned
OCR_ENABLED       = true  # env var; 0/false/no/off disables OCR
```

`_needs_ocr(page_texts)` returns `True` when `sum(len(t)) < 120` **or** zero pages have `>= 40` characters.

### OCR pipeline

1. `pdfium.PdfDocument(content)` opens the PDF; each page is rendered at `scale=2` (2× pixel density improves character recognition on small print) and converted to a PIL image.
2. `RapidOCR()` (ONNX Runtime) returns `[box, text, score]` detections per line; lines are joined with `\n`.
3. **Per-page merge**: if native text for page `i` is `>= 40` chars, keep native; otherwise use OCR text if non-empty. This avoids degrading good pages with OCR noise in mixed PDFs.
4. If OCR dependencies are missing but native text totals `>= 120` chars, the native text is kept; if native text is too short, a clear `ValueError` tells the user to install `pypdfium2 rapidocr-onnxruntime`.
5. Every non-empty page is wrapped as `[[PAGE N]]\n<text>` so downstream chunking preserves page provenance.

### Failure mode

OCR quality is bounded by scan sharpness, skew, and language support. Garbled OCR produces garbled chunks → garbled embeddings → wrong citations. This is why the UI displays an `OCR used` badge on such documents.

---

## 2. Embedding models (semantic vector space)

### Concept

An embedding model `E` maps a string to a vector in `ℝᵈ`:

```
v_chunk   = E(chunk_text)
v_question = E(question)
```

Texts with similar meaning have a small **cosine distance**. Chroma stores vectors with the HNSW index configured for `hnsw:space: cosine`, so its returned `distance` is cosine distance `d ∈ [0, 2]`. DocuMind converts it to a similarity score:

```
similarity = max(0, min(1, 1 - d))
```

| Cosine distance `d` | Similarity | Interpretation |
|---|---|---|
| `0.00` | `1.00` | Same direction (identical/near-identical meaning) |
| `0.25` | `0.75` | Strongly related |
| `0.70` | `0.30` | Weakly related |
| `>= 1.00` | `0.00` | Orthogonal or opposed — filtered out by threshold |

### Providers

| Env | Model | Notes |
|---|---|---|
| `EMBED_PROVIDER=ollama`, `EMBED_MODEL=nomic-embed-text` | Ollama `nomic-embed-text` | Default. Local HTTP call to `OLLAMA_HOST`; embedder normalizes both object and dict response shapes |
| `EMBED_PROVIDER=huggingface`, `HF_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2` | SentenceTransformer | `encode(..., normalize_embeddings=True)`, 384 dimensions, batched for chunks |

### Why the embedding model is "locked in" to an index

Vectors from different models live in different coordinate systems with potentially different dimensions (e.g. `nomic-embed-text` = 768-d vs MiniLM = 384-d). Cosine similarity between them is meaningless or errors outright. Therefore:

- Changing `EMBED_PROVIDER` or `EMBED_MODEL` → **delete and re-upload all documents**.
- Changing `CHAT_MODEL`, `RERANKER_MODEL`, or `LLM_PROVIDER` → **no re-indexing needed** (embeddings are unaffected).

### Heading-prefix enrichment

With `chunk_strategy=headings`, the text actually embedded for a chunk is `"<heading>: <chunk body>"`, not just the body. This gives the vector a semantic anchor from the document structure without changing the "use only context" contract (the heading genuinely belongs to that section).

---

## 3. BM25 keyword model (Okapi BM25)

### Concept

BM25 scores how well a chunk's *exact words* match the question, accounting for:
- **IDF**: rare terms are more informative than common ones ("tuberculosis" > "the").
- **Term frequency saturation**: repeating a word 20 times is not 20× better than 3 times.
- **Length normalization**: a long chunk is penalized slightly so it cannot win just by containing more words.

### Formulas (`app/services/bm25.py`)

Tokenization: `_tokenize(text) = [t.lower() for t in re.findall(r"\w+", text, re.UNICODE)]`.

For a document set of `N` chunks, average length `avgdl`, document frequency `df(t)` (how many chunks contain term `t`), term frequency `f(t, D)`:

```
IDF(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))

                     f(t, D) * (k1 + 1)
score(D, Q) = Σ  IDF(t) * ----------------------------
        t∈Q            f(t, D) + k1 * (1 - b + b * |D| / avgdl)
```

Constants in code: **`k1 = 1.5`**, **`b = 0.75`** (standard Okapi defaults).
- `k1` controls saturation: larger = term frequency matters more.
- `b` controls length normalization: `0` = none, `1` = full; `0.75` is the usual sweet spot.
- `+0.5` smoothing prevents division by zero and negative IDF for terms present in every chunk.

### Worked example

Suppose `N = 3` chunks about a clinic, `avgdl = 30` tokens, and the question is `"Saturday phone"`:

| Chunk | Text summary | `df("saturday")` | `df("phone")` | Result |
|---|---|---|---|---|
| A | "Monday–Friday 8:00–18:00. Saturday 9:00–13:00." | 1 | 0 | High score from rare "saturday" |
| B | "12 River Road, Tunis. Phone +216 71 000 000." | 0 | 1 | High score from rare "phone" |
| C | "The clinic is open every day." | 0 | 0 | Score 0 (dropped by `top_k`) |

`IDF("saturday") = ln(1 + (3 - 1 + 0.5)/(1 + 0.5)) = ln(3) ≈ 1.099`. BM25 returns `(idx, score)` sorted descending, dropping non-positive scores; `retrieve_chunks` takes up to `max(top_k * 4, 20)` keyword hits and merges them with the vector candidates.

### Why implement it in-project instead of using Elasticsearch?

The keyword index is built **in memory over one document's chunks** on each hybrid query. For a local single-document app, this is fast, has zero extra services, and is transparent enough to read in 70 lines.

---

## 4. Hybrid fusion model

Vector scores and BM25 scores are on completely different scales (cosine similarity ∈ `[0, 1]`; BM25 can be `0..20+`), so they cannot be added directly. DocuMind normalizes both across the candidate pool, then fuses.

### Steps (`app/services/retriever.py`)

1. Candidate pool = vector top `vector_k` ∪ BM25 top `max(top_k*4, 20)`, keyed by `(doc_id, chunk_index)`.
2. Min-max normalization for each family over the candidate pool:
   ```
   norm(v) = (v - min) / (max - min)     if max - min >= 1e-9
           = 1.0                         otherwise
   ```
3. Weighted sum:
   ```
   hybrid_score = 0.7 * norm(vector_score) + 0.3 * norm(bm25_score)
   ```
4. Filter: keep if `vector_score >= 0.15` **OR** `bm25_score > 0`.
5. Sort by `(hybrid_score, vector_score)` descending → return top `top_k`.

### Worked example

| Chunk | `vector_score` | `bm25_score` | `norm(vec)` | `norm(bm25)` | `hybrid_score` |
|---|---|---|---|---|---|
| A | 0.80 | 0.0 | 1.00 | 0.00 | **0.70** |
| B | 0.50 | 6.0 | 0.00 | 1.00 | **0.30** |
| C | 0.65 | 3.0 | 0.375 | 0.50 | **0.4125** |

In `hybrid` mode the UI's `similarity` field still reports the **vector similarity**, while `hybrid_score` exposes the fused rank; both are shown on source cards. If BM25 throws, `mode` silently falls back to `vector`.

### Why `0.7 / 0.3`?

Semantic similarity is the primary signal (questions are rarely word-for-word copies), but 30% lexical weight is enough to rescue exact identifiers like `+216 71 000 000`, `20 TND`, or `Sample ID 42` that embeddings may under-rank. It is a deliberate heuristic, not a learned weight; `eval/run_eval.py --compare` lets you measure hybrid vs vector on your own documents.

---

## 5. Cross-encoder reranker model

### Bi-encoder vs cross-encoder

| | Bi-encoder (vector search) | Cross-encoder (reranker) |
|---|---|---|
| Encoding | Question and chunk encoded **separately**; compare vectors | `[CLS] question [SEP] chunk` encoded **together** |
| Attention | No token-to-token interaction between question and chunk | Full self-attention between question and chunk tokens |
| Speed | Very fast (precomputed chunk vectors, HNSW) | Slower (one forward pass per candidate pair) |
| Accuracy | Good for broad candidate recall | Better for fine-grained relevance |
| Role in DocuMind | Stage 1: recall candidates | Stage 2: pick final top `top_k` |

Default: `cross-encoder/ms-marco-MiniLM-L-6-v2` (6-layer MiniLM fine-tuned on MS MARCO passage ranking). It outputs a **logit** (unbounded real number, higher = more relevant), stored as `rerank_score`. DocuMind sorts descending and keeps `top_n = request.top_k` (default 5).

The candidate count entering this stage is bounded by `retrieve_chunks(..., top_k=max(user_top_k*3, 10))` — typically 10–30 pairs — which keeps cross-encoder latency reasonable on CPU.

### Why not skip it?

Vector + BM25 fusion can put tangentially related chunks in the top 5. The cross-encoder re-reads each pair and often moves the truly answering passage to rank 1, improving both the generated answer and the quality of citations.

---

## 6. Chat LLM (answer generation)

### Providers and sampling

| Setting | Ollama (default) | Hugging Face (optional) |
|---|---|---|
| Model env | `CHAT_MODEL=tinyllama` | `HF_CHAT_MODEL=Qwen/Qwen2.5-0.5B-Instruct` |
| Call | `client.chat(model=..., messages=[{"role":"user","content":prompt}], options={"temperature":0.1})` | `pipeline("text-generation", model=..., max_new_tokens=350, do_sample=False, return_full_text=False)` |
| Streaming | `stream=True`, iterate `part["message"]["content"]` | `TextIteratorStreamer` in a daemon thread (falls back to one final chunk if no tokenizer) |
| Determinism | Near-greedy (`temperature=0.1`) | Greedy (`do_sample=False`) |

Low temperature / greedy decoding is deliberate: a document assistant should be consistent and not creatively embellish facts.

### Prompt anatomy (`_prepare_ask`)

```text
You are a careful document assistant for a RAG (Retrieval-Augmented Generation) system.
Your job is to help a person understand a document by answering their question using ONLY the context below.

Rules:
- Use only facts present in the context. Do not use outside knowledge.
- If the context does not contain the answer, say exactly: "I cannot find this information in the document."
- When you give an answer, cite the supporting source labels in parentheses, e.g. (page 2, chunk 5).
- Use the chat history only to understand follow-up questions (like pronouns or "what about..."). Do NOT treat chat history as evidence.
- <style_hint> <language_hint>

Recent chat history (for follow-up understanding only):
<last 6 messages, each truncated to 300 chars, or "(no previous chat)">

Context from the document:
[Source: <filename> | page <N> | chunk <I> | similarity=<S>]
<chunk text>
---
...

Current question: <question>

Answer:
```

Style hints: `clear` → "Be clear and concise.", `simple` → "Explain in simple, plain language. Use short sentences and avoid jargon.", `detailed` → "Give a detailed, well-structured answer, but only include facts supported by the context."

### Grounding decision (`_is_grounded`)

```python
refusal_markers = [
    "cannot find this information", "can't find this information",
    "not in the document", "not in the provided context",
    "context does not contain", "i don't know",
]
grounded = not any(marker in answer.lower() for marker in refusal_markers)
```

If retrieval returned zero candidates, the LLM is **not called**: `_NO_CONTEXT_ANSWER` is emitted directly and `grounded=false`. If the LLM produces an empty string, `_NOT_FOUND_ANSWER` is substituted.

### Model size trade-off

`tinyllama` is fast on CPU but weak at strict instruction following; `Qwen/Qwen2.5-0.5B-Instruct` is another small option via Hugging Face. For higher answer quality, raise `CHAT_MODEL` (e.g. a larger Ollama instruct model) — retrieval quality stays the same because the embedding/rerank stack is independent.

---

## 7. Timing model (observability)

`StageTimer` measures wall-clock `time.perf_counter()` around each named stage, rounded to 0.1 ms:

```
validate  ─ _load_history (doc check, session doc guard, 6 recent messages)
retrieve  ─ embed_query + Chroma query + BM25 + min-max fusion
rerank    ─ CrossEncoder.predict + context/prompt formatting
generate  ─ full LLM call (/ask) or token streaming (/ask/stream)
first_token_ms ─ time from timer start to first non-empty token (streaming only)
total_ms  ─ elapsed from timer creation to serialization
```

`stage_context` binds a timer to the request via `ContextVar`, so `_prepare_ask` is instrumented without changing its signature. On `/ask`, `timing` is on the JSON body; on `/ask/stream`, it appears in both `meta` (retrieval stages) and `done` (full `AskTiming`).

---

## 8. Evaluation metric models (`eval/metrics.py`)

Given ranked retrieved pages `P = [p₁, p₂, ..., pₖ]` and expected pages `E`:

| Metric | Formula | Notes |
|---|---|---|
| `recall_at_k` | `\|E ∩ P[:k]\| / \|E\|` | `1.0` when `E` is empty (negative case: nothing relevant was required) |
| `page_hit` (`hit@k`) | `1` if `E` empty or `recall_at_k(P, E) > 0`, else `0` | Averaged over positive cases → `retrieval_hit_at_k_pct` |
| `rr` | `1 / first_rank_where(p ∈ E)`, else `0` | `0` for negative cases; averaged over positives → `MRR` |
| `grounded_accuracy_pct` | `100 × count(grounded == expected_grounded) / evaluated` | Includes negative cases |
| `keyword_pass_pct` | `100 × count(keyword in answer) / evaluated` | Case-insensitive substring; model-dependent |
| `overall_pass_rate` | `100 × count(grounded_ok AND page_ok AND keyword_ok) / evaluated` | Strict all-of-three check |

**Diagnostic interpretation:**

| hit@5 | grounded accuracy | keyword pass | Diagnosis |
|---|---|---|---|
| High | High | High | Pipeline healthy |
| High | High | Low | Retrieval worked; chat model wording is the bottleneck (try a stronger `CHAT_MODEL`) |
| Low | Any | Any | Retrieval/chunking problem (try `headings`, compare `hybrid`/`vector`, inspect `/debug/{doc_id}`) |
| Any | Low on negatives | High | Model ignores the refusal rule; consider stronger instruct model |

---

## 9. Recommended model combinations

| Profile | Configuration | Trade-off |
|---|---|---|
| **Default / fastest setup** | Ollama `nomic-embed-text` + `tinyllama` + `ms-marco-MiniLM-L-6-v2` | Two small Ollama pulls, CPU-friendly; weakest answer wording |
| **Better local answers** | Ollama `nomic-embed-text` + a larger instruct `CHAT_MODEL` | No re-index needed; higher RAM/latency |
| **Hugging Face only** | `LLM_PROVIDER=huggingface`, `EMBED_PROVIDER=huggingface`, `Qwen/Qwen2.5-0.5B-Instruct` + `all-MiniLM-L6-v2` | Works without Ollama; requires `torch`/`transformers`/`sentence-transformers`, re-index documents |
| **Structured documents** | Add `?chunk_strategy=headings` on upload | Section titles enrich embeddings; compare with `eval/compare_chunking.py` |

No hosted API keys are needed in any profile; all models can run on a local machine.
