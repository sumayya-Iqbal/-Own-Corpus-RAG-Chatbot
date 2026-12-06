"""Shared evaluation helpers."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = ROOT / "evaluation" / "datasets" / "golden_dataset.json"
RESULTS_DIR = ROOT / "evaluation" / "results"


def load_dataset():
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))["examples"]


def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def keyword_coverage(answer, terms):
    normalized = normalize(answer)
    if not terms:
        return 0.0
    return sum(normalize(term) in normalized for term in terms) / len(terms)


def retrieval_rank(chunks, terms):
    normalized_terms = [normalize(term) for term in terms]
    for rank, chunk in enumerate(chunks, start=1):
        content = normalize(chunk.get("content", ""))
        if any(term and term in content for term in normalized_terms):
            return rank
    return None


def safe_write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)
