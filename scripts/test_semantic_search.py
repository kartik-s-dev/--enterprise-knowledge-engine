from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def main():
    print("STARTING SEMANTIC SEARCH TEST")

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()

    queries = [
        "Which service handles payment processing?",
        "Which team manages user authentication?",
        "Which services were affected by payment incidents?",
    ]

    try:
        for query in queries:
            print("\n" + "=" * 70)
            print(f"QUERY: {query}")
            print("=" * 70)

            query_vector = embedding_model.encode([query])[0]

            results = vector_store.search(
                query_vector=query_vector,
                role="incident_responder",
                limit=3,
            )

            if not results:
                print("No matching documents found.")
                continue

            for rank, result in enumerate(results, start=1):
                payload = result.payload

                print(f"\nRank: {rank}")
                print(f"Score: {result.score:.4f}")
                print(f"Document: {payload['document_id']}")
                print(f"Chunk: {payload['chunk_id']}")
                print(f"Title: {payload['title']}")
                print(f"Access: {payload['access_level']}")
                print(f"Content: {payload['content'][:300]}...")

    finally:
        vector_store.close()

    print("\nSEMANTIC SEARCH TEST COMPLETED")


if __name__ == "__main__":
    main()