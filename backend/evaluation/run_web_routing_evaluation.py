
"""Evaluate the Gemini agent router against the web-routing golden set.

Uses real PostgreSQL/pgvector retrieval and the existing Gemini router.
Does not call Tavily or generate web answers.
"""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agent.router import route_question
from app.db.database import SessionLocal
from app.retrieval.search import search_similar_chunks


DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "web_routing_golden_set.json"
)

RESULTS_DIR = PROJECT_ROOT / "evaluation" / "results"

RESULTS_PATH = RESULTS_DIR / "web_routing_results_reproduced.json"
SUMMARY_PATH = RESULTS_DIR / "web_routing_summary_reproduced.json"

TOP_K = 10
VALID_ROUTES = {"documents", "web", "neither"}


def load_dataset():
    """Load and validate the routing golden dataset."""

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Golden dataset not found: {DATASET_PATH}"
        )

    dataset = json.loads(
        DATASET_PATH.read_text(encoding="utf-8-sig")
    )

    questions = dataset.get("questions")

    if not isinstance(questions, list) or not questions:
        raise ValueError("Dataset contains no questions.")

    for item in questions:
        if item.get("expected_route") not in VALID_ROUTES:
            raise ValueError(
                f"Invalid expected route in test {item.get('id')}"
            )

    return questions


def evaluate_question(item):
    """Retrieve real evidence and ask Gemini to select a route."""

    question = item["question"]
    expected_route = item["expected_route"]

    record = {
        "id": item["id"],
        "question": question,
        "expected_route": expected_route,
        "predicted_route": None,
        "correct": None,
        "retrieved_chunk_count": 0,
        "retrieval_latency_seconds": None,
        "routing_latency_seconds": None,
        "total_latency_seconds": None,
        "reason": "",
        "model": "",
    }

    total_start = time.perf_counter()
    retrieval_start = time.perf_counter()
    db = None

    try:
        db = SessionLocal()

        chunks = search_similar_chunks(
            question=question,
            db=db,
            top_k=TOP_K,
        )

        record["retrieved_chunk_count"] = len(chunks)

    finally:
        if db is not None:
            db.close()

    record["retrieval_latency_seconds"] = round(
        time.perf_counter() - retrieval_start, 4
    )

    routing_result = route_question(
        question=question,
        retrieved_chunks=chunks,
    )

    predicted_route = routing_result["route"]

    record.update({
        "predicted_route": predicted_route,
        "correct": predicted_route == expected_route,
        "routing_latency_seconds": routing_result[
            "latency_seconds"
        ],
        "reason": routing_result.get("reason", ""),
        "model": routing_result.get("model", ""),
        "total_latency_seconds": round(
            time.perf_counter() - total_start, 4
        ),
    })

    return record


def build_summary(records):
    """Calculate accuracy using successfully evaluated questions."""

    successful = [
        record for record in records
        if record["predicted_route"] in VALID_ROUTES
    ]

    failed = len(records) - len(successful)
    correct = sum(
        record["correct"] is True for record in successful
    )

    route_breakdown = {}

    for route in sorted(VALID_ROUTES):
        route_records = [
            record for record in successful
            if record["expected_route"] == route
        ]

        route_correct = sum(
            record["correct"] is True
            for record in route_records
        )

        route_breakdown[route] = {
            "total": len(route_records),
            "correct": route_correct,
            "accuracy": round(
                route_correct / len(route_records), 4
            ) if route_records else None,
        }

    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(records),
        "successful": len(successful),
        "failed": failed,
        "correct": correct,
        "accuracy": round(
            correct / len(successful), 4
        ) if successful else None,
        "top_k": TOP_K,
        "route_breakdown": route_breakdown,
    }


def main():
    print("=" * 60)
    print("AGENTIC WEB SEARCH ROUTING EVALUATION")
    print("=" * 60)

    questions = load_dataset()

    print(f"Loaded {len(questions)} golden questions.")
    print(f"Retrieval top_k: {TOP_K}")
    print("Using real database retrieval and Gemini routing.\n")

    records = []

    for index, item in enumerate(questions, start=1):
        print(
            f"[{index}/{len(questions)}] "
            f"{item['id']}: {item['question']}"
        )

        try:
            record = evaluate_question(item)

        except Exception as exc:
            print(f"  ERROR: {type(exc).__name__}: {exc}")

            record = {
                "id": item["id"],
                "question": item["question"],
                "expected_route": item["expected_route"],
                "predicted_route": None,
                "correct": None,
                "error": f"{type(exc).__name__}: {exc}",
            }

        records.append(record)

        if record["predicted_route"] in VALID_ROUTES:
            status = "PASS" if record["correct"] else "FAIL"

            print(
                f"  Expected: {record['expected_route']} | "
                f"Predicted: {record['predicted_route']} | "
                f"{status}"
            )

        print("")

    summary = build_summary(records)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    RESULTS_PATH.write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    SUMMARY_PATH.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(json.dumps(summary, indent=2))

    print("\nSaved detailed results:")
    print(RESULTS_PATH)

    print("\nSaved summary:")
    print(SUMMARY_PATH)


if __name__ == "__main__":
    main()
