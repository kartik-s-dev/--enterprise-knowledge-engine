

# Cross-Encoder Reranking Experiment



## 1. Objective



Evaluate whether Cross-Encoder reranking improves the ranking quality of

the existing hybrid retrieval pipeline.



## 2. Experimental Setup



- Dense retrieval: Qdrant

- Sparse retrieval: BM25

- Fusion: Reciprocal Rank Fusion (RRF)

- Reranker: cross-encoder/ms-marco-MiniLM-L-6-v2

- Inference device: CPU

- Evaluation role: incident_responder

- Development queries: 4

- Relevance labels: document-level

- Metrics: Recall@5 and MRR@5



## 3. Measured Results



| Retrieval System | Recall@5 | MRR@5 |

|---|---:|---:|

| Dense | 1.000 | 0.833 |

| Sparse | 1.000 | 0.750 |

| Hybrid RRF | 1.000 | 0.833 |

| Hybrid + Cross-Encoder | 1.000 | 0.708 |

| Metadata-aware Cross-Encoder | 1.000 | 0.708 |



## 4. Metadata-aware Experiment



The Cross-Encoder input was extended with:



- Document title

- Document type

- Chunk content



This modification did not improve the measured MRR@5.



## 5. Failure Analysis



For the query:



"Which team manages user authentication?"



The expected evidence source was SERVICE-CATALOG-001.



The Cross-Encoder ranked DOC-002 (Identity Authentication Failure)

above the authoritative service catalog.



The incident report contains strong authentication-related terminology,

but it does not establish current service ownership.



This demonstrates a ranking weakness when topical similarity and

authoritative evidence relevance differ.



## 6. Engineering Decision



- Retain Cross-Encoder as an experimental reranking component.

- Retain Hybrid RRF as the current default retrieval configuration.

- Do not claim that reranking improves retrieval performance.

- Reevaluate after expanding the corpus and development queries.



## 7. Limitations



- Only four development queries were evaluated.

- The corpus contains 11 documents and 14 chunks.

- Relevance labels are document-level.

- Results do not establish general performance.

- No held-out benchmark has been evaluated.



## 8. Next Steps



1. Expand the evaluation dataset.

2. Add passage-level relevance labels.

3. Implement context engineering and evidence selection.

4. Compare retrieval configurations on held-out questions.

5. Investigate reranking again only when supported by evaluation evidence.
