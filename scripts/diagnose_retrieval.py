from app.ingestion.pipeline import run_ingestion
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.sparse_search import SparseSearch
from app.retrieval.hybrid_search import HybridSearch
from app.security.permissions import UserRole


QUERY = "Which service handles payment processing?"
TARGET_DOCUMENT = "SERVICE-CATALOG-001"
ROLE = UserRole.INCIDENT_RESPONDER


def print_results(title, results):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)

    found = False

    for rank, result in enumerate(results, start=1):

        if hasattr(result, "payload"):
            payload = result.payload
            score = result.score
        elif "chunk" in result:
            payload = result["chunk"]
            score = result.get("score", result.get("rrf_score"))
        else:
            payload = result
            score = None

        document_id = payload.get("document_id")
        chunk_id = payload.get("chunk_id")

        if document_id == TARGET_DOCUMENT:
            found = True

        print(
            f"Rank: {rank:02d} | "
            f"Document: {document_id} | "
            f"Chunk: {chunk_id} | "
            f"Score: {score}"
        )

    if not found:
        print(f"\n{TARGET_DOCUMENT} NOT FOUND IN RESULTS")


def main():

    print("RETRIEVAL DIAGNOSTIC STARTED")
    print("Query:", QUERY)
    print("Target:", TARGET_DOCUMENT)
    print("Role:", ROLE.value)

    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()
    sparse_search = SparseSearch(chunks)

    hybrid_search = HybridSearch(
        chunks,
        embedding_model,
        vector_store,
    )

    try:

        query_vector = embedding_model.encode([QUERY])[0]

        dense_results = vector_store.search(
            query_vector=query_vector,
            role=ROLE,
            limit=20,
        )

        sparse_results = sparse_search.search(
            query=QUERY,
            role=ROLE,
            limit=20,
        )

        hybrid_results = hybrid_search.search(
            query=QUERY,
            role=ROLE,
            limit=20,
        )

        print_results("DENSE TOP 20", dense_results)
        print_results("SPARSE TOP 20", sparse_results)
        print_results("HYBRID TOP 20", hybrid_results)

        print("\n" + "=" * 75)
        print("DIAGNOSTIC COMPLETED")
        print("=" * 75)

    finally:
        vector_store.close()


if __name__ == "__main__":
    main()