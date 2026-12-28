
from sentence_transformers import CrossEncoder


class CrossEncoderReranker:

    def __init__(
        self,
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
    ):
        self.model = CrossEncoder(
            model_name,
            device="cpu",
        )

    @staticmethod
    def prepare_passage(chunk):
        title = chunk.get("title", "Unknown Document")
        document_type = chunk.get("document_type", "unknown")
        content = chunk["content"]

        return (
            f"Document title: {title}\n"
            f"Document type: {document_type}\n\n"
            f"Passage:\n{content}"
        )

    def rerank(self, query, candidates, top_k=5):
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        if not candidates:
            return []

        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        if not all(
            isinstance(candidate, dict)
            and isinstance(candidate.get("chunk"), dict)
            and isinstance(candidate["chunk"].get("content"), str)
            for candidate in candidates
        ):
            raise ValueError("Invalid candidate structure")

        pairs = [
            [
                query,
                self.prepare_passage(candidate["chunk"]),
            ]
            for candidate in candidates
        ]

        scores = self.model.predict(
            pairs,
            show_progress_bar=False,
        )

        reranked_results = []

        for candidate, score in zip(candidates, scores):
            result = candidate.copy()
            result["rerank_score"] = float(score)
            reranked_results.append(result)

        reranked_results.sort(
            key=lambda item: item["rerank_score"],
            reverse=True,
        )

        return reranked_results[:top_k]
