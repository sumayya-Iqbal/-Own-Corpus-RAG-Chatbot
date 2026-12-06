"""Compare two chunking/retrieval configurations on the same handbook questions."""
import json
import sys
import argparse
import time
from pathlib import Path
from datetime import datetime, timezone

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.extractors import extract_docx
from app.ingestion.chunking import chunk_text
from app.ingestion.embeddings import get_embedding_model
from app.generation.service import generate_answer
from backend.evaluation.common import keyword_coverage
from backend.evaluation.common import load_dataset, normalize, RESULTS_DIR, safe_write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--include-generation",
        action="store_true",
        help="Also call Gemini for every question/configuration and measure keyword coverage. This uses API quota.",
    )
    args = parser.parse_args()
    doc_path = ROOT / "sample_documents/enterprise_corpus/01_HR_Employee_Services/Acme_Corp_Employee_Handbook_Demo_v1.0.docx"
    if not doc_path.exists():
        raise SystemExit(f"Evaluation source document not found: {doc_path}")
    text = "\n".join(page["text"] for page in extract_docx(str(doc_path)))
    model = get_embedding_model()
    questions = load_dataset()
    configs = [
        {"name": "A_baseline", "chunk_size": 400, "overlap": 50, "top_k": 5},
        {"name": "B_smaller_chunks", "chunk_size": 250, "overlap": 35, "top_k": 5},
    ]
    outputs = []
    for config in configs:
        chunks = chunk_text(text, model.tokenizer, config["chunk_size"], config["overlap"])
        passage_vectors = model.encode(
            [f"passage: {chunk}" for chunk in chunks],
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        ranks, similarities, latencies = [], [], []
        context_precisions, context_recalls = [], []
        answer_coverages = []
        per_question = []
        for item in questions:
            start = time.perf_counter()
            qv = model.encode([f"query: {item['question']}"], normalize_embeddings=True)[0]
            scores = passage_vectors @ qv
            ranked_indices = scores.argsort()[::-1][:config["top_k"]]
            elapsed = (time.perf_counter() - start) * 1000
            retrieved = [chunks[int(i)] for i in ranked_indices]
            ranked_scores = [float(scores[int(i)]) for i in ranked_indices]
            terms = [normalize(t) for t in item["source_terms"]]
            rank = None
            for pos, passage in enumerate(retrieved, start=1):
                norm_passage = normalize(passage)
                if any(term and term in norm_passage for term in terms):
                    rank = pos
                    break
            relevant_chunk_flags = [
                any(term and term in normalize(passage) for term in terms)
                for passage in retrieved
            ]
            covered_terms = [
                term for term in terms
                if any(term and term in normalize(passage) for passage in retrieved)
            ]
            context_precision = (
                sum(relevant_chunk_flags) / len(relevant_chunk_flags)
                if relevant_chunk_flags else 0.0
            )
            context_recall = len(set(covered_terms)) / len(set(terms)) if terms else 0.0
            if item["answerable"]:
                ranks.append(1 / rank if rank else 0)
                context_precisions.append(context_precision)
                context_recalls.append(context_recall)
            similarities.extend(ranked_scores)
            latencies.append(elapsed)
            record = {
                "id": item["id"],
                "question": item["question"],
                "first_relevant_rank": rank,
                "retrieval_hit": rank is not None,
                "keyword_context_precision_at_5": context_precision,
                "keyword_context_recall_at_5": context_recall,
                "top_scores": ranked_scores,
                "retrieved_contexts": retrieved,
                "latency_ms": round(elapsed, 3),
            }
            if args.include_generation:
                generation_chunks = [
                    {
                        "chunk_id": f"{config['name']}-{item['id']}-{position}",
                        "document_id": "offline-comparison",
                        "filename": doc_path.name,
                        "page_number": None,
                        "chunk_index": int(index),
                        "content": chunks[int(index)],
                        "similarity_score": float(scores[int(index)]),
                    }
                    for position, index in enumerate(ranked_indices, start=1)
                ]
                try:
                    answer_result = generate_answer(item["question"], generation_chunks)
                    coverage = keyword_coverage(answer_result["answer"], item["source_terms"])
                    answer_coverages.append(coverage)
                    record["generated_answer"] = answer_result["answer"]
                    record["refused"] = answer_result["refused"]
                    record["answer_keyword_coverage"] = coverage
                    record["generation_status"] = "success"
                except Exception as exc:
                    record["generation_status"] = "failed"
                    record["generation_error"] = f"{type(exc).__name__}: {exc}"
            per_question.append(record)
        answerable = [r for r in per_question if next(x for x in questions if x["id"] == r["id"])["answerable"]]
        output = {
            **config,
            "total_chunks": len(chunks),
            "answerable_questions": len(answerable),
            "hit_rate_at_5": sum(r["retrieval_hit"] for r in answerable) / len(answerable) if answerable else None,
            "mrr_at_5": sum(ranks) / len(ranks) if ranks else None,
            "mean_keyword_context_precision_at_5": sum(context_precisions) / len(context_precisions) if context_precisions else None,
            "mean_keyword_context_recall_at_5": sum(context_recalls) / len(context_recalls) if context_recalls else None,
            "mean_top_k_similarity": sum(similarities) / len(similarities) if similarities else None,
            "mean_retrieval_latency_ms": sum(latencies) / len(latencies) if latencies else None,
            "mean_answer_keyword_coverage": sum(answer_coverages) / len(answer_coverages) if answer_coverages else None,
            "generation_included": args.include_generation,
            "records": per_question,
        }
        outputs.append(output)
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(questions),
        "source_document": doc_path.name,
        "embedding_model": "intfloat/multilingual-e5-small",
        "comparison": outputs,
        "limitations": [
            "Keyword context precision/recall are approximate diagnostics, not RAGAS scores.",
            "Retrieval relevance is approximated with manually defined source terms.",
            "The comparison evaluates vector retrieval, not end-to-end answer quality.",
            "No reranker is used; configuration B tests chunk-size/overlap changes only.",
            "Answer keyword coverage is produced only with --include-generation and is not a semantic correctness metric.",
            "Latency excludes model loading and includes query encoding plus in-memory ranking."
        ],
    }
    safe_write_json(RESULTS_DIR / "retrieval_comparison_latest.json", report)
    print("Retrieval configuration comparison")
    for item in outputs:
        print(item["name"], {
            key: item[key] for key in [
                "chunk_size", "overlap", "total_chunks", "hit_rate_at_5",
                "mrr_at_5", "mean_top_k_similarity", "mean_retrieval_latency_ms"
            ]
        })


if __name__ == "__main__":
    main()
