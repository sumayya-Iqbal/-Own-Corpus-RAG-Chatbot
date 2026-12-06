"""RAGAS evaluation over completed live-pipeline records.

Requires: RAGAS, langchain-google-genai, langchain-huggingface,
GEMINI_API_KEY, and a completed custom_evaluation_latest.json.
No scores are written for failed/incomplete records.
"""
import os
from dotenv import load_dotenv
import sys
from pathlib import Path
from datetime import datetime, timezone

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = BACKEND_DIR.parent
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(BACKEND_DIR))

from backend.evaluation.common import RESULTS_DIR, safe_write_json


def main():
    source = RESULTS_DIR / "custom_evaluation_latest.json"
    if not source.exists():
        raise SystemExit("Missing custom_evaluation_latest.json. Run run_custom_evaluation.py first.")
    import json
    payload = json.loads(source.read_text(encoding="utf-8"))
    records = [
        r for r in payload["records"]
        if r.get("execution_status") == "success" and r.get("answerable")
        and r.get("response") and r.get("retrieved_contexts")
    ]
    if len(records) < 2:
        raise SystemExit("At least two successful answerable records with retrieved context are required.")

    if not os.getenv("GEMINI_API_KEY") and not os.getenv("Gemini_studio_Key"):
        raise SystemExit("GEMINI_API_KEY (or Gemini_studio_Key) is required for RAGAS evaluator calls.")

    try:
        from ragas import EvaluationDataset, evaluate
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.embeddings import Embeddings
        from ragas.llms import LangchainLLMWrapper
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from app.ingestion.embeddings import embed_texts, embed_query
    except ImportError as exc:
        raise SystemExit(
            "RAGAS integration dependencies are missing. Install requirements.txt "
            "including ragas and langchain-google-genai. Import error: " + str(exc)
        )

    import importlib

    def metric_class(*candidate_names):
        for module_name in ("ragas.metrics", "ragas.metrics.collections"):
            try:
                module = importlib.import_module(module_name)
            except ImportError:
                continue
            for candidate in candidate_names:
                metric_type = getattr(module, candidate, None)
                if metric_type is not None:
                    return metric_type
        raise ImportError(
            "Could not resolve RAGAS metric class from: " + ", ".join(candidate_names)
        )

    try:
        metrics = [
            metric_class("Faithfulness")(),
            metric_class("AnswerRelevancy", "ResponseRelevancy")(),
            metric_class("LLMContextPrecisionWithReference", "ContextPrecision")(),
            metric_class("LLMContextRecall", "ContextRecall")(),
        ]
    except ImportError as exc:
        raise SystemExit(
            "The installed RAGAS version does not expose the required metric classes. "
            "Check requirements.txt and the RAGAS release notes: " + str(exc)
        )

    model_name = os.getenv("RAGAS_JUDGE_MODEL", "gemini-2.5-flash")
    evaluator_llm = LangchainLLMWrapper(
        ChatGoogleGenerativeAI(model=model_name, google_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("Gemini_studio_Key"), temperature=0)
    )
    class ProjectE5Embeddings(Embeddings):
        """Use the same E5 model and prefixes as production retrieval."""
        def embed_documents(self, texts):
            return embed_texts(texts)

        def embed_query(self, text):
            return embed_query(text)

    evaluator_embeddings = LangchainEmbeddingsWrapper(ProjectE5Embeddings())
    samples = [
        {
            "user_input": r["question"],
            "response": r["response"],
            "retrieved_contexts": r["retrieved_contexts"],
            "reference": r["ground_truth"],
            "reference_contexts": r.get("reference_contexts", []),
        }
        for r in records
    ]
    dataset = EvaluationDataset.from_list(samples)
    try:
        result = evaluate(
            dataset=dataset,
            metrics=metrics,
            llm=evaluator_llm,
            embeddings=evaluator_embeddings,
            raise_exceptions=False,
        )
        frame = result.to_pandas()
    except Exception as exc:
        failure_report = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "framework": "RAGAS",
        "execution_status": "success",
            "evaluator_model": model_name,
            "dataset_size": len(samples),
            "execution_status": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "metric_means": {},
            "records": [],
            "note": "No scores were fabricated. Resolve the dependency, quota, or model error and rerun.",
        }
        safe_write_json(RESULTS_DIR / "ragas_results_latest.json", failure_report)
        raise SystemExit(f"RAGAS execution failed; diagnostic saved: {failure_report['error']}")
    scores = {}
    for column in frame.columns:
        if column not in {"user_input", "response", "retrieved_contexts", "reference", "reference_contexts"}:
            numeric = frame[column].dropna()
            scores[column] = float(numeric.mean()) if len(numeric) else None
    output = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "framework": "RAGAS",
        "execution_status": "success",
        "ragas_version": __import__("importlib.metadata", fromlist=["version"]).version("ragas"),
        "evaluator_model": model_name,
        "dataset_size": len(samples),
        "metric_means": scores,
        "records": frame.to_dict(orient="records"),
        "limitations": [
            "RAGAS metrics are evaluator estimates and require human spot-checking.",
            "Only successful answerable records with retrieved context are evaluated.",
            "Scores are not comparable across evaluator/model/version changes without controlled reruns."
        ],
    }
    safe_write_json(RESULTS_DIR / "ragas_results_latest.json", output)
    print("RAGAS metric means:")
    for metric, score in scores.items():
        print(f"{metric}: {score}")


if __name__ == "__main__":
    main()
