# Technical Decisions and Trade-offs

## FastAPI

FastAPI was retained because the backend is API-centric and Python-based. Pydantic validation, typed request models, and generated OpenAPI documentation support a clear API contract. Flask or Django could also work, but replacing FastAPI would not solve a demonstrated problem.

## React + Vite

React was retained for the interactive chat and evidence UI. Vite provides the development/build toolchain. A Streamlit prototype would be faster to create, but the existing React client provides more control over message-level citations, retrieved chunks, and application layout.

## Gemini

The existing generator uses the Google GenAI SDK and the configured model `gemini-3.5-flash-lite`. The model is configurable through `GEMINI_MODEL`. It was selected for integration fit and runtime cost/latency considerations, not because it is proven superior to all competing models. Provider quotas and model availability remain external dependencies.

## multilingual-e5-small

`intfloat/multilingual-e5-small` is retained as a locally executed embedding model. It creates 384-dimensional vectors. The E5 instruction prefixes are important:
- Document chunks: `passage: ...`
- User questions: `query: ...`

Keeping embeddings separate from generation allows the LLM to change without requiring a different generation/embedding API coupling. Retrieval quality must still be benchmarked on representative multilingual questions.

## PostgreSQL + pgvector

The application needs relational document metadata and vector similarity search. PostgreSQL plus pgvector stores both within the same database and supports relational joins between documents and chunks. A dedicated vector database such as Qdrant, Weaviate, or Pinecone could be preferable at different scale or operational requirements; this project does not claim pgvector is universally better.

## Chunk size and overlap

The original production configuration is 400 tokenizer tokens with 50 tokens of overlap. The code preserves it as the baseline. The included comparison script tests 250/35 against 400/50 using the same source and question set. A final choice should be made from a fresh experiment, not from historical prose without the raw result artifacts.

## Similarity and threshold

Retrieval orders chunks by pgvector cosine distance and reports `1 - distance` as a similarity score. The generation threshold is configurable using `MIN_RELEVANCE_SCORE` and defaults to 0.75, matching the source generation file in the ZIP. Similarity values are not calibrated probabilities and should not be interpreted as correctness percentages. The threshold must be tuned with answerable and unanswerable questions.

## RAGAS

RAGAS provides an evaluation framework for faithfulness, answer relevancy, context precision, and context recall. The script uses a Gemini evaluator through the LangChain Google integration and wraps the project's E5 model as the evaluator embedding provider. RAGAS results are model-based estimates and should be human-reviewed.

## LLM-as-a-Judge

The separate judge script calls a configurable judge model (default `gemini-2.5-flash`) and returns JSON scores from 1 to 5 for correctness, relevance, faithfulness, completeness, hallucination control, and citation accuracy. It is distinct from RAGAS and has a separate result file. The evaluator is independent by model selection, but it still shares the Gemini provider; a different provider could further reduce correlated evaluator bias.

## Langfuse

Langfuse is optional and best-effort. The app records `rag-ask`, retrieval, and generation observations when configured. Source metadata and model identity are attached. Full content capture is disabled by default because uploaded documents may contain confidential information. Enable it only after a privacy review.

## Security choices

- File extension and magic/package structure are validated.
- File size is bounded.
- SHA-256 prevents duplicate indexing.
- Question length and emptiness are validated.
- Common prompt-injection and jailbreak phrases are detected.
- Document content is serialized as untrusted evidence and never treated as application instructions.
- Missing evidence triggers a refusal.
- Secrets are loaded from environment variables.

These measures are not a substitute for authentication, document-level authorization, rate limiting, malware scanning, HTTPS, security review, or adversarial red-team testing.

## Limitations

- The current application does not implement JWT authentication or per-user document access.
- There is no Alembic migration history; initial setup uses SQLAlchemy `create_all`.
- Evaluation dataset currently uses one included handbook and is small.
- The RAGAS and judge results require external API access and have not been executed in the isolated review environment.
- Similarity and keyword coverage are diagnostics, not factual proof.
- OCR is English-configured by default and may fail on poor scans, tables, or non-English scripts.
