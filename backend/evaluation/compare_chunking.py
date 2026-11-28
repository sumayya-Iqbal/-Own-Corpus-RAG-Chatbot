
"""
Chunking Configuration A/B Experiment

Compares retrieval quality using two chunking configurations.

Both configurations use:
- The same source document
- The same golden dataset
- The same multilingual E5 embedding model
- The same cosine similarity method
- The same Top-K value

This experiment does not modify the production Neon database.
"""

import json
import re

from pathlib import Path
from datetime import datetime, timezone

import numpy as np

from app.ingestion.extractors import extract_document
from app.ingestion.chunking import chunk_text
from app.ingestion.embeddings import embed_texts, get_embedding_model


# --------------------------------------------------
# 1. FILE PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent

DATASET_PATH = BASE_DIR / "golden_dataset.json"
RESULTS_PATH = BASE_DIR / "chunk_comparison_results.json"

# The handbook is stored in the project root,
# not inside the backend folder.
DOCUMENT_PATH = (
    PROJECT_ROOT
    / "sample_documents"
    / "enterprise_corpus"
    / "01_HR_Employee_Services"
    / "Acme_Corp_Employee_Handbook_Demo_v1.0.docx"
)


# --------------------------------------------------
# 2. EXPERIMENT CONFIGURATIONS
# --------------------------------------------------

CONFIGURATIONS = {
    "A": {
        "name": "Current production configuration",
        "chunk_size": 400,
        "overlap": 50,
    },
    "B": {
        "name": "Smaller chunks",
        "chunk_size": 250,
        "overlap": 35,
    },
}

TOP_K = 5


# --------------------------------------------------
# 3. TEXT NORMALIZATION
# --------------------------------------------------

def normalize(text: str) -> str:
    """Normalize text before comparing expected keywords."""

    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    return " ".join(text.split())


def reciprocal_rank(
    chunks: list[dict],
    keywords: list[str],
) -> float:
    """
    Calculate reciprocal rank of the first retrieved chunk
    containing at least one expected keyword.
    """

    normalized_keywords = [
        normalize(keyword) for keyword in keywords
    ]

    for rank, chunk in enumerate(chunks, start=1):

        content = normalize(chunk["content"])

        if any(
            keyword and keyword in content
            for keyword in normalized_keywords
        ):
            return 1 / rank

    return 0.0


# --------------------------------------------------
# 4. CHUNK GENERATION
# --------------------------------------------------

