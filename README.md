# Own Corpus RAG Chatbot

**A document-based Retrieval-Augmented Generation (RAG) application built with FastAPI, React, Neon PostgreSQL, pgvector, and Google Gemini.**

Upload your own documents, ask questions about their contents, and receive AI-generated answers supported by relevant document passages and source citations.

The application is designed to prioritize grounded responses, transparent retrieval, and measurable retrieval quality rather than relying on an LLM's general knowledge.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Architecture](#architecture)
- [Retrieval and Generation Workflow](#retrieval-and-generation-workflow)
- [Project Structure](#project-structure)
- [Evaluation and Results](#evaluation-and-results)
- [Getting Started](#getting-started)
- [API Endpoints](#api-endpoints)
- [Running Tests](#running-tests)
- [Documentation](#documentation)
- [Security and Limitations](#security-and-limitations)
- [Future Improvements](#future-improvements)

---

## Project Overview

Traditional chatbots can generate answers using general knowledge, even when the information is not available in a user's documents.

This project addresses that problem through Retrieval-Augmented Generation.

Users upload documents, and the application:

1. Extracts and processes document content.
2. Splits the content into smaller, meaningful chunks.
3. Converts chunks into numerical embeddings.
4. Stores the embeddings in a vector-enabled PostgreSQL database.
5. Retrieves relevant passages when a user asks a question.
6. Generates an answer using the retrieved document context.
7. Displays the answer, source citations, and retrieved evidence.

When sufficient supporting information is unavailable, the application is designed to refuse rather than invent an answer.

## Features

### Document Management
- PDF and DOCX document ingestion.
- Document validation and text extraction.
- SHA-256-based duplicate detection.
- Text chunking with configurable overlap.
- Document and chunk metadata storage.
- Document deletion with associated chunk cleanup.

### Retrieval-Augmented Generation
- Semantic search using multilingual embeddings.
- Vector similarity search with PostgreSQL and pgvector.
- Top-K document chunk retrieval.
- Context-grounded answer generation using Google Gemini.
- Source citations linked to retrieved documents.
- Relevance filtering and unsupported-answer refusal.

### Transparency and User Interface
- React-based frontend built with Vite.
- FastAPI REST API.
- Display of retrieved document chunks.
- Similarity scores for individual retrieved chunks.
- Retrieved evidence and citations alongside generated answers.

### Security and Testing
- Input validation and prompt-injection guardrails.
- Protection against unsupported answers.
- Automated backend tests using pytest.
- Golden-dataset evaluation.
- Retrieval configuration comparison experiments.

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Database | Neon PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy 2.0 |
| Data Validation | Pydantic |
| Embedding Model | `intfloat/multilingual-e5-small` |
| Generation Model | Google Gemini 3.5 Flash Lite |
| Document Processing | PyMuPDF, python-docx |
| Testing | pytest |
| Version Control | Git and GitHub |

### Why These Technologies?

**FastAPI**

Provides a Python-based REST API with request validation, asynchronous support, and automatically generated OpenAPI documentation.

**Neon PostgreSQL + pgvector**

Combines relational database capabilities with vector similarity search. Document metadata, chunks, and embeddings can be managed within the same database.

**Multilingual E5 Small**

Selected as a multilingual embedding model that supports semantic representation across multiple languages while keeping the embedding model relatively lightweight.

**Google Gemini**

Used for generating natural-language responses from retrieved document context.

**React + Vite**

Provides a responsive frontend where users can manage documents, ask questions, and inspect the evidence behind generated answers.

---

## Architecture

The application follows a layered architecture to separate responsibilities and make the system easier to maintain and extend.

| Layer | Responsibility |
|---|---|
| Frontend | Document upload, question input, answers, citations, and retrieved evidence |
| API | HTTP endpoints, request handling, and response validation |
| Ingestion | File validation, text extraction, chunking, and embedding generation |
| Retrieval | Question embeddings and vector similarity search |
| Generation | Context construction, Gemini calls, and answer generation |
| Guardrails | Input checks, relevance filtering, and refusal handling |
| Database | Document metadata, chunks, and vector storage |

### Document Ingestion

The ingestion pipeline performs the following operations:

1. Validate the uploaded file.
2. Calculate its SHA-256 hash.
3. Check whether the document has already been uploaded.
4. Extract text from the document.
5. Split extracted text into overlapping chunks.
6. Generate embeddings for each chunk.
7. Store the document, metadata, chunks, and embeddings in PostgreSQL.

**Current production chunking configuration**

| Parameter | Value |
|---|---:|
| Chunk size | 400 tokens |
| Chunk overlap | 50 tokens |

### Retrieval

When a user submits a question:

1. The question is converted into an embedding using `intfloat/multilingual-e5-small`.
2. The backend searches the stored document vectors.
3. Cosine similarity is used to identify relevant chunks.
4. The most relevant chunks are returned for answer generation.

**Default retrieval configuration:** Top-K = 5.

### Answer Generation

The retrieved chunks are passed to Google Gemini with instructions to answer using the supplied document context.

The generation pipeline includes relevance filtering and guardrails to reduce unsupported responses.

The API response contains:

- The original question.
- The generated answer.
- Retrieved document chunks.
- Chunk metadata and similarity scores.
- Source citations.
- Refusal status.
- Retrieval and generation latency information.

---

## Project Structure

```text
Own Corpus RAG Chatbot/
│
├── backend/
│   ├── app/
│   │   ├── config/
│   │   ├── db/
│   │   ├── ingestion/
│   │   ├── retrieval/
│   │   ├── generation/
│   │   ├── guardrails/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   │
│   ├── evaluation/
│   │   ├── golden_dataset.json
│   │   ├── run_evaluation.py
│   │   └── compare_chunking.py
│   │
│   └── tests/
│
├── frontend/
├── docs/
├── notebooks/
├── sample_documents/
│
├── .env.example
├── .gitignore
├── AI_USAGE.md
├── DESIGN.md
├── EVAL.md
├── README.md
└── requirements.txt
```

---

## Evaluation and Results

Retrieval quality is an important part of this project. A RAG system should not only generate answers; it should also retrieve relevant evidence and provide reliable responses.

The project includes a golden evaluation dataset containing **25 questions**:

- 20 answerable questions.
- 5 unanswerable questions.

### Baseline Evaluation Results

The following results were recorded using the existing custom evaluation pipeline.

| Metric | Result |
|---|---:|
| Hit Rate@5 | 0.95 |
| Mean Reciprocal Rank (MRR) | 0.8667 |
| Answer Keyword Coverage | 0.72 |
| Answer Success | 0.85 |
| Refusal Accuracy | 1.00 |

**Metric explanations**

- **Hit Rate@5:** Measures how often at least one relevant result appears in the top five retrieved chunks.
- **MRR:** Measures how highly the first relevant result is ranked.
- **Answer Keyword Coverage:** A heuristic measuring the coverage of expected answer keywords.
- **Answer Success:** Measures successful answer outcomes under the project's evaluation criteria.
- **Refusal Accuracy:** Measures refusal performance on the unanswerable evaluation questions.

These are baseline results from a limited dataset, not a guarantee of performance on all documents and questions. Keyword coverage is not a substitute for semantic faithfulness evaluation.

### Chunking Configuration Experiment

Two chunking configurations were compared.

| Configuration | Chunk Size | Overlap |
|---|---:|---:|
| A — Production | 400 | 50 |
| B — Alternative | 250 | 35 |

Recorded results:

| Metric | Configuration A | Configuration B |
|---|---:|---:|
| Retrieved chunks | 12 | 19 |
| Hit Rate@5 | 0.95 | 1.00 |
| MRR | 0.9100 | 0.9083 |
| Average Similarity | 0.8178 | 0.8241 |

Configuration A remains the current production choice. Configuration B showed promising retrieval results, but the experiment is limited and does not establish that it is universally better.

### Run the Evaluation

From the backend directory:

```powershell
python -m evaluation.run_evaluation
```

Run the chunking comparison:

```powershell
python -m evaluation.compare_chunking
```

The evaluation methodology, experiments, and recorded results are documented in `EVAL.md`.

---

## Getting Started

### Prerequisites

Before running the application, install:

- Python 3.11 or a compatible Python version.
- Node.js and npm.
- A Neon PostgreSQL database.
- PostgreSQL with the pgvector extension enabled.
- A Google Gemini API key.

### 1. Clone the Repository

```powershell
git clone https://github.com/sumayya-Iqbal/-Own-Corpus-RAG-Chatbot.git
```

```powershell
cd "-Own-Corpus-RAG-Chatbot"
```

### 2. Configure Environment Variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure your database connection and Gemini API credentials using the variable names defined in `.env.example`.

**Important:** Never commit your `.env` file or expose API keys.

### 3. Set Up the Backend

Create a virtual environment in the project root:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the dependencies:

```powershell
python -m pip install -r requirements.txt
```

Navigate to the backend:

```powershell
cd backend
```

Start the FastAPI server:

```powershell
uvicorn app.main:app --reload
```

### 4. Access the Backend

Once the server is running:

| Service | URL |
|---|---|
| API Root | http://127.0.0.1:8000/ |
| Health Check | http://127.0.0.1:8000/health |
| Swagger API Documentation | http://127.0.0.1:8000/docs |

Keep the backend terminal running while using the application.

### 5. Set Up the Frontend

Open a second terminal and navigate to the project folder:

```powershell
cd "C:\Users\MALIK COMPUTER\Documents\Own Corpus RAG Chatbot\frontend"
```

Install frontend dependencies:

```powershell
npm install
```

Start the development server:

```powershell
npm run dev
```

Open the local URL displayed by Vite in your browser.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API root |
| GET | `/health` | Health check |
| GET | `/api/documents` | List uploaded documents |
| POST | `/api/documents/upload` | Upload a document |
| GET | `/api/documents/{document_id}` | Get document details |
| DELETE | `/api/documents/{document_id}` | Delete a document |
| POST | `/api/search` | Retrieve relevant document chunks |
| POST | `/api/ask` | Ask a question and generate a grounded answer |

Interactive API documentation is available at `/docs` when the backend is running.

---

## Running Tests

The backend test suite uses pytest.

From the backend directory, run:

```powershell
pytest -v
```

The previously recorded test run completed with **22 passing tests**. Run the tests again after changes to verify the current project state.

---

## Documentation

Additional project documentation:

| File | Description |
|---|---|
| `DESIGN.md` | Architecture, system design, data flow, and technical decisions |
| `EVAL.md` | Evaluation methodology, metrics, and experiment results |
| `AI_USAGE.md` | AI tools, models, prompts, and AI-assisted development disclosure |

---

## Security and Limitations

### Security Considerations

- Store credentials in environment variables.
- Exclude `.env` and sensitive files from Git.
- Treat uploaded document content as untrusted input.
- Apply input validation and prompt-injection guardrails.
- Generate answers using retrieved document context.
- Refuse questions when sufficient supporting evidence is unavailable.

### Current Limitations

- PDF and DOCX are the currently supported document formats.
- Retrieval quality depends on document quality, chunking, and question wording.
- Similarity scores indicate vector similarity, not factual correctness.
- The golden evaluation dataset contains only 25 questions.
- Keyword coverage does not establish semantic faithfulness.
- Multilingual embedding support does not by itself establish end-to-end Urdu answer quality.
- The application has not yet been presented as a fully deployed, multi-user production service.

---

## Future Improvements

The following improvements are planned:

- RAGAS-based semantic evaluation.
- LLM-as-a-judge evaluation for answer quality and groundedness.
- Langfuse integration for tracing, monitoring, and token-cost tracking.
- JWT-based signup and login.
- User-specific document ownership and access control.
- Expanded Urdu and multilingual testing.
- Additional document formats, including TXT, CSV, PPTX, and XLSX.
- Multilingual retrieval reranking.
- LangGraph-based workflow orchestration.
- Public deployment and production monitoring.

---

## Project Goal

The goal of this project is to build a reliable, transparent, and measurable document-question-answering system.

Rather than treating an LLM response as automatically correct, the application makes retrieved evidence visible and evaluates retrieval and answer quality using measurable criteria.

**Built as an Agentic AI and Retrieval-Augmented Generation portfolio project.**
