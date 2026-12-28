
from app.ingestion.pipeline import run_ingestion
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.sparse_search import SparseSearch
from app.retrieval.reranker import CrossEncoderReranker
from app.security.permissions import UserRole


class HybridSearch:
    def __init__(
        self,
        chunks,
        embedding_model,
        vector_store,
        reranker=None,
    ):
        self.chunks = chunks
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        self.sparse_search = SparseSearch(chunks)
        self.reranker = reranker

    @staticmethod
    def reciprocal_rank_fusion(
        dense_results,
        sparse_results,
        k=60,
    ):
        fused_scores = {}
        chunk_lookup = {}

        for rank, result in enumerate(dense_results, start=1):
            chunk_id = result.payload["chunk_id"]

            fused_scores[chunk_id] = (
                fused_scores.get(chunk_id, 0.0)
                + 1 / (k + rank)
            )

            chunk_lookup[chunk_id] = result.payload

        for rank, result in enumerate(sparse_results, start=1):
            chunk = result["chunk"]
            chunk_id = chunk["chunk_id"]

            fused_scores[chunk_id] = (
                fused_scores.get(chunk_id, 0.0)
                + 1 / (k + rank)
            )

            chunk_lookup[chunk_id] = chunk

        ranked_ids = sorted(
            fused_scores,
            key=lambda chunk_id: fused_scores[chunk_id],
            reverse=True,
        )

        return [
            {
                "chunk_id": chunk_id,
                "rrf_score": fused_scores[chunk_id],
                "chunk": chunk_lookup[chunk_id],
            }
            for chunk_id in ranked_ids
        ]

    def search(self, query, role, limit=5):
        role = UserRole(role)

        if limit <= 0:
            raise ValueError("Search limit must be greater than zero")

        query_vector = self.embedding_model.encode([query])[0]

        dense_results = self.vector_store.search(
            query_vector=query_vector,
            role=role,
            limit=limit,
        )

        sparse_results = self.sparse_search.search(
            query=query,
            role=role,
            limit=limit,
        )

        fused_results = self.reciprocal_rank_fusion(
            dense_results,
            sparse_results,
        )

        return fused_results[:limit]

    def search_reranked(
        self,
        query,
        role,
        candidate_limit=20,
        top_k=5,
    ):
        if self.reranker is None:
            raise RuntimeError("Cross-Encoder reranker is not configured")

        if candidate_limit <= 0 or top_k <= 0:
            raise ValueError("Candidate and output limits must be positive")

        role = UserRole(role)

        candidates = self.search(
            query=query,
            role=role,
            limit=candidate_limit,
        )

        return self.reranker.rerank(
            query=query,
            candidates=candidates,
            top_k=top_k,
        )


if __name__ == "__main__":
    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()
    reranker = CrossEncoderReranker()

    try:
        hybrid_search = HybridSearch(
            chunks,
            embedding_model,
            vector_store,
            reranker=reranker,
        )

        query = "Which service handles payment processing?"

        print("HYBRID SEARCH + CROSS-ENCODER RERANKING")
        print("=" * 65)

        results = hybrid_search.search_reranked(
            query=query,
            role=UserRole.INCIDENT_RESPONDER,
            candidate_limit=20,
            top_k=5,
        )

        for rank, result in enumerate(results, start=1):
            chunk = result["chunk"]

            print(f"\nRank: {rank}")
            print(f"Rerank Score: {result['rerank_score']:.4f}")
            print(f"RRF Score: {result['rrf_score']:.6f}")
            print(f"Document: {chunk['document_id']}")
            print(f"Access: {chunk['access_level']}")
            print(f"Chunk: {result['chunk_id']}")
            print(f"Title: {chunk['title']}")

        print("\nHYBRID + RERANKING TEST COMPLETED")

    finally:
        vector_store.close()
