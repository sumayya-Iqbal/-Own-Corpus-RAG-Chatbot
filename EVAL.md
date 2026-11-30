# RAG Evaluation Report

## 1. Evaluation Overview

The purpose of this evaluation is to measure the retrieval performance, answer generation quality, and refusal behavior of the Acme Corp RAG chatbot.

The evaluation uses a golden dataset containing 25 questions based on the Acme Corp Employee Handbook Demo v1.0.

The dataset contains:

- 20 answerable questions.
- 5 unanswerable questions.
- Questions covering different handbook sections.
- Questions designed to test whether the chatbot refuses to answer when the source document does not contain the requested information.

The evaluation uses the same source document and golden dataset for the recorded experiments.

## 2. Evaluation Framework

A custom Python evaluation runner was implemented in `backend/evaluation/run_evaluation.py`.

A custom evaluation approach was selected because the project uses a specific golden dataset, source-document metadata, and refusal requirements.

The runner evaluates retrieval and answer-generation behavior using the existing RAG services.

The following metrics are calculated:

### Retrieval Hit Rate@10

Measures the percentage of answerable questions for which at least one retrieved chunk in the top ten matches the expected source keywords.

A higher score indicates that relevant source content is more consistently retrieved.

### Mean Reciprocal Rank (MRR)

Measures how highly the first keyword-matching retrieved chunk appears in the ranked results.

A higher MRR indicates that relevant information tends to appear closer to the top.

### Exact Answer Keyword Coverage

Measures the proportion of expected keywords found in the generated answer using exact keyword matching.

This is a lightweight indicator of answer coverage, not a complete measure of factual correctness.

### Semantic Answer Keyword Coverage

Measures keyword coverage using predefined alternative phrases and semantically equivalent wording.

This helps recognize correct answers that express the expected information differently.

### Answer Success Rate

Measures the percentage of answerable questions that were not refused and achieved the required keyword-coverage threshold.

The exact and semantic answer success rates are reported separately.

### Refusal Accuracy

Measures how often the chatbot correctly refuses questions that cannot be answered from the source document.

### Policy Abstention Accuracy

Measures whether the chatbot correctly handles questions where the handbook explicitly leaves an entitlement, approval, or other policy detail unspecified.

## 3. Golden Dataset

The golden dataset is stored in:

`backend/evaluation/golden_dataset.json`

It contains 25 questions, including five questions that cannot be answered from the handbook.

The unanswerable questions cover information intentionally absent from the source, such as:

- Exact annual leave allowance.
- Overtime payment rate.
- Universal resignation notice period.
- Manager purchase approval limit.
- Final settlement deadline.

These questions test whether the system avoids inventing information and directs users to the appropriate policy or responsible department when applicable.

## 4. Chunking Configuration Comparison

Two chunking configurations were compared using the same handbook, golden dataset, embedding model, similarity method, and Top-K value.

The experiment is implemented in:

`backend/evaluation/compare_chunking.py`

### Experiment settings

| Setting | Configuration A | Configuration B |
|---|---:|---:|
| Chunk size | 400 tokens | 250 tokens |
| Overlap | 50 tokens | 35 tokens |
| Embedding model | multilingual-e5-small | multilingual-e5-small |
| Similarity | Cosine | Cosine |
| Top-K | 5 | 5 |

Configuration A represents the existing production chunking settings. Configuration B tests smaller chunks with a smaller overlap.

### Actual retrieval results

| Metric | Configuration A | Configuration B |
|---|---:|---:|
| Total chunks | 12 | 19 |
| Hit Rate@5 | 0.9500 | 1.0000 |
| MRR | 0.9100 | 0.9083 |
| Average retrieved similarity | 0.8178 | 0.8241 |

### Analysis

Configuration B achieved a Hit Rate@5 of 1.00, compared with 0.95 for Configuration A. This indicates that all answerable questions had at least one keyword-matching chunk in the top five with Configuration B.

Configuration A achieved a slightly higher MRR of 0.9100 compared with 0.9083 for Configuration B. The difference was only 0.0017, indicating a very small ranking advantage for Configuration A.

Configuration B also generated more chunks and achieved a slightly higher average retrieved similarity.

The results show a trade-off: Configuration B provided better retrieval coverage, while Configuration A had marginally better ranking quality.

The existing production configuration of 400 tokens with 50-token overlap was retained. This decision preserves the existing implementation while avoiding a configuration change based on a very small MRR difference from a single-document experiment.

These results are specific to the tested corpus and should not be treated as proof that one configuration is universally better.

## 5. Answer Generation Evaluation

The complete golden dataset was evaluated using the Gemini-powered answer-generation service.

The evaluation runner is:

`backend/evaluation/run_evaluation.py`

The latest recorded evaluation results were:

| Metric | Result |
|---|---:|
| Total questions | 25 |
| Successful evaluations | 25 |
| Failed evaluations | 0 |
| Retrieval Hit Rate@10 | 1.0000 |
| Mean Reciprocal Rank | 0.8750 |
| Exact Answer Keyword Coverage | 0.8108 |
| Exact Answer Success Rate | 0.9500 |
| Semantic Answer Keyword Coverage | 0.8608 |
| Semantic Answer Success Rate | 1.0000 |
| Refusal Accuracy | 0.8000 |
| Policy Abstention Accuracy | 0.5000 |

All 25 questions completed evaluation without an evaluation execution error.

The retrieval Hit Rate@10 of 1.00 indicates that every answerable question had at least one relevant keyword-matching chunk within the top ten retrieved results.

