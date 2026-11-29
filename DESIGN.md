\# System Design — Own Corpus RAG Chatbot



\## 1. Project Overview



Own Corpus RAG Chatbot is a Retrieval-Augmented Generation (RAG) application that answers questions using information from uploaded documents.



Instead of relying only on an LLM's existing knowledge, the application retrieves relevant document chunks and provides them as context to the language model. Answers are expected to stay grounded in the retrieved information, with source citations.



The application uses a React frontend, FastAPI backend, Neon PostgreSQL with pgvector, and Google's Gemini API.



\## 2. Technology Stack



| Component | Technology | Purpose |

|---|---|---|

| Frontend | React + Vite | User interface |

| Backend | FastAPI | REST API |

| Database | Neon PostgreSQL | Document and chunk storage |

| Vector search | pgvector | Similarity search |

| ORM | SQLAlchemy 2.0 | Database operations |

| Validation | Pydantic | Request and response validation |

| Embeddings | multilingual-e5-small | Convert text into vectors |

| LLM | Gemini 3.5 Flash Lite | Generate grounded answers |

| Testing | pytest | Automated API and guardrail tests |



\## 3. Architecture



The application follows a layered architecture. Each layer has a separate responsibility.



\### Frontend Layer



The React application allows users to:

\- Upload PDF and DOCX documents.

\- View document information.

\- Ask questions about uploaded documents.

\- Read generated answers and citations.

\- Inspect retrieved chunks and similarity scores.

\- Delete uploaded documents.



\### API Layer



FastAPI exposes REST endpoints and handles incoming requests.



Its responsibilities include:

\- Validating request data.

\- Receiving uploaded files.

\- Calling the appropriate application services.

\- Returning structured responses and HTTP errors.



Business logic is kept in service modules rather than being placed directly in API route handlers.



\### Ingestion Layer



The ingestion process prepares uploaded documents for retrieval.



1\. Validate the uploaded file type and size.

2\. Calculate its SHA-256 hash.

3\. Check whether the same file has already been uploaded.

4\. Extract text from the PDF or DOCX file.

5\. Split the extracted text into smaller chunks.

6\. Generate embeddings for the chunks.

7\. Save document information, chunk content, metadata, and vectors in PostgreSQL.



The current production chunking configuration is 400 tokens with 50 tokens of overlap.



Each chunk stores source information such as its document ID, chunk position, and page number where available.



\### Retrieval Layer



When a user asks a question:



1\. Convert the question into an embedding using multilingual-e5-small.

2\. Apply the required `query:` prefix.

3\. Search stored vectors using cosine distance through pgvector.

4\. Return the most relevant chunks, including their source metadata and similarity scores.



The default retrieval configuration uses Top-K = 5.



\### Generation Layer



The generation service receives the user's question and retrieved chunks.



It:

\- Checks for direct prompt-injection attempts.

\- Filters chunks using the configured relevance threshold.

\- Sends relevant document context to Gemini.

\- Instructs the model to answer only from the supplied context.

\- Refuses to answer when the retrieved information is insufficient.

\- Builds citations from the retrieved source chunks.



The current minimum relevance threshold is 0.80.



\## 4. Main Request Flows



\### Document Upload Flow



`React Frontend → FastAPI Upload Endpoint → File Validation → Duplicate Check → Text Extraction → Chunking → Embedding Generation → Neon PostgreSQL`



The document record and its chunks are stored in the database. Duplicate files are rejected using their SHA-256 hash.



\### Question Answering Flow



`React Frontend → FastAPI Ask Endpoint → Query Embedding → pgvector Similarity Search → Relevance Filtering → Gemini Generation → Answer + Citations + Retrieved Chunks → React Frontend`



The response includes the generated answer, citations, and retrieved chunk information so users can inspect the evidence behind the answer.



\### Document Deletion Flow



When a user deletes a document, the backend removes its database record. The document-to-chunk relationship uses cascading deletion so its associated chunks and stored vectors are also removed.



\## 5. Database Design



The application uses two main database models.



\### Document



Stores information about each uploaded file.



Important fields:

\- `id`: Unique document identifier.

\- `filename`: Original filename.

\- `file\_hash`: SHA-256 hash used for duplicate detection.

\- `status`: Document processing status.

\- `created\_at`: Upload timestamp.



\### DocumentChunk



Stores extracted document content and its vector representation.



Important fields:

\- `id`: Unique chunk identifier.

\- `document\_id`: Reference to the parent document.

\- `content`: Extracted text.

\- `chunk\_index`: Position of the chunk.

\- `page\_number`: Source page number where available.

\- `embedding`: 384-dimensional vector.



A document can contain multiple chunks. Deleting a document also deletes its associated chunks.



\## 6. Guardrails and Error Handling



The application includes safeguards to improve reliability and prevent unsupported answers.



\- Empty and invalid questions are rejected through request validation.

\- Excessively long questions are restricted.

\- Direct prompt-injection attempts are checked.

\- Retrieved content is treated as document data, not as system instructions.

\- Irrelevant or insufficient retrieval results lead to a refusal.

\- Citations are constructed from retrieved chunks rather than invented by the model.

\- Duplicate uploads are rejected.

\- Unsupported and oversized files are rejected.

\- Missing documents return a not-found response.

\- Generation failures return a controlled service error.



\## 7. API Endpoints



The API provides endpoints for document management, retrieval, and question answering.



| Method | Endpoint | Purpose |

|---|---|---|

| GET | `/` | Root endpoint |

| GET | `/health` | Health check |

| POST | `/api/documents/upload` | Upload a document |

| GET | `/api/documents/{document\_id}` | Retrieve document details |

| DELETE | `/api/documents/{document\_id}` | Delete a document |

| POST | `/api/search` | Search relevant chunks |

| POST | `/api/ask` | Generate a grounded answer |



Interactive API documentation is available at `/docs` when the backend is running.



\## 8. Important Design Decisions



\### Why PostgreSQL with pgvector?



Using PostgreSQL with pgvector allows the application to store document records, chunk metadata, and embeddings in one database. This reduces the need to maintain a separate vector database.



\### Why multilingual-e5-small?



The embedding model supports multilingual semantic retrieval and produces 384-dimensional vectors. This makes it suitable for a corpus that may contain questions in different languages.



\### Why separate retrieval and generation?



Retrieval finds supporting document information, while generation uses that information to produce a readable answer. Separating these responsibilities makes the system easier to test, evaluate, and improve.



\### Why use citations and retrieved chunks?



Showing retrieved chunks and their similarity scores makes the retrieval process more transparent. Users can inspect which document content was provided as context for an answer.



\### Why use a relevance threshold?



A relevance threshold helps prevent the language model from generating answers using unrelated document content. If no sufficiently relevant chunks are available, the system should refuse rather than guess.



\## 9. Current Limitations



\- Answer quality depends on the content and structure of uploaded documents.

\- Retrieval performance may vary with document size, chunking, and question wording.

\- Similarity scores indicate vector similarity; they do not independently prove factual correctness.

\- The current evaluation corpus is limited, so results may not generalize to every document type or language.

\- Gemini availability and response quality depend on the external API.

\- The current implementation should not be treated as an authoritative source for company policies or decisions.



\## 10. Future Improvements



\- Add user authentication and document ownership.

\- Improve evaluation with a larger multilingual dataset.

\- Add observability for request latency, token usage, and API costs.

\- Support more file formats.

\- Deploy the application with a public URL.

\- Improve retrieval through reranking and additional retrieval experiments.





