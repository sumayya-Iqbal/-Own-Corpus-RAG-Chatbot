# RAG Evaluation

The current evaluation implementation, dataset, commands, result locations, and verification status are documented in:

- [`docs/EVALUATION_REPORT.md`](docs/EVALUATION_REPORT.md)
- [`evaluation/datasets/golden_dataset.json`](evaluation/datasets/golden_dataset.json)
- [`backend/evaluation/run_custom_evaluation.py`](backend/evaluation/run_custom_evaluation.py)
- [`backend/evaluation/run_ragas_evaluation.py`](backend/evaluation/run_ragas_evaluation.py)
- [`backend/evaluation/run_llm_judge.py`](backend/evaluation/run_llm_judge.py)
- [`backend/evaluation/compare_retrieval.py`](backend/evaluation/compare_retrieval.py)

The original ZIP's prior EVAL.md reported metrics and a partial RAGAS run, but the referenced scripts and raw result JSON files were absent from the archive. Those historic values are therefore not independently reproducible from the submitted ZIP and are not represented as verified results in the current evaluation report.

Run the documented scripts to generate fresh result JSON files. Never fill in missing scores manually.
