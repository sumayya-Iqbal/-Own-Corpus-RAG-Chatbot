
import logging
import time
from uuid import UUID

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.db.models import Document, DocumentChunk
from app.ingestion.service import upload_document
from app.schemas.search import SearchRequest
from app.schemas.answer import AnswerRequest
from app.retrieval.search import search_similar_chunks
from app.generation.service import generate_answer


# Configure logging so application messages appear in the terminal.
logger = logging.getLogger(__name__)


# Create the FastAPI application.
app = FastAPI(
    title="Production RAG Service",
    description="A document-based Retrieval-Augmented Generation API.",
    version="1.0.0",
)


# Allow the React frontend to communicate with the FastAPI backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Home"])
def home():
    return {"message": "Production RAG Service is running!"}


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "Production RAG Service",
    }


# FEATURE 1: Upload documents and extract their text.
@app.post("/api/documents/upload", status_code=201, tags=["Documents"])
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    return await upload_document(file, db)


# FEATURE 2: List all uploaded documents.
@app.get("/api/documents", tags=["Documents"])
def list_documents(
    db: Session = Depends(get_db),
):
    # Fetch documents, newest first.
    documents = db.scalars(
        select(Document).order_by(Document.created_at.desc())
    ).all()

    results = []

    # Include the number of chunks belonging to each document.
    for document in documents:
        chunks_count = db.scalar(
            select(func.count(DocumentChunk.id)).where(
                DocumentChunk.document_id == document.id
            )
        )

        results.append({
            "id": str(document.id),
            "filename": document.filename,
            "status": document.status,
            "created_at": document.created_at,
            "chunks_count": chunks_count,
        })

    return {
        "documents_count": len(results),
        "documents": results,
    }


# FEATURE 3: Get details about one uploaded document.
@app.get("/api/documents/{document_id}", tags=["Documents"])
def get_document(
    document_id: UUID,
    db: Session = Depends(get_db),
):
    document = db.get(Document, document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    chunks_count = db.scalar(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.document_id == document_id
        )
    )

    return {
        "id": str(document.id),
        "filename": document.filename,
        "status": document.status,
        "created_at": document.created_at,
        "chunks_count": chunks_count,
    }


# FEATURE 4: Delete a document and its associated chunks.
@app.delete("/api/documents/{document_id}", tags=["Documents"])
def delete_document(
    document_id: UUID,
    db: Session = Depends(get_db),
):
    document = db.get(Document, document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        # Delete the document. Its chunks are deleted through
        # the configured SQLAlchemy relationship cascade.
        db.delete(document)
        db.commit()

        return {
            "message": "Document and its associated chunks deleted successfully.",
            "document_id": str(document_id),
        }

    except Exception:
        db.rollback()
        logger.exception("Document deletion failed")

        raise HTTPException(
            status_code=500,
            detail="Document deletion failed. Please try again.",
        )


# FEATURE 5: Search document chunks using semantic similarity.
@app.post("/api/search", tags=["Retrieval"])
def search_documents(
    request: SearchRequest,
    db: Session = Depends(get_db),
):
    results = search_similar_chunks(
        question=request.question,
        db=db,
        top_k=request.top_k,
        document_id=request.document_id,
    )

    return {
        "question": request.question,
        "results_count": len(results),
        "results": results,
    }


# FEATURE 6: Retrieve chunks and generate a grounded answer.
@app.post("/api/ask", tags=["Generation"])
def ask_documents(
    request: AnswerRequest,
    db: Session = Depends(get_db),
):
    # Start measuring the complete RAG request.
    total_start = time.perf_counter()

    # STEP 1: Retrieve relevant chunks from Neon PostgreSQL.
    retrieval_start = time.perf_counter()

    retrieved_chunks = search_similar_chunks(
        question=request.question,
        db=db,
        top_k=request.top_k,
        document_id=request.document_id,
    )

    retrieval_time = time.perf_counter() - retrieval_start

    try:
        # STEP 2: Generate a grounded answer using Gemini.
        generation_start = time.perf_counter()

        result = generate_answer(
            question=request.question,
            retrieved_chunks=retrieved_chunks,
        )

        generation_time = time.perf_counter() - generation_start

    except Exception:
        logger.exception("Gemini answer generation failed")

        raise HTTPException(
            status_code=503,
            detail="Answer generation is temporarily unavailable. Please try again.",
        )

    # STEP 3: Calculate total request time.
    total_time = time.perf_counter() - total_start

    # Print timing information in the backend terminal.
    logger.info(
        "RAG latency | retrieval=%.2fs | generation=%.2fs | total=%.2fs",
        retrieval_time,
        generation_time,
        total_time,
    )

    # STEP 4: Return the answer, citations, and retrieved chunks.
    return {
        "question": request.question,
        "retrieved_chunks": len(retrieved_chunks),

        "retrieved_chunks_details": [
            {
                "chunk_id": str(chunk.get("chunk_id", "")),
                "document_id": str(chunk.get("document_id", "")),
                "filename": chunk.get("filename", "Unknown"),
                "content": chunk.get("content", ""),
                "page_number": chunk.get("page_number"),
                "chunk_index": chunk.get("chunk_index"),
                "similarity_score": chunk.get("similarity_score"),
            }
            for chunk in retrieved_chunks
        ],

        "answer": result["answer"],
        "citations": result["citations"],
        "refused": result["refused"],

        # Expose timing information for debugging and monitoring.
        "latency": {
            "retrieval_seconds": round(retrieval_time, 2),
            "generation_seconds": round(generation_time, 2),
            "total_seconds": round(total_time, 2),
        },
    }
