
from app.evaluation.benchmark_loader import BenchmarkLoader
from app.ingestion.pipeline import run_ingestion
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.sparse_search import SparseSearch
from app.retrieval.hybrid_search import HybridSearch
from app.retrieval.reranker import CrossEncoderReranker
from app.security.permissions import UserRole, AccessLevel, can_access

from app.evaluation.retrieval_evaluation import (
    evaluate_dense,
    evaluate_sparse,
    evaluate_hybrid,
    evaluate_reranked,
    get_unique_documents,
)


AUTHORITATIVE_DOC = "SERVICE-CATALOG-001"

ANSWER_SUPPORT_DOCS = {
    "DEV-011": [],
    "DEV-012": ["DOC-012"],
    "DEV-013": ["DOC-027"],
    "DEV-014": ["DOC-034"],
    "DEV-015": ["DOC-018", "DOC-043"],
}


def accessible_support_documents(question, chunks):
    allowed = set(ANSWER_SUPPORT_DOCS[question["question_id"]])
    role = UserRole(question["role"])

    eligible = set()

    for chunk in chunks:
        document_id = chunk["document_id"]

        if document_id not in allowed:
            continue

        access_level = AccessLevel(chunk["access_level"])

        if can_access(role, access_level):
            eligible.add(document_id)

    return eligible


def main():
    records = [
        record
        for record in BenchmarkLoader().load_split("development")
        if record["question_type"] == "ownership"
    ]

    if len(records) != 5:
        raise ValueError(
            f"Expected 5 ownership questions, found {len(records)}"
        )

    chunks = run_ingestion()["chunks"]
    available_docs = {chunk["document_id"] for chunk in chunks}

    for question_id, document_ids in ANSWER_SUPPORT_DOCS.items():
        missing = set(document_ids) - available_docs

        if missing:
            raise ValueError(
                f"{question_id} has missing support documents: {sorted(missing)}"
            )

    model = EmbeddingModel()
    store = VectorStore()

    try:
        store.sync_chunks(chunks, model)

        sparse = SparseSearch(chunks)
        reranker = CrossEncoderReranker()

        hybrid = HybridSearch(
            chunks,
            model,
            store,
            reranker,
        )

        systems = {
            "DENSE": lambda q, role: evaluate_dense(
                q, model, store, role
            ),
            "SPARSE": lambda q, role: evaluate_sparse(
                q, sparse, role
            ),
            "HYBRID": lambda q, role: evaluate_hybrid(
                q, hybrid, role
            ),
            "CROSS-ENCODER": lambda q, role: evaluate_reranked(
                q, hybrid, role
            ),
        }

        totals = {
            name: {
                "authoritative_hits": 0,
                "support_hits": 0,
            }
            for name in systems
        }

        print("\nOWNERSHIP RETRIEVAL EVALUATION")
        print("=" * 70)
        print("Cutoff: Top 5 unique documents")
        print("Questions:", len(records))
        print("Corpus documents:", len(available_docs))

        for record in records:
            role = UserRole(record["role"])

            support_docs = accessible_support_documents(
                record, chunks
            )

            print("\n" + "=" * 70)
            print("QUESTION:", record["question_id"])
            print("ROLE:", role.value)
            print("AUTHORITATIVE:", AUTHORITATIVE_DOC)
            print("ELIGIBLE SUPPORT DOCS:", sorted(support_docs))

            for name, search_function in systems.items():
                results = search_function(record["query"], role)
                top5 = get_unique_documents(results)[:5]

                authoritative_hit = AUTHORITATIVE_DOC in top5
                support_hit = bool(set(top5) & support_docs)

                totals[name]["authoritative_hits"] += int(
                    authoritative_hit
                )
                totals[name]["support_hits"] += int(support_hit)

                print("\n", name)
                print("TOP 5:", top5)
                print("AUTHORITATIVE HIT:", authoritative_hit)
                print("ANSWER-SUPPORT HIT:", support_hit)

        print("\n" + "=" * 70)
        print("FINAL OWNERSHIP METRICS")
        print("=" * 70)

        for name, values in totals.items():
            authoritative_rate = (
                values["authoritative_hits"] / len(records)
            )
            support_rate = (
                values["support_hits"] / len(records)
            )

            print("\n", name)
            print(
                "Authoritative Recall@5:",
                f"{authoritative_rate:.3f}",
            )
            print(
                "Accessible Answer-Support Hit Rate@5:",
                f"{support_rate:.3f}",
            )

        print("\nOWNERSHIP EVALUATION COMPLETED")
        print("Scope: 5 ownership development questions only.")

    finally:
        store.close()


if __name__ == "__main__":
    main()
