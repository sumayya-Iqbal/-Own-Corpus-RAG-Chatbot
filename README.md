\# Own Corpus RAG Chatbot



A production-oriented Retrieval-Augmented Generation (RAG) application that answers questions using information from uploaded documents. It retrieves relevant document chunks, generates grounded answers, and displays citations and retrieved evidence.



\## Features



\- PDF and DOCX document ingestion.

\- Document metadata and SHA-256 duplicate detection.

\- Text extraction, chunking, and embedding generation.

\- Semantic search using PostgreSQL and pgvector.

\- Grounded question answering using Google Gemini.

\- Source citations and retrieved chunk details with similarity scores.

\- Refusal when relevant information is unavailable.

\- Prompt-injection and input validation guardrails.

\- Document deletion with associated chunk cleanup.

\- React frontend and FastAPI REST API.

\- Automated tests and a golden-dataset evaluation runner.



\## Technology Stack



| Component | Technology |

|---|---|

| Frontend | React, Vite |

| Backend | FastAPI |

| Database | Neon PostgreSQL |

| Vector search | pgvector |

| ORM | SQLAlchemy |

| Validation | Pydantic |

| Embedding model | intfloat/multilingual-e5-small |

| Generation model | Gemini 3.5 Flash Lite |

| Testing | pytest |



\## Architecture



The application separates document ingestion, retrieval, generation, database operations, and API routes into different layers.



\### Document ingestion



1\. Validate the uploaded file.

2\. Calculate its SHA-256 hash and check for duplicates.

3\. Extract text from the document.

4\. Split the text into overlapping chunks.

5\. Generate embeddings for the chunks.

6\. Store document information, chunk metadata, and vectors in PostgreSQL.



Current production chunking configuration:



\- Chunk size: 400 tokens

\- Overlap: 50 tokens



\### Retrieval



The user's question is converted into an embedding using `intfloat/multilingual-e5-small`. The backend searches the stored vectors using cosine similarity and retrieves the most relevant chunks.



Default retrieval setting: Top-K = 5.



\### Answer generation



The retrieved chunks are passed to Gemini with instructions to answer only from the supplied document context. The service filters irrelevant results and refuses questions when sufficient supporting information is unavailable.



The response includes the answer, citations, and retrieved chunk information.



\## Project Structure



```text

Own Corpus RAG Chatbot/

├── backend/

│   ├── app/

│   │   ├── db/

│   │   ├── ingestion/

│   │   ├── retrieval/

│   │   ├── generation/

│   │   └── main.py

│   ├── evaluation/

│   │   ├── golden\_dataset.json

│   │   ├── run\_evaluation.py

│   │   └── compare\_chunking.py

│   └── tests/

├── frontend/

├── docs/

├── notebooks/

├── sample\_documents/

├── tests/

├── .env.example

├── .gitignore

├── DESIGN.md

├── EVAL.md

├── README.md

└── requirements.txt

```



\## Prerequisites



\- Python 3.11 or a compatible Python version.

\- Node.js and npm.

\- A Neon PostgreSQL database with the pgvector extension enabled.

\- A Google Gemini API key.



\## Setup



\### 1. Clone the repository



```bash

git clone <your-public-github-repository-url>

cd "Own Corpus RAG Chatbot"

```



\### 2. Configure environment variables



Create your local environment file using the example:



```powershell

Copy-Item .env.example .env

```



Update `.env` with your own database connection and Gemini API credentials. Use the variable names provided in `.env.example`.



Never commit `.env` or expose API keys.



\### 3. Set up the backend



```powershell

cd backend

python -m venv .venv

```



Activate the environment on Windows PowerShell:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Install dependencies:



```powershell

python -m pip install -r ..\\requirements.txt

```



Start the API:



```powershell

uvicorn app.main:app --reload

```



\### 4. Access the API



Once the backend is running:



\- API root: `http://127.0.0.1:8000/`

\- Health check: `http://127.0.0.1:8000/health`

\- Interactive API documentation: `http://127.0.0.1:8000/docs`



\### 5. Set up the frontend



Open another terminal:



```powershell

cd frontend

npm install

npm run dev

```



Use the local URL printed by Vite to open the application.



\## Main API Endpoints



| Method | Endpoint | Description |

|---|---|---|

| GET | `/` | API root |

| GET | `/health` | Health check |

| GET | `/api/documents` | List uploaded documents |

| POST | `/api/documents/upload` | Upload a document |

| GET | `/api/documents/{document\_id}` | Get document details |

| DELETE | `/api/documents/{document\_id}` | Delete a document |

| POST | `/api/search` | Retrieve relevant chunks |

| POST | `/api/ask` | Ask a question and generate an answer |



\## Testing



Run the automated backend tests from the `backend` directory:



```powershell

pytest -v

```



\## Evaluation



The project includes a golden dataset of 25 questions:



\- 20 answerable questions.

\- 5 unanswerable questions.



The evaluation runner measures retrieval performance, answer keyword coverage, answer success, and refusal accuracy.



Run the evaluation:



```powershell

python -m evaluation.run\_evaluation

```



A chunking comparison experiment is also available:



```powershell

python -m evaluation.compare\_chunking

```



The recorded evaluation results and methodology are documented in `EVAL.md`.



\## Documentation



\- `DESIGN.md` — Architecture, data flow, and design decisions.

\- `EVAL.md` — Evaluation methodology, metrics, experiments, and results.

\- `AI\_USAGE.md` — AI tools, models, prompts, and AI-assisted development disclosure.



\## Security Notes



\- Keep credentials in environment variables.

\- Do not commit `.env` or API keys.

\- Treat uploaded document content as untrusted data.

\- Do not rely on generated answers for decisions requiring authoritative policy or legal confirmation.



\## Limitations



Retrieval quality depends on document quality, chunking, and question wording. Similarity scores are not proof of factual correctness. The evaluation dataset is limited and does not establish performance on every document or language.



\## Future Improvements



\- Authentication and user-specific document access.

\- Expanded multilingual evaluation.

\- Retrieval reranking.

\- Observability and token-cost monitoring.

\- Additional document formats.

\- Public deployment.