The exact and semantic answer metrics differ because exact keyword matching does not recognize every valid alternative expression. Semantic matching provides additional insight into whether the generated answer communicates the expected information.

The refusal and policy abstention results also show that handling questions about missing policy information remains an area for improvement.

## 6. Analysis of Low-Scoring Evaluation Questions

Three questions received lower exact keyword coverage. Their individual evaluation records were reviewed to distinguish retrieval weaknesses from answer-scoring limitations.

### Q5 – Illness or emergency

**Question:** What should an employee do during an illness or emergency?

- Expected source: Section 5.
- Retrieval hit: Yes.
- Reciprocal rank: 0.1667.
- Exact keyword coverage: 66.7%.
- Semantic keyword coverage: 100%.

**Analysis:**

The generated answer explains that employees should notify their manager as soon as reasonably possible and follow the separate policy. It also advises contacting local emergency services during an immediate emergency.

These instructions are supported by the handbook.

The relevant passage was retrieved, but it appeared at rank six rather than near the top of the results. This indicates a retrieval-ranking weakness rather than a complete retrieval failure.

Refusing this question would not be appropriate because the retrieved source contains supporting information.

A future improvement would be to improve the ranking of Section 5 content for illness and emergency-related queries.

### Q8 – Suspicious email

**Question:** What should an employee do if they receive a suspicious email?

- Expected source: Sections 8.2 and 8.5.
- Retrieval hit: Yes.
- Reciprocal rank: 1.0000.
- Exact keyword coverage: 66.7%.
- Semantic keyword coverage: 66.7%.

**Analysis:**

The relevant information was retrieved at rank one.

The generated answer advises employees to be cautious with unexpected links and attachments, verify unusual requests through a trusted channel, report suspicious activity through the designated IT/security channel, preserve evidence, and follow the authorized response team's instructions.

The lower keyword coverage indicates that the generated wording did not match every configured evaluation keyword. The answer nevertheless communicates the main actions described in the handbook.

This case demonstrates that exact keyword matching alone cannot fully establish answer correctness.

### Q16 – Timekeeping system unavailable

**Question:** What should employees do if the company timekeeping system is unavailable?

- Expected source: Section 4.2.
- Retrieval hit: Yes.
- Reciprocal rank: 1.0000.
- Exact keyword coverage: 33.3%.
- Semantic keyword coverage: 100%.

**Analysis:**

The correct Section 4.2 passage was retrieved at rank one.

The generated answer states that employees should notify their manager and submit a correction request when service is restored.

This accurately communicates the handbook instruction.

The exact keyword score is low because the evaluation did not recognize all equivalent expressions. Semantic keyword matching correctly recognized the expected information and achieved 100% coverage.

This is an evaluation-scoring limitation rather than a retrieval or answer-generation failure.

### Overall findings

The three cases demonstrate different evaluation behaviors:

- Q5 reveals an opportunity to improve retrieval ranking.
- Q8 shows that a relevant answer can receive a lower exact keyword score despite successful retrieval.
- Q16 demonstrates the difference between exact and semantic keyword matching.

These results do not justify forcing the chatbot to refuse answers when supporting evidence is available.

Future evaluation improvements should combine retrieval ranking, semantic answer comparison, source-grounded answer review, and citation verification.

## 7. LLM Judge Reliability and Evaluation Limitations

This project uses deterministic keyword-based checks for its main automated answer metrics rather than relying entirely on an LLM judge.

An LLM judge can help assess semantic relevance, factual consistency, and whether an answer is supported by retrieved context. However, LLM-based judgments are not always reliable.

Potential limitations include:

- Different evaluations may produce different judgments.
- An LLM judge may accept an answer containing unsupported information.
- Evaluation results can depend on the judge model and prompt.
- Keyword matching may penalize correct answers that use different wording.
- Keyword matching does not independently verify factual correctness or citation accuracy.

For these reasons, the reported answer keyword coverage and answer success rates should be interpreted as automated indicators rather than definitive measures of faithfulness.

Human review of generated answers and their cited source chunks remains important.

The current benchmark also uses only one source document. Although the application supports multiple uploaded documents, this evaluation does not establish performance across multiple independent documents or domains.

Further testing with additional documents and human-reviewed questions is required to assess generalization.

## 8. Reproducibility

Run the evaluation from the project root using:

```powershell
python -m backend.evaluation.run_evaluation
```

Run the chunking comparison using:

```powershell
python -m backend.evaluation.compare_chunking
```

The generated evaluation results are saved in:

- `backend/evaluation/results.json`
- `backend/evaluation/chunk_comparison_results.json`

Both experiments use the Acme Corp Employee Handbook Demo v1.0 and the corresponding golden dataset.

Evaluation results may vary between runs because answer generation uses an external Gemini model. The recorded metrics in this report refer to the saved evaluation results described above.

## 9. Conclusion

The evaluation demonstrates that the Acme Corp RAG chatbot can retrieve relevant handbook information, generate source-grounded answers, and handle questions about information missing from the source document.

The chunking experiment showed that smaller chunks improved retrieval coverage on the tested dataset, while the existing production configuration achieved a marginally higher MRR.

The latest answer-generation evaluation achieved a Retrieval Hit Rate@10 of 1.00 and a semantic answer success rate of 1.00. However, refusal accuracy and policy abstention accuracy indicate that handling unsupported or unspecified policy information still requires improvement.

The evaluation also identified opportunities to improve retrieval ranking and make automated answer scoring more representative of semantic correctness.

Further evaluation using additional documents, more diverse questions, and human-reviewed answer judgments would provide stronger evidence of generalization, factual reliability, and production readiness.