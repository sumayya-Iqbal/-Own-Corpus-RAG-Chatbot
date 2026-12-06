# Architecture

## Overview

The application is a two-tier web application with a Python API and a React client. PostgreSQL stores document records, extracted chunks, and 384-dimensional E5 vectors. Retrieval and generation are separate services so each can be tested and evaluated independently.

```text
React + Vite
    |
    | HTTP / JSON + multipart upload
    v
FastAPI
    |-- Document API -> validation -> extraction/OCR -> chunking
    |                                      -> E5 embeddings
    |                                      -> PostgreSQL + pgvector
    |
    |-- Search API -> E5 query embedding -> pgvector cosine search
    |
    |-- Ask API -> retrieval -> relevance filtering -> Gemini
    |                              |                 |
    |                              v                 v
    |                       source metadata      grounded answer
    |                              \                 /
    |                               citations + chunks
    |                                      |
    v                                      v
React answer, citations, retrieved evidence

Optional observability: Langfuse request/retrieval/generation observations
Offline evaluation: golden dataset -> custom runner -> RAGAS / LLM judge
```

## Component responsibilities

### Frontend

`frontend/src/App.jsx` provides document upload, document selection, chat, answer citations, and retrieval details. Each assistant message stores its own retrieved chunks, so inspecting a prior turn does not accidentally show the latest turn's chunks. The right-hand retrieval panel also summarizes the latest assistant turn.

### API

`backend/app/main.py` exposes:
- `GET /`
- `GET /health`
- `POST /api/documents/upload`
- `GET /api/documents`
- `GET /api/documents/{document_id}`
- `DELETE /api/documents/{document_id}`
- `POST /api/search`
- `POST /api/ask`

### Ingestion

`backend/app/ingestion/` validates PDF/DOCX uploads, checks file signatures and hashes, extracts text, invokes OCR for image-only PDF pages, chunks text, and creates E5 passage embeddings.

### Embeddings

`backend/app/ingestion/embeddings.py` lazily loads `intfloat/multilingual-e5-small`. Passage text uses `passage:` and questions use `query:`. Embeddings are normalized and have 384 dimensions.

### Retrieval

`backend/app/retrieval/search.py` uses pgvector cosine distance and optional document ID filtering. It returns chunk text, document filename, page number, chunk index, similarity score, and an indicator for suspicious instruction-like content.

### Generation

`backend/app/generation/service.py` filters retrieved passages using `MIN_RELEVANCE_SCORE`, serializes evidence as JSON, instructs Gemini to treat it as untrusted data, handles `NOT_FOUND`, and constructs citations from retrieved database metadata.

### Guardrails

`backend/app/guardrails/service.py` detects common direct prompt-injection and jailbreak phrases and flags instruction-like text in document passages. This is a lightweight defense-in-depth layer, not a comprehensive classifier.

### Persistence

`backend/app/db/models.py` defines `Document` and `DocumentChunk`. A document has many chunks; cascade delete removes chunks when a document is deleted. pgvector stores the embedding vector.

### Observability

`backend/app/services/langfuse_service.py` creates optional observations. `rag-ask` contains retrieval and generation observations when Langfuse is configured. Source metadata and model name are recorded. Full question/prompt/answer content capture is disabled by default.

## Data flow

### Upload

1. React sends a multipart upload.
2. FastAPI validates extension, size, and file signature.
3. SHA-256 is computed and checked for duplicates.
4. Extractor reads PDF or DOCX text.
5. OCR is attempted for scanned PDF content.
6. Extracted content is cleaned and chunked.
7. E5 passage embeddings are generated.
8. Document and chunk rows are committed.

### Search

1. FastAPI validates the question and optional document ID.
2. E5 generates a normalized `query:` embedding.
3. pgvector orders candidate chunks by cosine distance.
4. Results are returned with source metadata and scores.

### Ask

1. Search retrieves top-K candidate chunks.
2. The generation service applies the configured relevance threshold.
3. Relevant evidence is serialized as untrusted JSON context.
4. Gemini generates a grounded answer or returns `NOT_FOUND`.
5. Citations are assembled from the actual retrieved chunk metadata.
6. The API returns answer, citations, retrieved chunk count, and chunk details.

## Evaluation flow

1. A manually reviewed golden dataset provides questions, references, expected source terms, and answerability labels.
2. The custom runner calls the live retrieval and generation services.
3. RAGAS evaluates successful answerable records.
4. The independent judge scores each successful record with a defined rubric.
5. A retrieval experiment compares chunking configurations on the same dataset.
6. Reports are saved as JSON under `evaluation/results/`.

The evaluation scripts require the actual database, embedding model, and Gemini service. They do not fabricate scores when a dependency fails.
