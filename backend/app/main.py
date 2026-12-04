import logging
from uuid import UUID

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.dependencies import get_db
from app.db.models import Document
from app.generation.service import generate_answer
from app.guardrails.service import validate_question
from app.ingestion.service import upload_document
from app.retrieval.search import search_similar_chunks
from app.schemas.answer import AnswerRequest
from app.schemas.search import SearchRequest
from app.services.langfuse_service import observation, update_observation

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Production RAG Service",
    description="Document-grounded question answering with citations and retrieval transparency.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/", tags=["Home"])
def home():
    return {"message": "Production RAG Service is running."}


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "Production RAG Service"}


@app.post("/api/documents/upload", status_code=201, tags=["Documents"])
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    return await upload_document(file, db)


@app.get("/api/documents", tags=["Documents"])
def list_documents(db: Session = Depends(get_db)):
    statement = (
        select(Document)
        .where(Document.status == "indexed")
        .order_by(Document.created_at.desc())
    )
    documents = db.scalars(statement).all()
    return {
        "total": len(documents),
        "documents": [
            {
                "id": str(document.id),
                "filename": document.filename,
                "status": document.status,
                "created_at": document.created_at,
                "chunks_count": len(document.chunks),
            }
            for document in documents
        ],
    }


@app.get("/api/documents/{document_id}", tags=["Documents"])
def get_document(document_id: UUID, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {
        "id": str(document.id),
        "filename": document.filename,
        "status": document.status,
        "created_at": document.created_at,
        "chunks_count": len(document.chunks),
    }


@app.delete("/api/documents/{document_id}", tags=["Documents"])
def delete_document(document_id: UUID, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        db.delete(document)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Document deletion failed.")
        raise HTTPException(status_code=500, detail="Document deletion failed.")
    return {"message": "Document and its indexed chunks were deleted.", "document_id": str(document_id)}


@app.post("/api/search", tags=["Retrieval"])
def search_documents(request: SearchRequest, db: Session = Depends(get_db)):
    try:
        question = validate_question(request.question)
        if request.document_id and db.get(Document, request.document_id) is None:
            raise HTTPException(status_code=404, detail="Selected document not found.")
        with observation(
            "rag-retrieval",
            input_data={"question": question},
            metadata={"top_k": request.top_k, "document_id": str(request.document_id) if request.document_id else None},
        ) as span:
            results = search_similar_chunks(
                question=question, db=db, top_k=request.top_k, document_id=request.document_id
            )
            update_observation(
                span,
                output={"retrieved_count": len(results)},
                metadata={"sources": [
                    {"document_id": r["document_id"], "chunk_id": r["chunk_id"],
                     "filename": r["filename"], "page_number": r["page_number"],
                     "similarity_score": r["similarity_score"]}
                    for r in results
                ]},
            )
        return {
            "question": question,
            "document_id": str(request.document_id) if request.document_id else None,
            "results_count": len(results),
            "results": results,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Semantic search failed.")
        raise HTTPException(status_code=503, detail="Search is temporarily unavailable.")



@app.post("/api/ask", tags=["Generation"])
def ask_documents(request: AnswerRequest, db: Session = Depends(get_db)):
    question = validate_question(request.question)
    document_id = request.document_id

    if document_id and db.get(Document, document_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Selected document not found.",
        )

    safe_request = {
        "question_length": len(question),
        "top_k": request.top_k,
        "document_filter_applied": document_id is not None,
    }

    with observation(
        "rag-ask",
        safe_input_data=safe_request,
        metadata={
            "pipeline": "production-rag",
            "document_id": str(document_id) if document_id else None,
        },
    ) as trace:

        try:
            with observation(
                "document-retrieval",
                safe_input_data={
                    "top_k": request.top_k,
                    "document_filter_applied": document_id is not None,
                },
            ) as retrieval_span:

                retrieved_chunks = search_similar_chunks(
                    question=question,
                    db=db,
                    top_k=request.top_k,
                    document_id=document_id,
                )

                source_metadata = [
                    {
                        "document_id": str(c["document_id"]),
                        "chunk_id": str(c["chunk_id"]),
                        "page_number": c.get("page_number"),
                        "chunk_index": c.get("chunk_index"),
                        "similarity_score": float(
                            c["similarity_score"]
                        ),
                    }
                    for c in retrieved_chunks
                ]

                update_observation(
                    retrieval_span,
                    safe_output_data={
                        "retrieved_count": len(retrieved_chunks),
                        "sources": source_metadata,
                    },
                    metadata={
                        "retrieval_status": (
                            "success" if retrieved_chunks else "no_results"
                        ),
                    },
                )

            result = generate_answer(
                question=question,
                retrieved_chunks=retrieved_chunks,
                document_id=document_id,
            )

            response = {
                "question": question,
                "document_id": (
                    str(document_id) if document_id else None
                ),
                "retrieved_chunks": len(retrieved_chunks),
                "retrieved_chunks_details": retrieved_chunks,
                "answer": result["answer"],
                "citations": result["citations"],
                "refused": result["refused"],
                "refusal_reason": result.get("reason"),
                "model": result.get("model"),
                "used_chunks": result.get("used_chunks", 0),
            }

            update_observation(
                trace,
                safe_output_data={
                    "status": "success",
                    "refused": response["refused"],
                    "retrieved_count": len(retrieved_chunks),
                    "used_chunks": response["used_chunks"],
                    "citation_count": len(response["citations"]),
                },
                metadata={
                    "model": response["model"],
                    "generation_status": "success",
                    "retrieval_status": (
                        "success" if retrieved_chunks else "no_results"
                    ),
                },
            )

            return response

        except HTTPException:
            raise

        except Exception:
            logger.exception("RAG request failed.")

            update_observation(
                trace,
                safe_output_data={
                    "status": "error",
                    "error_type": "RAGRequestError",
                },
                metadata={
                    "generation_status": "error",
                },
            )

            raise HTTPException(
                status_code=503,
                detail=(
                    "The RAG request is temporarily unavailable. "
                    "Check backend logs and external service status."
                ),
            )
