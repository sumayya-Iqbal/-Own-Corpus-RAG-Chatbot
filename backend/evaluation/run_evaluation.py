
"""
Golden Dataset Evaluation Runner

Evaluates:
1. Retrieval Hit Rate@K
2. Mean Reciprocal Rank (MRR)
3. Answer Keyword Coverage
4. Unanswerable-question Refusal Accuracy

Uses the existing Neon database and Gemini generation service.
"""

import json
import re
import time
import argparse

from pathlib import Path
from datetime import datetime, timezone

from app.db.database import SessionLocal
from app.retrieval.search import search_similar_chunks
from app.generation.service import generate_answer


# Evaluation folder and files
BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "golden_dataset.json"
RESULTS_PATH = BASE_DIR / "results.json"

# Gemini free-tier rate-limit settings
REQUEST_INTERVAL = 5
MAX_RETRIES = 3
RETRY_BUFFER = 5


def normalize(text: str) -> str:
    """Normalize text to make keyword comparisons easier."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def keyword_matches(text: str, keywords: list[str]) -> list[str]:
    """Return expected keywords found in the supplied text."""
    normalized_text = normalize(text)

    return [
        keyword
        for keyword in keywords
        if normalize(keyword) in normalized_text
    ]


def reciprocal_rank(chunks: list[dict], keywords: list[str]) -> float:
    """Find the rank of the first retrieved chunk containing an expected keyword."""

    for rank, chunk in enumerate(chunks, start=1):
        matches = keyword_matches(
            chunk.get("content", ""),
            keywords,
        )

        if matches:
            return 1 / rank

    return 0.0


def get_retry_delay(error: Exception) -> int:
    """
    Extract Gemini's suggested retry time from its error message.

    If no retry time is available, wait 60 seconds.
    """
    error_text = str(error)

    patterns = [
        r"retry in ([\d.]+)s",
        r'"retryDelay":\s*"(\d+)s"',
    ]

    for pattern in patterns:
        match = re.search(pattern, error_text, re.IGNORECASE)

        if match:
            return int(float(match.group(1))) + RETRY_BUFFER

    return 60


def generate_with_retry(question: str, retrieved_chunks: list[dict]) -> dict:
    """
    Generate an answer using Gemini.

    If Gemini returns a rate-limit error, wait and retry.
    Other errors are raised immediately.
    """

    # Keep a gap between normal Gemini requests.
    time.sleep(REQUEST_INTERVAL)

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            return generate_answer(
                question=question,
                retrieved_chunks=retrieved_chunks,
            )

        except Exception as error:

            error_text = str(error).upper()

            is_rate_limit = (
                "429" in error_text
                or "RESOURCE_EXHAUSTED" in error_text
                or "RATE LIMIT" in error_text
            )

            # Do not retry unrelated errors.
            if not is_rate_limit:
                raise

            if attempt == MAX_RETRIES:
                raise

            wait_seconds = get_retry_delay(error)

            print(
                f"  Gemini rate limit reached. "
                f"Retry {attempt}/{MAX_RETRIES - 1} "
                f"in {wait_seconds} seconds..."
            )

            time.sleep(wait_seconds)


def evaluate(top_k: int = 5, limit: int | None = None):
    """Run the golden dataset against the existing RAG services."""

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    questions = dataset["questions"]

    if limit is not None:
        questions = questions[:limit]

    results = []

    retrieval_hits = []
    reciprocal_ranks = []
    answer_coverages = []

    refusal_correct = []
    answerable_success = []

    print("\nStarting RAG evaluation...")
    print(f"Questions: {len(questions)}")
    print(f"Retrieval top K: {top_k}")
    print(f"Gemini retry attempts: {MAX_RETRIES}\n")

    db = SessionLocal()

    try:
        for index, item in enumerate(questions, start=1):

            question = item["question"]
            expected_keywords = item["expected_keywords"]
            is_answerable = item["answerable"]

            print(f"[{index}/{len(questions)}] {question}")

            try:
                # STEP 1: Retrieve relevant document chunks.
                retrieved_chunks = search_similar_chunks(
                    question=question,
                    db=db,
                    top_k=top_k,
                )

                # STEP 2: Measure retrieval quality.
                if is_answerable:

                    rank_score = reciprocal_rank(
                        retrieved_chunks,
                        expected_keywords,
                    )

                    retrieval_hit = rank_score > 0

                    retrieval_hits.append(int(retrieval_hit))
                    reciprocal_ranks.append(rank_score)

                else:
                    retrieval_hit = None
                    rank_score = None

                # STEP 3: Generate an answer using Gemini.
                # This function handles rate limits and retries.
                generated = generate_with_retry(
                    question=question,
                    retrieved_chunks=retrieved_chunks,
                )

                answer = generated.get("answer", "")
                refused = generated.get("refused", False)

                # STEP 4: Evaluate answer quality.
                if is_answerable:

                    matched_keywords = keyword_matches(
                        answer,
                        expected_keywords,
                    )

                    coverage = (
                        len(matched_keywords) / len(expected_keywords)
                        if expected_keywords else 0
                    )

                    answer_coverages.append(coverage)

                    # Basic keyword-based success indicator.
                    success = (
                        not refused and coverage >= 0.40
                    )

                    answerable_success.append(int(success))

                    refusal_is_correct = None

                else:
                    matched_keywords = []
                    coverage = None

                    # An unanswerable question should be refused.
                    refusal_is_correct = bool(refused)

                    refusal_correct.append(
                        int(refusal_is_correct)
                    )

                    success = None

                results.append({
                    "id": item["id"],
                    "question": question,
                    "answerable": is_answerable,
                    "expected_source": item["expected_source"],
                    "retrieved_chunks": len(retrieved_chunks),
                    "retrieval_hit": retrieval_hit,
                    "reciprocal_rank": rank_score,
                    "generated_answer": answer,
                    "refused": refused,
                    "matched_keywords": matched_keywords,
                    "answer_keyword_coverage": coverage,
                    "answer_success": success,
                    "refusal_correct": refusal_is_correct,
                    "citations": generated.get("citations", []),
                    "error": None,
                })

            except Exception as error:

                print(f"  ERROR: {error}")

                # Record the error separately.
                # Do not count it as an answer or refusal failure.
                results.append({
                    "id": item["id"],
                    "question": question,
                    "answerable": is_answerable,
                    "expected_source": item["expected_source"],
                    "retrieved_chunks": 0,
                    "retrieval_hit": None,
                    "reciprocal_rank": None,
                    "generated_answer": None,
                    "refused": None,
                    "matched_keywords": [],
                    "answer_keyword_coverage": None,
                    "answer_success": None,
                    "refusal_correct": None,
                    "citations": [],
                    "error": str(error),
                })

    finally:
        db.close()

    # STEP 5: Calculate aggregate metrics.
    def average(values):
        return (
            round(sum(values) / len(values), 4)
            if values else 0.0
        )

    successful_count = sum(
        1 for result in results
        if result.get("error") is None
    )

    error_count = len(results) - successful_count

    report = {
        "dataset_name": dataset["dataset_name"],
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
        "total_questions": len(questions),
        "successful_evaluations": successful_count,
        "failed_evaluations": error_count,
        "top_k": top_k,

        "retrieval_metrics": {
            "retrieval_hit_rate_at_k": average(retrieval_hits),
            "mean_reciprocal_rank": average(reciprocal_ranks),
            "evaluated_answerable_questions": len(retrieval_hits),
        },

        "answer_metrics": {
            "average_keyword_coverage": average(answer_coverages),
            "answer_success_rate": average(answerable_success),
            "evaluated_answerable_questions": len(answer_coverages),
        },

        "refusal_metrics": {
            "refusal_accuracy": average(refusal_correct),
            "evaluated_unanswerable_questions": len(refusal_correct),
        },

        "results": results,
    }

    # STEP 6: Save the complete report.
    with open(RESULTS_PATH, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    # STEP 7: Display summary.
    print("\n========== EVALUATION SUMMARY ==========")

    print(f"Total questions: {report['total_questions']}")
    print(f"Successful evaluations: {successful_count}")
    print(f"Failed evaluations: {error_count}")

    print(
        "Retrieval Hit Rate@K:",
        report["retrieval_metrics"]["retrieval_hit_rate_at_k"],
    )

    print(
        "Mean Reciprocal Rank:",
        report["retrieval_metrics"]["mean_reciprocal_rank"],
    )

    print(
        "Average Answer Keyword Coverage:",
        report["answer_metrics"]["average_keyword_coverage"],
    )

    print(
        "Answer Success Rate:",
        report["answer_metrics"]["answer_success_rate"],
    )

    print(
        "Refusal Accuracy:",
        report["refusal_metrics"]["refusal_accuracy"],
    )

    print(f"\nDetailed report saved to: {RESULTS_PATH}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Evaluate the Acme Corp RAG chatbot."
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of chunks to retrieve.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Run only the first N questions.",
    )

    args = parser.parse_args()

    evaluate(
        top_k=args.top_k,
        limit=args.limit,
    )