def build_chunks(
    pages: list[dict],
    tokenizer,
    chunk_size: int,
    overlap: int,
) -> list[dict]:
    """
    Split document pages into chunks.

    Preserve page numbers and assign a unique chunk index.
    """

    all_chunks = []

    for page in pages:

        page_chunks = chunk_text(
            page["text"],
            tokenizer=tokenizer,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        for chunk in page_chunks:

            all_chunks.append({
                "content": chunk,
                "page_number": page["page_number"],
                "chunk_index": len(all_chunks),
            })

    return all_chunks


# --------------------------------------------------
# 5. RETRIEVAL EVALUATION
# --------------------------------------------------

def evaluate_configuration(
    name: str,
    config: dict,
    pages: list[dict],
    questions: list[dict],
    model,
) -> dict:
    """Evaluate retrieval performance for one configuration."""

    print(f"\nBuilding Configuration {name}...")
    print(f"Chunk size: {config['chunk_size']}")
    print(f"Overlap: {config['overlap']}")

    # Generate chunks using this configuration.
    chunks = build_chunks(
        pages=pages,
        tokenizer=model.tokenizer,
        chunk_size=config["chunk_size"],
        overlap=config["overlap"],
    )

    if not chunks:
        raise ValueError(
            f"Configuration {name} generated no chunks."
        )

    # Generate normalized E5 passage embeddings.
    document_vectors = np.asarray(
        embed_texts([
            chunk["content"] for chunk in chunks
        ])
    )

    if document_vectors.ndim != 2:
        raise ValueError("Invalid document embedding dimensions.")

    retrieval_hits = []
    reciprocal_ranks = []
    similarity_scores = []
    question_results = []

    print(f"Chunks generated: {len(chunks)}")

    # Evaluate every golden question.
    for index, item in enumerate(questions, start=1):

        question = item["question"]

        # E5 requires the query: prefix.
        query_vector = model.encode(
            [f"query: {question}"],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]

        # Normalized vectors allow dot product to calculate
        # cosine similarity.
        scores = document_vectors @ query_vector

        # Retrieve the five most similar chunks.
        top_indices = np.argsort(scores)[::-1][:TOP_K]

        retrieved = []

        for chunk_index in top_indices:

            chunk = chunks[int(chunk_index)]

            retrieved.append({
                **chunk,
                "similarity_score": round(
                    float(scores[chunk_index]), 4
                ),
            })

        # Measure retrieval metrics only for answerable questions.
        if item["answerable"]:

            rank_score = reciprocal_rank(
                retrieved,
                item["expected_keywords"],
            )

            retrieval_hit = rank_score > 0

            retrieval_hits.append(int(retrieval_hit))
            reciprocal_ranks.append(rank_score)

        else:
            rank_score = None
            retrieval_hit = None

        similarity_scores.extend(
            chunk["similarity_score"]
            for chunk in retrieved
        )

        question_results.append({
            "id": item["id"],
            "question": question,
            "answerable": item["answerable"],
            "retrieval_hit": retrieval_hit,
            "reciprocal_rank": rank_score,
            "retrieved_chunks": [
                {
                    "page_number": chunk["page_number"],
                    "chunk_index": chunk["chunk_index"],
                    "similarity_score": chunk["similarity_score"],
                }
                for chunk in retrieved
            ],
        })

        print(
            f"  [{index}/{len(questions)}] Completed"
        )

    # Calculate averages safely.
    def average(values):
        return (
            round(sum(values) / len(values), 4)
            if values else 0.0
        )

    return {
        "configuration": config["name"],
        "chunk_size": config["chunk_size"],
        "overlap": config["overlap"],
        "total_chunks": len(chunks),
        "top_k": TOP_K,
        "evaluated_answerable_questions": len(retrieval_hits),
        "retrieval_hit_rate_at_5": average(retrieval_hits),
        "mean_reciprocal_rank": average(reciprocal_ranks),
        "average_retrieved_similarity": average(similarity_scores),
        "question_results": question_results,
    }


# --------------------------------------------------
# 6. MAIN EXPERIMENT
# --------------------------------------------------

def main():
    """Run both chunking configurations and save results."""

    # Verify source document.
    if not DOCUMENT_PATH.exists():

        raise FileNotFoundError(
            f"Source document not found:\n{DOCUMENT_PATH}"
        )

    # Load golden dataset.
    if not DATASET_PATH.exists():

        raise FileNotFoundError(
            f"Golden dataset not found:\n{DATASET_PATH}"
        )

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    questions = dataset.get("questions", [])

    if not questions:
        raise ValueError("The golden dataset contains no questions.")

    if not all(
        "question" in item
        and "answerable" in item
        and "expected_keywords" in item
        for item in questions
    ):
        raise ValueError(
            "One or more golden dataset entries are missing required fields."
        )

    print("\n========== CHUNKING A/B EXPERIMENT ==========")

    print(f"Source document: {DOCUMENT_PATH.name}")
    print(f"Golden questions: {len(questions)}")
    print(f"Top-K: {TOP_K}")

    # Extract the source document once.
    print("\nExtracting handbook text...")

    pages = extract_document(
        str(DOCUMENT_PATH),
        ".docx",
    )

    if not pages:
        raise ValueError(
            "No readable text was extracted from the handbook."
        )

    print(f"Pages extracted: {len(pages)}")

    # Load the same embedding model for both configurations.
    print("\nLoading embedding model...")

    model = get_embedding_model()

    comparison = {}

    # Run Configuration A and Configuration B.
    for name, config in CONFIGURATIONS.items():

        comparison[name] = evaluate_configuration(
            name=name,
            config=config,
            pages=pages,
            questions=questions,
            model=model,
        )

    # Save the complete experiment report.
    report = {
        "experiment_name": "RAG Chunking Configuration Comparison",
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
        "source_document": DOCUMENT_PATH.name,
        "embedding_model": "intfloat/multilingual-e5-small",
        "similarity_metric": "Cosine similarity",
        "top_k": TOP_K,
        "total_questions": len(questions),
        "answerable_questions": sum(
            1 for item in questions
            if item["answerable"]
        ),
        "unanswerable_questions": sum(
            1 for item in questions
            if not item["answerable"]
        ),
        "configurations": comparison,
    }

    with open(
        RESULTS_PATH,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    # Display comparison summary.
    print("\n========== CHUNKING COMPARISON ==========")

    for name, result in comparison.items():

        print(f"\nConfiguration {name}: {result['configuration']}")

        print(f"Chunk size: {result['chunk_size']}")
        print(f"Overlap: {result['overlap']}")
        print(f"Total chunks: {result['total_chunks']}")

        print(
            f"Hit Rate@5: "
            f"{result['retrieval_hit_rate_at_5']}"
        )

        print(
            f"MRR: "
            f"{result['mean_reciprocal_rank']}"
        )

        print(
            f"Average similarity: "
            f"{result['average_retrieved_similarity']}"
        )

    print("\nExperiment completed successfully.")
    print(f"Results saved to: {RESULTS_PATH}")


if __name__ == "__main__":
    main()
