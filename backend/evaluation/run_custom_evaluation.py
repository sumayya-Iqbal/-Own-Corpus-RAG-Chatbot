"""Run the live RAG pipeline against the golden dataset.

Requires a reachable PostgreSQL/pgvector database, indexed sample handbook,
embedding model availability, and Gemini API credentials.
"""
import sys
from pathlib import Path
from datetime import datetime, timezone

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import SessionLocal
from app.db.models import Document
from sqlalchemy import select
from app.ingestion.embeddings import get_embedding_model
from app.retrieval.search import search_similar_chunks
from app.generation.service import generate_answer
from backend.evaluation.common import load_dataset, retrieval_rank, keyword_coverage, RESULTS_DIR, safe_write_json


def main():
    dataset = load_dataset()
    db = SessionLocal()
    records = []
    try:
        # Evaluate against the intended included handbook, not unrelated files
        # that may also exist in the user's personal knowledge base.
        source_name = "Acme_Corp_Employee_Handbook_Demo_v1.0.docx"
        source_document = db.scalar(
            select(Document).where(Document.filename == source_name, Document.status == "indexed")
        )
        if source_document is None:
            raise SystemExit(
                f"Upload and index {source_name} before running the golden evaluation."
            )
        # Fail early and clearly if the embedding model cannot be loaded.
        get_embedding_model()
        for item in dataset:
            try:
                chunks = search_similar_chunks(
                    item["question"], db, top_k=10, document_id=source_document.id
                )
                answer_result = generate_answer(
                    item["question"], chunks, document_id=source_document.id
                )
                rank = retrieval_rank(chunks, item["source_terms"])
                coverage = keyword_coverage(answer_result["answer"], item["source_terms"])
                records.append({
                    **item,
                    "retrieved_contexts": [chunk["content"] for chunk in chunks],
                    "retrieved_chunks": chunks,
                    "response": answer_result["answer"],
                    "citations": answer_result["citations"],
                    "refused": answer_result["refused"],
                    "retrieval_hit": rank is not None,
                    "first_relevant_rank": rank,
                    "keyword_coverage": coverage,
                    "execution_status": "success",
                })
            except Exception as exc:
                records.append({
                    **item,
                    "retrieved_contexts": [],
                    "retrieved_chunks": [],
                    "response": None,
                    "citations": [],
                    "refused": None,
                    "execution_status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                })
            safe_write_json(RESULTS_DIR / "custom_evaluation_latest.json", {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "top_k": 10,
                "dataset_count": len(dataset),
                "records": records,
            })
    finally:
        db.close()

    successful = [r for r in records if r["execution_status"] == "success"]
    answerable = [r for r in successful if r["answerable"]]
    unanswerable = [r for r in successful if not r["answerable"]]
    hit_rate = sum(r["retrieval_hit"] for r in answerable) / len(answerable) if answerable else None
    reciprocal = [1 / r["first_relevant_rank"] for r in answerable if r["first_relevant_rank"]]
    mrr = sum(reciprocal) / len(answerable) if answerable else None
    refusal_accuracy = sum(bool(r["refused"]) for r in unanswerable) / len(unanswerable) if unanswerable else None
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(dataset),
        "successful": len(successful),
        "failed": len(records) - len(successful),
        "retrieval_hit_rate_at_10": hit_rate,
        "mrr_at_10": mrr,
        "mean_answer_keyword_coverage": (
            sum(r["keyword_coverage"] for r in answerable) / len(answerable) if answerable else None
        ),
        "refusal_accuracy": refusal_accuracy,
        "top_k": 10,
        "records": records,
        "limitations": [
            "Keyword matching is a diagnostic, not a semantic correctness metric.",
            "One source document and a small manually authored dataset do not establish generalization.",
            "Run RAGAS and independent judge evaluation separately."
        ],
    }
    safe_write_json(RESULTS_DIR / "custom_evaluation_summary.json", summary)
    print("Evaluation summary:")
    for key, value in summary.items():
        if key != "records":
            print(f"{key}: {value}")


if __name__ == "__main__":
    main()
