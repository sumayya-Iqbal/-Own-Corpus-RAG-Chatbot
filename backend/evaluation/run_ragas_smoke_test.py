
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

RESULTS_FILE = PROJECT_ROOT / "backend/evaluation/results_top10_full.json"
GOLDEN_FILE = PROJECT_ROOT / "backend/evaluation/golden_dataset.json"

OUTPUT_FILE = (
    PROJECT_ROOT
    / "backend/evaluation/results_ragas_smoke_test.json"
)

MODEL_NAME = "intfloat/multilingual-e5-small"
LLM_MODEL = "gemini-3.5-flash-lite"


# --------------------------------------------------
# 2. E5 embedding adapter
# --------------------------------------------------

class E5RagasEmbeddings(BaseRagasEmbedding):
    """Modern RAGAS adapter for the existing E5 model."""

    def __init__(self):
        super().__init__()
        self.model = SentenceTransformer(MODEL_NAME)

    def embed_text(self, text, **kwargs):
        prepared_text = f"query: {text}"

        vector = self.model.encode(
            prepared_text,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        return vector.tolist()

    async def aembed_text(self, text, **kwargs):
        return self.embed_text(text, **kwargs)


# --------------------------------------------------
# 3. Load one suitable answerable record
# --------------------------------------------------

def load_smoke_test_record():

    with open(RESULTS_FILE, "r", encoding="utf-8") as file:
        results_data = json.load(file)

    with open(GOLDEN_FILE, "r", encoding="utf-8") as file:
        golden_data = json.load(file)

    golden_by_id = {
        str(item["id"]): item
        for item in golden_data["questions"]
    }

    for result in results_data["results"]:

        golden = golden_by_id.get(str(result["id"]))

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

        return {
            "id": result["id"],
            "user_input": result["question"],
            "response": result["generated_answer"],
            "retrieved_contexts": contexts,
            "reference": reference,
        }

    raise ValueError("No suitable answerable record found.")


# --------------------------------------------------
# 4. Run one-record RAGAS evaluation
# --------------------------------------------------

async def main():

    load_dotenv(PROJECT_ROOT / ".env")

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from .env")

    record = load_smoke_test_record()

    print("\nSelected record:", record["id"])
    print("Retrieved contexts:", len(record["retrieved_contexts"]))

    from google import genai

    client = genai.Client(api_key=api_key)

    llm = llm_factory(
        LLM_MODEL,
        provider="google",
        client=client,
    )

    embeddings = E5RagasEmbeddings()

    metrics = [
        Faithfulness(llm=llm),
        AnswerRelevancy(
            llm=llm,
            embeddings=embeddings,
            strictness=1,
        ),
        ContextPrecision(llm=llm),
        ContextRecall(llm=llm),
    ]

    print("\nStarting RAGAS smoke test...\n")

    metric_results = {}


    metric_results = {}

    for metric in metrics:

        print(f"Running {metric.name}...")

        if metric.name == "faithfulness":
            metric_inputs = {
                "user_input": record["user_input"],
                "response": record["response"],
                "retrieved_contexts": record["retrieved_contexts"],
            }

        elif metric.name == "answer_relevancy":
            metric_inputs = {
                "user_input": record["user_input"],
                "response": record["response"],
            }

        elif metric.name in ("context_precision", "context_recall"):
            metric_inputs = {
                "user_input": record["user_input"],
                "retrieved_contexts": record["retrieved_contexts"],
                "reference": record["reference"],
            }

        else:
            raise ValueError(f"Unsupported metric: {metric.name}")

        result = await metric.ascore(**metric_inputs)

        metric_results[metric.name] = result.value

        print(f"{metric.name}: {result.value}")


    # --------------------------------------------------
    # 5. Save results
    # --------------------------------------------------

    output = {
        "evaluation_type": "RAGAS one-record smoke test",
        "record_id": record["id"],
        "model": LLM_MODEL,
        "embedding_model": MODEL_NAME,
        "metrics": metric_results,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=4, ensure_ascii=False)

    print("\nSmoke test completed successfully.")
    print("Results saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    asyncio.run(main())
