# Evaluation Report

## 1. Dataset

A fresh, small, manually authored evaluation dataset is included at `evaluation/datasets/golden_dataset.json`.

- 13 questions.
- 12 answerable questions with supporting statements in the included fictional Acme Corp Employee Handbook Demo v1.0.
- 1 intentionally unanswerable question about cafeteria closing hours.
- Each record includes a reference answer, reference context where applicable, answerability label, and expected source terms.

This dataset is a starting benchmark, not a statistically representative evaluation. Expand it with additional documents, paraphrases, multilingual questions, multi-hop questions, and human-reviewed references before making broad performance claims.

## 2. Evaluation implementation

| Method | Implementation | Current execution status |
|---|---|---|
| Custom retrieval + answer metrics | `backend/evaluation/run_custom_evaluation.py` | Not run in this review: no DB, model weights, or Gemini credentials |
| RAGAS | `backend/evaluation/run_ragas_evaluation.py` | Not run in this review: RAGAS/LangChain packages unavailable and no Gemini key |
| LLM-as-a-Judge | `backend/evaluation/run_llm_judge.py` | Not run in this review: no Gemini key/network |
| Retrieval configuration comparison | `backend/evaluation/compare_retrieval.py` | Not run in this review: embedding model package/weights unavailable |

## 3. Metrics

The custom runner calculates:
- Hit Rate@10 using manually curated source terms.
- MRR@10 using the first retrieved chunk containing one or more expected source terms.
- Mean answer keyword coverage.
- Refusal accuracy for intentionally unanswerable examples.
- Per-question retrieval results, citations, scores, and execution errors.

These metrics are diagnostic. Keyword matching does not prove semantic correctness or factual faithfulness.

RAGAS is configured to calculate using Gemini as evaluator LLM and the project's E5 embeddings with the same query/passage prefixes:
- Faithfulness.
- Answer relevancy.
- Context precision.
- Context recall.

The independent judge uses a 1–5 rubric for:
- Correctness.
- Relevance.
- Faithfulness.
- Completeness.
- Hallucination control.
- Citation accuracy.

The retrieval experiment compares:
- A: 400-token chunks, 50-token overlap.
- B: 250-token chunks, 35-token overlap.
- Same source handbook, same question dataset, same E5 model, cosine similarity, Top-5.
- Hit Rate@5 and MRR@5.
- Keyword-derived context precision and context recall (approximate diagnostics, not RAGAS metrics).
- Mean top-K similarity and retrieval latency.
- Optional Gemini answer keyword coverage with `--include-generation`.

The optional `--include-generation` flag also calls Gemini for both configurations and calculates answer keyword coverage. This incurs additional API usage.

## 4. Historical numbers in the supplied EVAL.md

The ZIP included an older `EVAL.md` containing reported custom metrics and a RAGAS smoke test/partial evaluation. However, the ZIP did **not** contain the referenced `backend/evaluation/` source scripts, golden dataset JSON, or raw result JSON files. The `notebooks/` directory was empty.

Therefore, the earlier reported numbers cannot be independently reproduced or verified from the supplied archive. They are not copied into this report as verified results. The earlier report itself described the full RAGAS run as partial due to Gemini quota/service errors.

## 5. Current results

No new live evaluation scores are published by this review. The evaluation scripts are implemented but require:
- Dependencies from `requirements.txt`.
- A working PostgreSQL/pgvector database.
- The E5 embedding model downloaded or cached.
- A valid Gemini API key.
- For RAGAS, working RAGAS/LangChain Google integration dependencies.
- Network/quota availability for Gemini.

After execution, JSON reports will be saved under `evaluation/results/`. Only those generated records should be used to populate final score tables.

## 6. Interpretation and limitations

- Similarity scores are not probabilities and do not guarantee correctness.
- The dataset is small and based on one fictional handbook.
- Keyword-based relevance matching can miss valid paraphrases.
- RAGAS and LLM judge scores are evaluator estimates.
- A judge can share provider/model bias with the generator.
- Citation accuracy requires source-level inspection, not only a judge score.
- Retrieval latency in the comparison excludes model download/load time and measures query encoding plus in-memory ranking.
- End-to-end answer latency should be separately measured under a controlled runtime.

## 7. Reproduction commands

```powershell
python -m backend.evaluation.run_custom_evaluation
python -m backend.evaluation.run_ragas_evaluation
python -m backend.evaluation.run_llm_judge
python -m backend.evaluation.compare_retrieval
python -m backend.evaluation.compare_retrieval --include-generation
```

Run the custom pipeline first. RAGAS and judge evaluation consume model API quota. Do not interpret missing/failed records as zero scores; report execution failures separately.
## 8. Evaluation artifacts and evidence

The evaluation workflow produces machine-readable JSON reports under `backend/evaluation/results/`.

Expected evaluation artifacts include:

- Custom evaluation results.
- RAGAS evaluation results.
- LLM-as-a-Judge results.
- Retrieval configuration comparison results.
- Retrieval comparison with generation, when executed.

### Evidence and reporting policy

- Only report scores from successfully executed evaluation runs.
- Preserve generated JSON files as evidence of evaluation results.
- Record execution failures, missing dependencies, API errors, and quota limitations separately.
- Do not treat missing results as zero scores.
- Do not claim RAGAS or LLM-as-a-Judge evaluations are complete until their corresponding scripts have successfully executed.
- Include the actual evaluation notebooks and generated results in the repository when available.

### Reproducibility

Evaluation results should be reproducible using the commands listed in Section 7, subject to the documented environment requirements and external API availability.