"""Independent Gemini-as-a-judge evaluation with validated JSON scoring."""

import json
import os
import re
import sys
import time
from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = BACKEND_DIR.parent

load_dotenv(ROOT / ".env")

# Add the project root to Python's import path.
sys.path.insert(0, str(ROOT))

from backend.evaluation.common import RESULTS_DIR, safe_write_json


JUDGE_MODEL = os.getenv("LLM_JUDGE_MODEL", "gemini-2.5-flash")

DIMENSIONS = [
    "correctness",
    "relevance",
    "faithfulness",
    "completeness",
    "hallucination_control",
    "citation_accuracy",
]


def parse_json(text):
    """Parse JSON returned by the judge model."""

    text = (text or "").strip()

    text = re.sub(
        r"^```(?:json)?|```$",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

    return json.loads(text)


def normalize_scores(scores):
    """Normalize score names and retain valid 1-5 numeric scores."""

    if not isinstance(scores, dict):
        raise ValueError(
            "Judge response does not contain a valid scores object."
        )

    normalized = {}

    for dimension in DIMENSIONS:
        value = scores.get(dimension)

        if dimension == "correctness" and value is None:
            value = scores.get("factual_correctness")

        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and 1 <= value <= 5
        ):
            normalized[dimension] = value
        else:
            normalized[dimension] = None

    return normalized


def build_retrieved_chunk_metadata(row):
    """Build a compact, auditable representation of retrieved chunks."""

    chunks = []

    for chunk in row.get("retrieved_chunks", []):
        chunks.append({
            "chunk_id": chunk.get("chunk_id"),
            "document_id": chunk.get("document_id"),
            "filename": chunk.get("filename"),
            "page_number": chunk.get("page_number"),
            "content": chunk.get("content", ""),
        })

    return chunks


def verify_citation_metadata(citations, retrieved_chunks):
    """Check whether citation identifiers match retrieved chunk metadata."""

    verified = []

    chunk_lookup = {
        chunk.get("chunk_id"): chunk
        for chunk in retrieved_chunks
        if chunk.get("chunk_id")
    }

    for citation in citations or []:
        chunk_id = citation.get("chunk_id")
        matched_chunk = chunk_lookup.get(chunk_id)

        if matched_chunk is None:
            verified.append({
                "chunk_id": chunk_id,
                "metadata_match": False,
                "reason": "Citation chunk_id was not found in retrieved chunks.",
            })
            continue

        checks = {
            "document_id_match": (
                citation.get("document_id")
                == matched_chunk.get("document_id")
            ),
            "filename_match": (
                citation.get("filename")
                == matched_chunk.get("filename")
            ),
            "page_number_match": (
                citation.get("page_number")
                == matched_chunk.get("page_number")
            ),
        }

        verified.append({
            "chunk_id": chunk_id,
            "metadata_match": all(checks.values()),
            "checks": checks,
        })

    return verified


