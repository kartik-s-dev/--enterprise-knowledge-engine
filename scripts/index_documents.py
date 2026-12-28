from app.ingestion.pipeline import run_ingestion
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore


def main():
    print("STARTING INCREMENTAL DOCUMENT INDEXING")

    # Step 1: Load and chunk documents.
    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    print(f"Documents loaded: {ingestion_result['documents_processed']}")
    print(f"Chunks prepared: {len(chunks)}")

    # Step 2: Initialize embedding model.
    embedding_model = EmbeddingModel()

    # Step 3: Synchronize Qdrant incrementally.
    vector_store = VectorStore()

    try:
        result = vector_store.sync_chunks(
            chunks,
            embedding_model,
        )

        print("\nINCREMENTAL DOCUMENT INDEXING PASSED")
        print(f"Total chunks: {result['total_chunks']}")
        print(f"Unchanged embeddings reused: {result['unchanged_reused']}")
        print(f"New or changed chunks: {result['new_or_changed']}")
        print(f"New embeddings generated: {result['embeddings_generated']}")
        print(f"Metadata refreshed: {result['metadata_refreshed']}")
        print(f"Stale chunks deleted: {result['stale_deleted']}")

    finally:
        vector_store.close()


if __name__ == "__main__":
    main()