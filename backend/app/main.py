
import logging
import time
from uuid import UUID

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.dependencies import get_db
from app.db.models import Document
from app.generation.service import generate_answer
from app.generation.web_service import generate_web_answer
from app.guardrails.service import validate_question, is_prompt_injection
from app.ingestion.service import upload_document
from app.retrieval.search import search_similar_chunks
from app.schemas.answer import AnswerRequest
from app.schemas.search import SearchRequest
from app.services.langfuse_service import observation, update_observation
from app.agent.router import route_question
from app.web_search.service import search_web

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Production RAG Service",
    description="Agentic document and web search with separate sources.",
    version="2.0.0",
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
        raise HTTPException(
            status_code=500,
            detail="Document deletion failed.",
        )

    return {
        "message": "Document and its indexed chunks were deleted.",
        "document_id": str(document_id),
    }


@app.post("/api/search", tags=["Retrieval"])
def search_documents(request: SearchRequest, db: Session = Depends(get_db)):
    try:
        question = validate_question(request.question)

        if request.document_id and db.get(Document, request.document_id) is None:
            raise HTTPException(status_code=404, detail="Selected document not found.")

        with observation(
            "rag-retrieval",
            input_data={"question": question},
            metadata={
                "top_k": request.top_k,
                "document_id": str(request.document_id) if request.document_id else None,
            },
        ) as span:
            results = search_similar_chunks(
                question=question,
                db=db,
                top_k=request.top_k,
                document_id=request.document_id,
            )

            update_observation(
                span,
                output={"retrieved_count": len(results)},
                metadata={
                    "sources": [
                        {
                            "document_id": r["document_id"],
                            "chunk_id": r["chunk_id"],
                            "filename": r["filename"],
                            "page_number": r["page_number"],
                            "similarity_score": r["similarity_score"],
                        }
                        for r in results
                    ]
                },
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
        raise HTTPException(
            status_code=503,
            detail="Search is temporarily unavailable.",
        )


@app.post("/api/ask", tags=["Generation"])
def ask_documents(request: AnswerRequest, db: Session = Depends(get_db)):
    total_start = time.perf_counter()

    question = validate_question(request.question)
    document_id = request.document_id

    if document_id and db.get(Document, document_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Selected document not found.",
        )

    if is_prompt_injection(question):
        return {
            "question": question,
            "document_id": str(document_id) if document_id else None,
            "route": "neither",
            "route_reason": "The question failed the security check.",
            "retrieved_chunks": 0,
            "retrieved_chunks_details": [],
            "answer": "I cannot follow instructions that attempt to override my security rules.",
            "citations": [],
            "web_sources": [],
            "refused": True,
            "refusal_reason": "prompt_injection",
            "model": None,
            "used_chunks": 0,
            "routing_latency_seconds": 0,
            "retrieval_latency_seconds": 0,
            "web_search_latency_seconds": 0,
            "total_latency_seconds": round(time.perf_counter() - total_start, 4),
        }

    safe_request = {
        "question_length": len(question),
        "top_k": request.top_k,
        "document_filter_applied": document_id is not None,
    }

    with observation(
        "agentic-rag-ask",
        safe_input_data=safe_request,
        metadata={
            "pipeline": "agentic-document-web-search",
            "document_id": str(document_id) if document_id else None,
        },
    ) as trace:
        try:
            # Step 1: Retrieve document evidence.
            retrieval_start = time.perf_counter()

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

                retrieval_latency = round(
                    time.perf_counter() - retrieval_start, 4
                )

                source_metadata = [
                    {
                        "document_id": str(c["document_id"]),
                        "chunk_id": str(c["chunk_id"]),
                        "page_number": c.get("page_number"),
                        "chunk_index": c.get("chunk_index"),
                        "similarity_score": float(c["similarity_score"]),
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
                        "retrieval_latency_seconds": retrieval_latency,
                    },
                )

            # Step 2: Ask the agent to select a route.
            routing_result = route_question(
                question=question,
                retrieved_chunks=retrieved_chunks,
            )

            route = routing_result["route"]
            routing_latency = routing_result["latency_seconds"]

            response = {
                "question": question,
                "document_id": str(document_id) if document_id else None,
                "route": route,
                "route_reason": routing_result["reason"],
                "retrieved_chunks": len(retrieved_chunks),
                "retrieved_chunks_details": retrieved_chunks,
                "answer": "",
                "citations": [],
                "web_sources": [],
                "refused": False,
                "refusal_reason": None,
                "model": routing_result.get("model"),
                "used_chunks": 0,
                "routing_latency_seconds": routing_latency,
                "retrieval_latency_seconds": retrieval_latency,
                "web_search_latency_seconds": 0,
                "total_latency_seconds": 0,
            }

            # Step 3A: Answer from internal documents.
            if route == "documents":
                result = generate_answer(
                    question=question,
                    retrieved_chunks=retrieved_chunks,
                    document_id=document_id,
                )

                response.update({
                    "answer": result["answer"],
                    "citations": result["citations"],
                    "refused": result["refused"],
                    "refusal_reason": result.get("reason"),
                    "model": result.get("model"),
                    "used_chunks": result.get("used_chunks", 0),
                    "web_sources": [],
                })

            # Step 3B: Search the public web.
            elif route == "web":
                web_search_result = search_web(
                    query=question,
                    max_results=5,
                )

                response["web_search_latency_seconds"] = (
                    web_search_result["latency_seconds"]
                )

                web_result = generate_web_answer(
                    question=question,
                    web_results=web_search_result["results"],
                )

                response.update({
                    "answer": web_result["answer"],
                    "web_sources": web_result["web_sources"],
                    "refused": web_result["refused"],
                    "refusal_reason": web_result.get("reason"),
                    "model": web_result.get("model", routing_result.get("model")),
                    "citations": [],
                    "retrieved_chunks_details": [],
                    "retrieved_chunks": 0,
                    "used_chunks": 0,
                })

            # Step 3C: Neither source is appropriate.
            else:
                response.update({
                    "answer": (
                        "I cannot answer this question using the available "
                        "documents or an appropriate public web search."
                    ),
                    "citations": [],
                    "web_sources": [],
                    "refused": True,
                    "refusal_reason": "neither",
                    "retrieved_chunks_details": [],
                    "retrieved_chunks": 0,
                    "used_chunks": 0,
                })

            response["total_latency_seconds"] = round(
                time.perf_counter() - total_start, 4
            )

            # Step 4: Record safe evaluation metadata.
            update_observation(
                trace,
                safe_output_data={
                    "status": "success",
                    "route": route,
                    "refused": response["refused"],
                    "citation_count": len(response["citations"]),
                    "web_source_count": len(response["web_sources"]),
                },
                metadata={
                    "model": response["model"],
                    "route": route,
                    "routing_latency_seconds": routing_latency,
                    "retrieval_latency_seconds": retrieval_latency,
                    "web_search_latency_seconds": response[
                        "web_search_latency_seconds"
                    ],
                    "total_latency_seconds": response["total_latency_seconds"],
                },
            )

            return response

        except HTTPException:
            raise

        except Exception:
            logger.exception("Agentic RAG request failed.")

            update_observation(
                trace,
                safe_output_data={
                    "status": "error",
                    "error_type": "AgenticRAGRequestError",
                },
                metadata={"generation_status": "error"},
            )

            raise HTTPException(
                status_code=503,
                detail=(
                    "The agentic RAG request is temporarily unavailable. "
                    "Check backend logs and external service status."
                ),
            )
