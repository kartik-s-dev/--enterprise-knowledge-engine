# Enterprise Knowledge Intelligence Engine

An enterprise-grade knowledge retrieval and question-answering system combining Hybrid RAG, Knowledge Graph evidence retrieval, Cross-Encoder reranking, and Role-Based Access Control (RBAC).

The system retrieves relevant information from structured and unstructured enterprise documents while enforcing role-based access restrictions and providing traceable evidence citations.

## Key Features

- Document ingestion and text chunking.
- Dense retrieval using Sentence Transformers and Qdrant.
- Sparse retrieval using BM25.
- Hybrid retrieval using Reciprocal Rank Fusion (RRF).
- Experimental Cross-Encoder reranking.
- Knowledge Graph using NetworkX.
- Graph-based evidence retrieval.
- Role-Based Access Control (RBAC).
- Context construction and citation validation.
- Google Gemini-based answer generation.
- Retrieval evaluation using Recall@5 and MRR@5.

## Architecture

The system follows a modular retrieval-augmented generation architecture:

1. Enterprise documents are processed through the ingestion pipeline.
2. Documents are divided into chunks with associated metadata.
3. Dense embeddings are generated and stored in Qdrant.
4. BM25 provides sparse keyword-based retrieval.
5. Reciprocal Rank Fusion combines dense and sparse retrieval results.
6. Cross-Encoder reranking is evaluated as an experimental retrieval enhancement.
7. NetworkX provides graph-based relationships between services, teams, and incidents.
8. The Context Builder combines authorized evidence.
9. Google Gemini generates evidence-grounded answers.
10. Citation validation checks citation structure and access permissions.

**Important:** Cross-Encoder reranking is not enabled by default in the production query pipeline. Graph retrieval requires explicitly supplied entity IDs.


## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11 |
| API Framework | FastAPI |
| Vector Database | Qdrant |
| Embedding Model | sentence-transformers/all-MiniLM-L6-v2 |
| Sparse Retrieval | BM25 |
| Hybrid Retrieval | Reciprocal Rank Fusion (RRF) |
| Reranking | Cross-Encoder |
| Knowledge Graph | NetworkX |
| LLM | Google Gemini |
| ML Framework | PyTorch |
| Data Processing | NumPy, Scikit-learn |
| Validation | Pydantic, JSON Schema |
| Testing | Pytest |


## Project Structure

- **app/**: API, evaluation, generation, graph, ingestion, retrieval and security modules.
- **data/**: Enterprise catalog, evaluation benchmarks, raw documents and local Qdrant storage.
- **scripts/**: Utility and diagnostic scripts.
- **tests/**: Automated test suite.
- **requirements.txt**: Python dependencies.
- **.env.example**: Environment variable template.


## Installation and Setup

### Prerequisites

- Python 3.11
- Git
- Google Gemini API key

### Clone the Repository

```powershell
git clone https://github.com/kartik-s-dev/--enterprise-knowledge-engine.git
cd .\--enterprise-knowledge-engine
```

### Create Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### Configure Environment Variables

Copy the example environment file and add your Gemini API key to the local .env file. Never commit the actual API key.

```powershell
Copy-Item .env.example .env
```


## Running the API

Start the FastAPI application using Uvicorn:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.api.main:app --reload
```

Once the server starts, the following endpoints are available:

| Endpoint | Description |
|---|---|
| / | API information |
| /health | Health check |
| /docs | Interactive API documentation |
| /query | Enterprise knowledge query endpoint (POST) |


### Example API Request

Send a POST request to /query with a JSON body:

```json
{
  "query": "Which team owns the Payment Orchestrator service?",
  "role": "employee",
  "entity_ids": [],
  "retrieval_limit": 5,
  "graph_depth": 2
}
```

The API returns an answer with supporting evidence and citation information, subject to role-based access permissions.


## Evaluation

The retrieval pipeline is evaluated using document-level Recall@5 and Mean Reciprocal Rank (MRR@5) on the development benchmark.

### Evaluation Setup

- Benchmark: Development dataset (dev.jsonl).
- Total questions: 30.
- Answerable questions: 25.
- Candidate chunk limit: 100.
- Final document ranking: Top 5.
- Metrics: Recall@5 and MRR@5.

### Development Results

| Retrieval Method | Recall@5 | MRR@5 |
|---|---:|---:|
| Dense Retrieval | 0.640 | 0.499 |
| Sparse BM25 | 0.660 | 0.491 |
| Hybrid RRF | 0.580 | 0.505 |
| Hybrid RRF + Cross-Encoder | 0.700 | 0.543 |

These results are development-set measurements and should not be interpreted as final generalization performance. A separate held-out test benchmark has not yet been established.


## Running Tests

Run the automated test suite using Pytest:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests cover ingestion, catalog validation, retrieval components, benchmark loading, citation validation, API behavior and role-based access control.


## Security and Design Considerations

- Role-Based Access Control (RBAC) restricts access to protected enterprise information.
- Employee and incident_responder roles are supported.
- Citation validation checks citation structure and access permissions; it does not guarantee semantic entailment.
- Graph relationships represent extracted entity associations and do not independently prove semantic relationships.
- Graph evidence retrieval requires explicitly supplied entity IDs.
- Cross-Encoder reranking is experimental and is not enabled by default in the production query pipeline.
- The current benchmark uses development data; independent held-out test evaluation remains future work.


## Author

**Kartik S.**

GitHub: https://github.com/kartik-s-dev

## License

No open-source license has been specified yet. All rights are reserved by the author unless otherwise stated.



