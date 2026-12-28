
from app.ingestion.pipeline import run_ingestion
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.security.permissions import UserRole


def main():
    chunks = run_ingestion()["chunks"]

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()

    try:
        query = "Which services were affected by payment incidents?"
        query_vector = embedding_model.encode([query])[0]

        for role in UserRole:
            results = vector_store.search(
                query_vector=query_vector,
                role=role,
                limit=10,
            )

            print(f"\nROLE: {role.value}")

            access_levels = {
                result.payload["access_level"]
                for result in results
            }

            print("Results:", len(results))
            print("Access levels:", sorted(access_levels))

            for result in results:
                print(
                    result.payload["document_id"],
                    result.payload["access_level"],
                )

            if role == UserRole.EMPLOYEE:
                assert "restricted" not in access_levels

        print("\nVECTOR RBAC TEST PASSED")

    finally:
        vector_store.close()


if __name__ == "__main__":
    main()
