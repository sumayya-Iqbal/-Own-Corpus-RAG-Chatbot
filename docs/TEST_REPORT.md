# Test Report — ZIP Review Environment

## Environment limitations

The review runtime had Python 3.13.5 and Node.js 22.16.0. It did not have the project's complete dependency set. Network/DNS access to package registries was unavailable, so missing dependencies could not be installed.

## Executed checks

| Check | Result | Evidence |
|---|---|---|
| Python source compilation | Passed | `python -m compileall -q backend tests`; all 39 Python source files compiled |
| pytest unit tests | 13 passed | Chunking and guardrail unit tests |
| API contract tests | 1 module skipped | `pgvector` and `psycopg` were unavailable |
| DOCX extraction smoke test | Passed | Included Acme handbook extracted: 1 text stream, 24,067 characters |
| PDF extraction smoke test | Passed | `backend/test_files/rag_test.pdf`: 2 pages, 400 extracted characters |\n| OCR smoke test | Passed | Tesseract extracted 58 characters from `scanned_page.png`, including the annual-leave statement |
| Notebook JSON and code-cell syntax validation | Passed | All six `.ipynb` files validated; every code cell compiled without syntax errors |
| Frontend dependency install | Blocked | `npm ci --offline` failed because package `zwitch@2.0.4` was not cached |
| Frontend JSX/JS syntax | Passed | TypeScript transpile parser accepted `App.jsx`, `main.jsx`, and `vite.config.js` |\n| Frontend CSS syntax | Passed | PostCSS parsed `App.css` and `index.css` |\n| Frontend production build | Not run | `npm ci` could not complete |
| Python dependency install | Blocked | `pip install` failed because package index DNS/network was unavailable |
| Live API/database integration | Not run | pgvector/psycopg missing; no live Neon connection available |
| Gemini generation | Not run | `google-genai` unavailable and no API key in review environment |
| RAGAS | Not run | RAGAS and LangChain Google integration unavailable; no Gemini key |
| LLM-as-a-Judge | Not run | No Gemini key/network |
| Live retrieval comparison | Not run | Sentence Transformers package/model unavailable in review environment |
| Langfuse trace verification | Not run | Langfuse SDK/credentials/network unavailable |

## Commands

```powershell
python -m pytest -q
python -m compileall backend tests
npm ci
npm run build
python -m backend.evaluation.run_custom_evaluation
python -m backend.evaluation.run_ragas_evaluation
python -m backend.evaluation.run_llm_judge
python -m backend.evaluation.compare_retrieval
```

In this review, `pytest -q` completed with **18 passed, 1 skipped**. The API test module is skipped until the PostgreSQL/pgvector dependencies are installed.

All 39 Python source files compiled without syntax errors. All six notebook files passed notebook schema validation and code-cell syntax compilation. TypeScript's transpiler accepted the React JSX and JavaScript files; PostCSS parsed both stylesheets. The document extraction and Tesseract OCR smoke tests passed after fixing the missing OCR helper reference.

## Failures and blockers

1. Python package installation could not reach the package index. The current environment lacks `pgvector`, `psycopg`, `google-genai`, `langfuse`, and `ragas`.
2. Frontend package installation could not retrieve an uncached npm package. A production build could not be verified.
3. No external credentials or active Neon database were provided to this isolated runtime. End-to-end retrieval and generation were not run.
4. Langfuse observations are instrumented but have not been verified against the user's Langfuse project after this code change.

## Required verification on the user's Windows machine

After activating the project environment and installing dependencies:
1. Run `pip install -r requirements.txt`.
2. Run `npm ci` in `frontend`.
3. Run `pytest -q`.
4. Initialize the database and upload/index the included handbook.
5. Run the custom evaluation, RAGAS, judge, and retrieval comparison commands.
6. Run `npm run build`.
7. Ask a question and confirm `rag-ask`, retrieval, and generation observations in Langfuse.

Record any new failures in this report rather than marking them passed without evidence.
