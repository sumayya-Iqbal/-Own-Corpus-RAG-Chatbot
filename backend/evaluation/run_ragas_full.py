
import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

from ragas.llms import llm_factory
from ragas.embeddings.base import BaseRagasEmbedding
from ragas.metrics.collections import (
    Faithfulness,
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
)


# --------------------------------------------------
# 1. Configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVALUATION_DIR = PROJECT_ROOT / "backend" / "evaluation"

RESULTS_FILE = EVALUATION_DIR / "results_top10_full.json"
GOLDEN_FILE = EVALUATION_DIR / "golden_dataset.json"
SMOKE_FILE = EVALUATION_DIR / "results_ragas_smoke_test.json"

# Existing checkpoint is preserved and updated.
OUTPUT_FILE = EVALUATION_DIR / "results_ragas_full.json"

MODEL_NAME = "intfloat/multilingual-e5-small"
LLM_MODEL = "gemini-3.5-flash-lite"

METRIC_NAMES = [
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "context_recall",
]


# --------------------------------------------------
# 2. E5 embedding adapter
# --------------------------------------------------

class E5RagasEmbeddings(BaseRagasEmbedding):
    """RAGAS adapter using the existing E5 embedding model."""

    def __init__(self):
        super().__init__()
        self.model = SentenceTransformer(MODEL_NAME)

    def embed_text(self, text, **kwargs):
        vector = self.model.encode(
            f"query: {text}",
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vector.tolist()

    async def aembed_text(self, text, **kwargs):
        return self.embed_text(text, **kwargs)


# --------------------------------------------------
# 3. Load eligible evaluation records
# --------------------------------------------------

def load_records():

    with open(RESULTS_FILE, "r", encoding="utf-8") as file:
        results_data = json.load(file)

    with open(GOLDEN_FILE, "r", encoding="utf-8") as file:
        golden_data = json.load(file)

    golden_by_id = {
        str(item["id"]): item
        for item in golden_data["questions"]
    }

    eligible_records = []

    for result in results_data["results"]:

        record_id = str(result["id"])
        golden = golden_by_id.get(record_id)

        if not golden:
            continue

        if not golden.get("answerable"):
            continue

        if not result.get("generated_answer"):
            continue

        contexts = result.get("retrieved_contexts") or []

        if not contexts:
            continue

        reference = golden.get("expected_answer")

        if not reference:
            continue

        eligible_records.append({
            "id": result["id"],
            "user_input": result["question"],
            "response": result["generated_answer"],
            "retrieved_contexts": contexts,
            "reference": reference,
        })

    return eligible_records


# --------------------------------------------------
# 4. Checkpoint management
# --------------------------------------------------

def save_checkpoint(data):

    temporary_file = OUTPUT_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    temporary_file.replace(OUTPUT_FILE)


def load_checkpoint():

    if OUTPUT_FILE.exists():

        with open(OUTPUT_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if data.get("model") != LLM_MODEL:
            raise ValueError(
                "Existing checkpoint uses a different LLM model."
            )

        if data.get("embedding_model") != MODEL_NAME:
            raise ValueError(
                "Existing checkpoint uses a different embedding model."
            )

        if "records" not in data:
            raise ValueError("Checkpoint is missing its records section.")

        print("Existing checkpoint found. Resuming evaluation.")

        return data

    return {
        "evaluation_type": "RAGAS full evaluation",
        "ragas_version": "0.4.4",
        "model": LLM_MODEL,
        "embedding_model": MODEL_NAME,
        "total_eligible_records": 0,
        "records": {},
    }


# --------------------------------------------------
# 5. Reuse successful smoke-test scores
# --------------------------------------------------

def reuse_smoke_test(data):

    if not SMOKE_FILE.exists():
        print("Smoke-test file not found. Record 1 will be evaluated.")
        return

    with open(SMOKE_FILE, "r", encoding="utf-8") as file:
        smoke = json.load(file)

    if smoke.get("model") != LLM_MODEL:
        print("Smoke-test model mismatch. Not reusing its scores.")
        return

    if smoke.get("embedding_model") != MODEL_NAME:
        print("Smoke-test embedding mismatch. Not reusing its scores.")
        return

    record_id = str(smoke["record_id"])

    if record_id not in data["records"]:
        data["records"][record_id] = {
            "record_id": smoke["record_id"],
            "metrics": {},
            "errors": {},
        }

    target = data["records"][record_id]

    for metric_name, score in smoke["metrics"].items():

        if metric_name in METRIC_NAMES:
            target["metrics"].setdefault(metric_name, score)

    print("Reused smoke-test scores for record:", record_id)


# --------------------------------------------------
# 6. Prepare metric-specific inputs
# --------------------------------------------------

def get_metric_inputs(metric_name, record):

    if metric_name == "faithfulness":
        return {
            "user_input": record["user_input"],
            "response": record["response"],
            "retrieved_contexts": record["retrieved_contexts"],
        }

    if metric_name == "answer_relevancy":
        return {
            "user_input": record["user_input"],
            "response": record["response"],
        }

    if metric_name in ("context_precision", "context_recall"):
        return {
            "user_input": record["user_input"],
            "retrieved_contexts": record["retrieved_contexts"],
            "reference": record["reference"],
        }

    raise ValueError(f"Unknown metric: {metric_name}")


# --------------------------------------------------
# 7. Detect API quota and service errors
# --------------------------------------------------

def should_stop_evaluation(error):

    error_text = str(error).lower()

    stop_markers = [
        "429",
        "resource_exhausted",
        "rate limit",
        "requests per minute",
        "quota",
        "503",
        "service unavailable",
        "high demand",
    ]

    return any(marker in error_text for marker in stop_markers)


# --------------------------------------------------
# 8. Calculate summary averages
# --------------------------------------------------

def calculate_summary(data):

    summary = {}

    for metric_name in METRIC_NAMES:

        scores = [
            record["metrics"][metric_name]
            for record in data["records"].values()
            if metric_name in record.get("metrics", {})
        ]

        summary[metric_name] = {
            "completed_records": len(scores),
            "average_score": (
                sum(scores) / len(scores)
                if scores else None
            ),
        }

    data["summary"] = summary

    data["completed_records"] = sum(
        1
        for record in data["records"].values()
        if all(
            name in record.get("metrics", {})
            for name in METRIC_NAMES
        )
    )

    data["records_with_errors"] = sum(
        1
        for record in data["records"].values()
        if record.get("errors")
    )

    return data


# --------------------------------------------------
# 9. Main evaluation
# --------------------------------------------------

async def main():

    load_dotenv(PROJECT_ROOT / ".env")

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from .env")

    records = load_records()

    if not records:
        raise ValueError("No suitable evaluation records found.")

    print("\nEligible records:", len(records))
    print("Record IDs:", [record["id"] for record in records])

    data = load_checkpoint()

    data["total_eligible_records"] = len(records)

    # Reuse previously calculated smoke-test scores.
    reuse_smoke_test(data)
    data = calculate_summary(data)
    save_checkpoint(data)

    # Initialize Gemini.
    from google import genai

    client = genai.Client(api_key=api_key)

    llm = llm_factory(
        LLM_MODEL,
        provider="google",
        client=client,
    )

    embeddings = E5RagasEmbeddings()

    metrics = {
        "faithfulness": Faithfulness(llm=llm),

        "answer_relevancy": AnswerRelevancy(
            llm=llm,
            embeddings=embeddings,
            strictness=1,
        ),

        "context_precision": ContextPrecision(llm=llm),

        "context_recall": ContextRecall(llm=llm),
    }

    # This flag prevents further API requests after a quota/service error.
    stop_evaluation = False

    # Evaluate records one at a time.
    for index, record in enumerate(records, start=1):

        record_id = str(record["id"])

        if record_id not in data["records"]:
            data["records"][record_id] = {
                "record_id": record["id"],
                "metrics": {},
                "errors": {},
            }

        saved_record = data["records"][record_id]

        print("\n" + "=" * 50)
        print(f"Record {index}/{len(records)}: {record_id}")
        print("=" * 50)

        for metric_name, metric in metrics.items():

            # Never repeat a metric that already has a saved score.
            if metric_name in saved_record["metrics"]:
                print(
                    f"Skipping {metric_name}: "
                    f"{saved_record['metrics'][metric_name]}"
                )
                continue

            print(f"\nRunning {metric_name}...")

            try:

                metric_inputs = get_metric_inputs(
                    metric_name,
                    record,
                )

                result = await metric.ascore(**metric_inputs)

                score = float(result.value)

                saved_record["metrics"][metric_name] = score

                # Clear an old error if this metric now succeeds.
                saved_record["errors"].pop(metric_name, None)

                print(f"{metric_name}: {score}")

            except Exception as error:

                error_text = str(error)

                saved_record["errors"][metric_name] = error_text

                print(f"ERROR in {metric_name}: {error_text}")

                if should_stop_evaluation(error):
                    stop_evaluation = True

                    print(
                        "\nGemini quota or service problem detected."
                        "\nStopping further API requests."
                    )

            # Save immediately, including errors.
            data = calculate_summary(data)
            save_checkpoint(data)

            # Do not run another metric after a quota/service error.
            if stop_evaluation:
                break

        print("\nRecord checkpoint saved.")

        if stop_evaluation:
            print(
                "\nEvaluation paused safely."
                "\nPreviously saved scores are preserved."
                "\nRun again later to resume missing metrics."
            )
            break

    # Save final summary.
    data = calculate_summary(data)
    save_checkpoint(data)

    print("\n" + "=" * 50)
    print("RAGAS EVALUATION SUMMARY")
    print("=" * 50)

    print(
        "Fully completed records:",
        data["completed_records"],
        "/",
        len(records),
    )

    print("\nMetric averages:")

    for metric_name, result in data["summary"].items():

        average = result["average_score"]

        if average is None:
            print(f"{metric_name}: No successful scores")
        else:
            print(
                f"{metric_name}: {average:.4f} "
                f"({result['completed_records']} records)"
            )

    print("\nRecords with errors:", data["records_with_errors"])
    print("\nResults saved to:")
    print(OUTPUT_FILE)

    if stop_evaluation:
        print("\nStatus: PAUSED because of a Gemini API error.")
    elif data["completed_records"] == len(records):
        print("\nStatus: ALL ELIGIBLE RECORDS COMPLETED.")
    else:
        print("\nStatus: PARTIAL. Some metrics remain incomplete.")


if __name__ == "__main__":
    asyncio.run(main())