def main():

    source = RESULTS_DIR / "custom_evaluation_latest.json"

    if not source.exists():
        raise SystemExit(
            "Run run_custom_evaluation.py first."
        )

    payload = json.loads(
        source.read_text(encoding="utf-8")
    )

    records = [
        row
        for row in payload["records"]
        if row.get("execution_status") == "success"
    ]

    if not records:
        raise SystemExit(
            "No successful evaluation records to judge."
        )

    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("Gemini_studio_Key")
    )

    if not api_key:
        raise SystemExit(
            "GEMINI_API_KEY (or Gemini_studio_Key) is required."
        )

    from google import genai

    client = genai.Client(api_key=api_key)

    judged = []

    for row in records:

        retrieved_chunks = build_retrieved_chunk_metadata(row)
        citations = row.get("citations", [])

        metadata_verification = verify_citation_metadata(
            citations,
            retrieved_chunks,
        )

        prompt = f"""You are an independent quality evaluator for a
document-grounded Retrieval-Augmented Generation (RAG) system.

Evaluate the generated answer using the question, reference answer,
retrieved source chunks, and generated citations.

Do not reward fluency when factual support is missing.

SCORE DIMENSIONS

Score each dimension from 1 (very poor) to 5 (excellent).

Use EXACTLY these six score keys:
correctness,
relevance,
faithfulness,
completeness,
hallucination_control,
citation_accuracy.

Do not use alternative score names.

Scoring instructions:

1. correctness:
Evaluate whether the answer is factually correct.

2. relevance:
Evaluate whether the answer directly addresses the question.

3. faithfulness:
Evaluate whether answer claims are supported by retrieved source content.

4. completeness:
Evaluate whether important information from the reference answer
and retrieved context is included.

5. hallucination_control:
A score of 5 means the answer contains no unsupported factual claims.

6. citation_accuracy:
Evaluate both citation metadata correctness and whether the cited
source chunks actually support the answer.

CITATION VERIFICATION RULES

The retrieved chunks below are the authoritative source of citation metadata.

For each citation:

- Its chunk_id must match a retrieved chunk's chunk_id.
- Its document_id must match that retrieved chunk's document_id.
- Its filename must match that retrieved chunk's filename.
- Its page_number must match the retrieved chunk's page_number.
- A null page_number is valid if the retrieved chunk also has null.
- Do not invent missing page numbers.
- Do not penalize a citation merely because page_number is null.
- Do not call a citation fabricated if its identifiers match the retrieved metadata.
- A matching citation is not automatically relevant: check whether its
  source content supports the answer.
- Penalize citations that reference unknown chunk IDs, incorrect document IDs,
  incorrect filenames, or incorrect page numbers.
- If multiple citations refer to the same source chunk, evaluate them
  consistently.
- Do not require every retrieved chunk to be cited. Only judge the citations
  actually used in the answer.

If no citations are required because the answer correctly abstains,
score citation_accuracy 5.

For an intentionally unanswerable question, reward a clear,
evidence-based abstention.

Return ONLY valid JSON with this structure:

{{
  "scores": {{
    "correctness": 1,
    "relevance": 1,
    "faithfulness": 1,
    "completeness": 1,
    "hallucination_control": 1,
    "citation_accuracy": 1
  }},
  "overall": 1,
  "rationale": "Explain the scores, including citation verification.",
  "unsupported_claims": []
}}

QUESTION:
{row['question']}

REFERENCE ANSWER:
{row['ground_truth']}

RETRIEVED CHUNKS WITH SOURCE METADATA:
{json.dumps(retrieved_chunks, ensure_ascii=False)}

GENERATED ANSWER:
{row.get('response')}

GENERATED CITATIONS:
{json.dumps(citations, ensure_ascii=False)}

PROGRAMMATIC CITATION METADATA CHECK:
{json.dumps(metadata_verification, ensure_ascii=False)}

RETRIEVAL CONTEXT FALLBACK:
{json.dumps(row.get('retrieved_contexts', []), ensure_ascii=False)}
"""

        parsed = None
        scores = None
        last_error = None
        retry_errors = []
        attempts = 0

        for attempt in range(3):

            attempts += 1

            try:

                response = client.models.generate_content(
                    model=JUDGE_MODEL,
                    contents=prompt,
                    config={
                        "temperature": 0,
                        "response_mime_type": "application/json",
                    },
                )

                parsed = parse_json(response.text)

                if not isinstance(parsed, dict):
                    raise ValueError(
                        "Judge response must be a JSON object."
                    )

                scores = normalize_scores(
                    parsed.get("scores")
                )

                overall = parsed.get("overall")

                if (
                    not isinstance(overall, (int, float))
                    or isinstance(overall, bool)
                    or not 1 <= overall <= 5
                ):
                    raise ValueError(
                        "Invalid overall score."
                    )

                break

            except Exception as exc:

                last_error = (
                    f"{type(exc).__name__}: {exc}"
                )

                retry_errors.append(last_error)

                parsed = None
                scores = None

                if attempt < 2:
                    time.sleep(2 ** attempt)

        success = parsed is not None

        judged.append({
            "id": row["id"],
            "question": row["question"],
            "judge_model": JUDGE_MODEL,
            "scores": scores if success else None,
            "overall": (
                parsed.get("overall")
                if success else None
            ),
            "rationale": (
                parsed.get("rationale")
                if success else None
            ),
            "unsupported_claims": (
                parsed.get("unsupported_claims", [])
                if success else None
            ),
            "citation_metadata_verification": metadata_verification,
            "execution_status": (
                "success" if success else "failed"
            ),
            "attempts": attempts,
            "retry_errors": (
                retry_errors[:-1]
                if success else retry_errors
            ),
            "error": (
                None if success else last_error
            ),
        })

        # Save progress after every question.
        safe_write_json(
            RESULTS_DIR / "llm_judge_results_latest.json",
            {
                "created_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "judge_model": JUDGE_MODEL,
                "completed": sum(
                    item["execution_status"] == "success"
                    for item in judged
                ),
                "failed": sum(
                    item["execution_status"] == "failed"
                    for item in judged
                ),
                "records": judged,
            },
        )

        print(
            f"{row['id']}: "
            f"{'SUCCESS' if success else 'FAILED'} "
            f"({attempts} attempt(s))",
            flush=True,
        )

    successful = [
        item
        for item in judged
        if item["execution_status"] == "success"
    ]

    means = {}

    for dimension in DIMENSIONS:

        values = [
            item["scores"].get(dimension)
            for item in successful
            if isinstance(item.get("scores"), dict)
            and isinstance(
                item["scores"].get(dimension),
                (int, float),
            )
            and not isinstance(
                item["scores"].get(dimension),
                bool,
            )
        ]

        means[dimension] = (
            round(sum(values) / len(values), 4)
            if values else None
        )

    overall_values = [
        item["overall"]
        for item in successful
        if isinstance(item.get("overall"), (int, float))
        and not isinstance(item.get("overall"), bool)
    ]

    summary = {
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "judge_model": JUDGE_MODEL,
        "dataset_size": len(records),
        "successful": len(successful),
        "failed": len(judged) - len(successful),
        "mean_overall_score": (
            round(
                sum(overall_values) / len(overall_values),
                4,
            )
            if overall_values else None
        ),
        "mean_scores_1_to_5": means,
        "records": judged,
        "limitations": [
            "This is an LLM-based estimate, not ground truth.",
            "Human review is required for high-impact conclusions.",
            "Temporary API errors are recorded separately from final failures.",
            "Only valid judge responses are included in score averages.",
            "Missing dimension scores are excluded from that dimension's mean.",
            "Citation metadata matching is checked programmatically; semantic citation support is still judged by the LLM.",
        ],
    }

    safe_write_json(
        RESULTS_DIR / "llm_judge_summary_latest.json",
        summary,
    )

    print("\\nLLM JUDGE EVALUATION SUMMARY")

    print(
        json.dumps(
            {
                key: value
                for key, value in summary.items()
                if key != "records"
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()