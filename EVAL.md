\# RAG Evaluation Report



\## 1. Evaluation Overview



The purpose of this evaluation is to measure the retrieval performance, answer generation quality, and refusal behavior of the Acme Corp RAG chatbot.



The evaluation uses a golden dataset containing 25 questions based on the Acme Corp Employee Handbook Demo v1.0.



The dataset contains:



\- 20 answerable questions.

\- 5 unanswerable questions.

\- Questions covering different handbook sections.

\- Questions designed to test whether the chatbot refuses to answer when the source document does not contain the requested information.



The evaluation uses the same source document and golden dataset for both chunking configurations.



\## 2. Evaluation Framework



A custom Python evaluation runner was implemented in `backend/evaluation/run\_evaluation.py`.



A custom evaluation approach was selected because the project uses a specific golden dataset, source-document metadata, and refusal requirements.



The runner evaluates retrieval and answer-generation behavior using the existing RAG services.



The following metrics are calculated:



\### Retrieval Hit Rate@5



Measures the percentage of answerable questions for which at least one retrieved chunk in the top five matches an expected keyword.



A higher score indicates that relevant source content is more consistently retrieved.



\### Mean Reciprocal Rank (MRR)



Measures how highly the first keyword-matching retrieved chunk appears in the ranked results.



A higher MRR indicates that relevant information tends to appear closer to the top.



\### Answer Keyword Coverage



Measures the proportion of expected keywords found in the generated answer.



This is a lightweight indicator of answer coverage, not a complete measure of factual correctness.



\### Answer Success Rate



Measures the percentage of answerable questions that were not refused and achieved at least 40% expected-keyword coverage.



\### Refusal Accuracy



Measures the percentage of unanswerable questions for which the chatbot correctly refused to provide an unsupported answer.



\## 3. Golden Dataset



The golden dataset is stored in:



`backend/evaluation/golden\_dataset.json`



It contains 25 questions, including five questions that cannot be answered from the handbook.



The unanswerable questions cover information intentionally absent from the source, such as:



\- Exact annual leave allowance.

\- Overtime payment rate.

\- Universal resignation notice period.

\- Manager purchase approval limit.

\- Final settlement deadline.



These questions test whether the system avoids inventing information.



\## 4. Chunking Configuration Comparison



Two chunking configurations were compared using the same handbook, golden dataset, embedding model, similarity method, and Top-K value.



The experiment is implemented in:



`backend/evaluation/compare\_chunking.py`



\### Experiment settings



| Setting | Configuration A | Configuration B |

|---|---:|---:|

| Chunk size | 400 tokens | 250 tokens |

| Overlap | 50 tokens | 35 tokens |

| Embedding model | multilingual-e5-small | multilingual-e5-small |

| Similarity | Cosine | Cosine |

| Top-K | 5 | 5 |



Configuration A represents the existing production chunking settings. Configuration B tests smaller chunks with a smaller overlap.



\### Actual retrieval results



| Metric | Configuration A | Configuration B |

|---|---:|---:|

| Total chunks | 12 | 19 |

| Hit Rate@5 | 0.9500 | 1.0000 |

| MRR | 0.9100 | 0.9083 |

| Average retrieved similarity | 0.8178 | 0.8241 |



\### Analysis



Configuration B achieved a Hit Rate@5 of 1.00, compared with 0.95 for Configuration A. This indicates that all answerable questions had at least one keyword-matching chunk in the top five for Configuration B.



Configuration A achieved a slightly higher MRR of 0.9100 compared with 0.9083 for Configuration B. This suggests that the first matching chunk was ranked marginally better on average with Configuration A.



Configuration B also generated more chunks and achieved a slightly higher average retrieved similarity.



Based on these results, Configuration B demonstrated better retrieval coverage, while Configuration A retained a small advantage in ranking quality.



The existing production configuration of 400 tokens with 50-token overlap was retained because the MRR difference was marginal and the experiment used only one source document.



The results are specific to this corpus and should not be treated as proof that one configuration is universally better.



\## 5. Answer Generation Evaluation



The complete golden dataset was also evaluated using the Gemini-powered answer-generation service.



The evaluation runner is:



`backend/evaluation/run\_evaluation.py`



The recorded evaluation results were:



| Metric | Result |

|---|---:|

| Total questions | 25 |

| Successful evaluations | 25 |

| Failed evaluations | 0 |

| Retrieval Hit Rate@5 | 0.9500 |

| Mean Reciprocal Rank | 0.8667 |

| Average Answer Keyword Coverage | 0.7200 |

| Answer Success Rate | 0.8500 |

| Refusal Accuracy | 1.0000 |



The chatbot correctly refused all five unanswerable questions in this evaluation.



The answer success rate indicates that 85% of the answerable questions met the evaluation runner's keyword-coverage threshold without being refused.



\## 6. LLM Judge Reliability and Evaluation Limitations



This project uses deterministic keyword-based checks for its main automated answer metrics rather than relying entirely on an LLM judge.



An LLM judge can help assess semantic relevance, factual consistency, and whether an answer is supported by retrieved context. However, LLM-based judgments are not always reliable.



Potential limitations include:



\- Different evaluations may produce different judgments.

\- An LLM judge may accept an answer containing unsupported information.

\- Evaluation results can depend on the judge model and prompt.

\- Keyword matching may penalize correct answers that use different wording.

\- Keyword matching does not independently verify factual correctness or citation accuracy.



For these reasons, the reported answer keyword coverage and answer success rate should be interpreted as automated indicators rather than definitive measures of faithfulness.



Human review of generated answers and their cited source chunks remains important.



\## 7. Reproducibility



The evaluation can be run from the backend directory using:



```powershell

python -m evaluation.run\_evaluation

```



The chunking comparison can be reproduced using:



```powershell

python -m evaluation.compare\_chunking

```



The generated evaluation results are saved in:



\- `backend/evaluation/results.json`

\- `backend/evaluation/chunk\_comparison\_results.json`



Both experiments use the same handbook and golden dataset.



\## 8. Conclusion



The evaluation demonstrates that the RAG chatbot can retrieve relevant handbook information, generate answers, and refuse questions about information that is not available in the source document.



The chunking experiment showed that smaller chunks improved retrieval coverage on the tested dataset, while the existing production configuration achieved a marginally higher MRR.



The system achieved 100% refusal accuracy on the five unanswerable questions in the recorded Gemini evaluation.



Further evaluation using additional documents, more diverse questions, and human-reviewed answer judgments would provide stronger evidence of generalization and factual reliability.

