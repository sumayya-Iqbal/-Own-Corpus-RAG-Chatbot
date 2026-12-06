# Assignment Requirement Checklist

Statuses reflect inspection and local verification in this ZIP review. “Pending external” means the implementation exists but could not be exercised without dependencies, credentials, or a running service.

| Requirement | Status | Evidence |
|---|---|---|
| FastAPI backend | Implemented; import/API smoke test pending dependency install | `backend/app/main.py` |
| React frontend | Implemented; production build not run (npm registry unavailable) | `frontend/src/App.jsx`, `frontend/package.json` |
| PDF/DOCX ingestion | Local extractor smoke-tested | `backend/app/ingestion/service.py`, `extractors.py` |
| File validation and duplicate detection | Implemented | `backend/app/ingestion/service.py` |
| OCR for scanned PDFs | Implemented; extraction path requires Tesseract | `backend/app/ingestion/extractors.py` |
| Chunking and overlap | Implemented; unit tests passed | `backend/app/ingestion/chunking.py`, `tests/unit/test_chunking.py` |
| E5 embeddings with prefixes | Implemented; model inference not run in review environment | `backend/app/ingestion/embeddings.py` |
| PostgreSQL + pgvector | Implemented; live DB not connected in review | `backend/app/db/models.py`, `backend/app/retrieval/search.py` |
| Semantic retrieval | Implemented; live retrieval pending DB/model | `backend/app/retrieval/search.py` |
| Document-specific filtering | Implemented | `backend/app/retrieval/search.py`, `backend/app/main.py` |
| Grounded Gemini generation | Implemented; API call not run without key | `backend/app/generation/service.py` |
| Citations from retrieved metadata | Implemented | `backend/app/generation/service.py` |
| Retrieved chunks and scores per answer | Implemented in API and per-message UI | `backend/app/main.py`, `frontend/src/App.jsx` |
| RAGAS evaluation | Script + notebook implemented; actual run pending credentials/dependencies | `backend/evaluation/run_ragas_evaluation.py`, `notebooks/04_ragas_evaluation.ipynb` |
| LLM-as-a-Judge | Script + notebook implemented; actual run pending Gemini credentials | `backend/evaluation/run_llm_judge.py`, `notebooks/05_llm_judge_evaluation.ipynb` |
| Retrieval comparison | Script + notebook implemented; actual run pending local embedding model | `backend/evaluation/compare_retrieval.py`, `notebooks/06_retrieval_comparison.ipynb` |
| Six Jupyter notebooks | Created and notebook JSON validated; execution pending services | `notebooks/01_...` through `06_...` |
| Langfuse trace/retrieval/generation observations | Instrumentation added; external trace verification pending | `backend/app/services/langfuse_service.py`, `backend/app/main.py`, `backend/app/generation/service.py` |
| Prompt injection/jailbreak guardrails | Basic detector implemented and unit-tested | `backend/app/guardrails/service.py`, `tests/unit/test_guardrails.py` |
| API tests | Test module created; skipped in review because pgvector/psycopg dependencies absent | `tests/api/test_api_contracts.py` |
| Documentation | Created/updated | `README.md`, `docs/` |
| JWT authentication | Not present in uploaded project; not added | See `docs/SECURITY.md` |
| Database migrations | Not present; initial setup uses `create_all` | `backend/app/db/init_db.py` |

## Evidence policy

No RAGAS, LLM-judge, live database, live Gemini, or Langfuse success is claimed unless a corresponding generated result or trace is present. Evaluation result JSON files are generated only by executing the scripts.
