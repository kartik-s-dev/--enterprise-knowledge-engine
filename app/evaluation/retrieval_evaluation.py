
from app.ingestion.pipeline import run_ingestion
from app.evaluation.benchmark_loader import BenchmarkLoader
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.sparse_search import SparseSearch
from app.retrieval.hybrid_search import HybridSearch
from app.retrieval.reranker import CrossEncoderReranker
from app.security.permissions import UserRole


RETRIEVAL_CANDIDATE_LIMIT = 100
DOCUMENT_RANKING_LIMIT = 5


def get_unique_documents(results):
    unique_documents = []
    seen_documents = set()

    for result in results:
        document_id = result["document_id"]

        if document_id not in seen_documents:
            seen_documents.add(document_id)
            unique_documents.append(document_id)

    return unique_documents


def calculate_recall_at_5(results, relevant_docs):
    retrieved_docs = get_unique_documents(results)[
        :DOCUMENT_RANKING_LIMIT
    ]

    relevant_docs = set(relevant_docs)

    if not relevant_docs:
        return 0.0

    return (
        len(set(retrieved_docs) & relevant_docs)
        / len(relevant_docs)
    )


def calculate_mrr_at_5(results, relevant_docs):
    relevant_docs = set(relevant_docs)

    retrieved_docs = get_unique_documents(results)[
        :DOCUMENT_RANKING_LIMIT
    ]

    for rank, document_id in enumerate(retrieved_docs, start=1):
        if document_id in relevant_docs:
            return 1.0 / rank

    return 0.0


def evaluate_dense(query, embedding_model, vector_store, role):
    query_vector = embedding_model.encode([query])[0]

    results = vector_store.search(
        query_vector=query_vector,
        role=role,
        limit=RETRIEVAL_CANDIDATE_LIMIT,
    )

    return [
        {"document_id": result.payload["document_id"]}
        for result in results
    ]


def evaluate_sparse(query, sparse_search, role):
    results = sparse_search.search(
        query=query,
        role=role,
        limit=RETRIEVAL_CANDIDATE_LIMIT,
    )

    return [
        {"document_id": result["chunk"]["document_id"]}
        for result in results
    ]


def evaluate_hybrid(query, hybrid_search, role):
    results = hybrid_search.search(
        query=query,
        role=role,
        limit=RETRIEVAL_CANDIDATE_LIMIT,
    )

    return [
        {"document_id": result["chunk"]["document_id"]}
        for result in results
    ]


def evaluate_reranked(query, hybrid_search, role):
    results = hybrid_search.search_reranked(
        query=query,
        role=role,
        candidate_limit=RETRIEVAL_CANDIDATE_LIMIT,
        top_k=RETRIEVAL_CANDIDATE_LIMIT,
    )

    return [
        {"document_id": result["chunk"]["document_id"]}
        for result in results
    ]


def main():
    benchmark = BenchmarkLoader().load_split("development")

    evaluation_records = [
        record for record in benchmark
        if record["answerable"]
        and not record["expected_abstention"]
        and record["question_type"] != "access_control"
    ]

    if not evaluation_records:
        raise ValueError("No answerable retrieval records found.")

    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()

    try:
        vector_store.sync_chunks(chunks, embedding_model)
        print("Qdrant synchronization completed.")

        sparse_search = SparseSearch(chunks)
        reranker = CrossEncoderReranker()

        hybrid_search = HybridSearch(
            chunks,
            embedding_model,
            vector_store,
            reranker,
        )

        systems = {
            "DENSE": lambda query, role: evaluate_dense(
                query, embedding_model, vector_store, role
            ),
            "SPARSE": lambda query, role: evaluate_sparse(
                query, sparse_search, role
            ),
            "HYBRID": lambda query, role: evaluate_hybrid(
                query, hybrid_search, role
            ),
            "HYBRID + CROSS-ENCODER": lambda query, role: evaluate_reranked(
                query, hybrid_search, role
            ),
        }

        totals = {
            name: {"recall": 0.0, "mrr": 0.0}
            for name in systems
        }

        role_counts = {}

        print("\nBENCHMARK-DRIVEN RETRIEVAL EVALUATION")
        print("Development records:", len(benchmark))
        print("Answerable retrieval questions:", len(evaluation_records))
        print("Candidate chunk limit:", RETRIEVAL_CANDIDATE_LIMIT)
        print("Document ranking cutoff:", DOCUMENT_RANKING_LIMIT)
        print("Metrics: Document Recall@5 and Document MRR@5")

        for item in evaluation_records:
            query = item["query"]
            relevant_docs = item["relevant_docs"]
            role = UserRole(item["role"])

            role_counts[role.value] = (
                role_counts.get(role.value, 0) + 1
            )

            print("\n" + "=" * 70)
            print("QUESTION ID:", item["question_id"])
            print("QUESTION TYPE:", item["question_type"])
            print("ROLE:", role.value)
            print("QUERY:", query)
            print("EXPECTED DOCUMENTS:", relevant_docs)

            for name, search_function in systems.items():
                results = search_function(query, role)

                recall = calculate_recall_at_5(
                    results, relevant_docs
                )

                mrr = calculate_mrr_at_5(
                    results, relevant_docs
                )

                totals[name]["recall"] += recall
                totals[name]["mrr"] += mrr

                retrieved = get_unique_documents(results)

                print(f"\n{name}")
                print("Retrieved documents:", retrieved[:5])
                print(f"Recall@5: {recall:.3f}")
                print(f"MRR@5: {mrr:.3f}")

        print("\n" + "=" * 70)
        print("FINAL DEVELOPMENT RETRIEVAL BASELINE")
        print("=" * 70)

        print("Evaluated questions:", len(evaluation_records))
        print("Role distribution:", role_counts)

        query_count = len(evaluation_records)

        for name, metrics in totals.items():
            average_recall = metrics["recall"] / query_count
            average_mrr = metrics["mrr"] / query_count

            print(f"\n{name}")
            print(f"Average Recall@5: {average_recall:.3f}")
            print(f"Average MRR@5: {average_mrr:.3f}")

        print("\nEVALUATION COMPLETED")

    finally:
        vector_store.close()


if __name__ == "__main__":
    main()
