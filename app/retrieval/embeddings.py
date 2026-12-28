from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384


class EmbeddingModel:
    def __init__(self):
        self.model = SentenceTransformer(
            MODEL_NAME,
            device="cpu",
        )

    def encode(self, texts):
        if not texts:
            return []

        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        return embeddings


if __name__ == "__main__":
    embedding_model = EmbeddingModel()

    sample_texts = [
        "Payment Orchestrator manages payment transactions.",
        "Identity Service handles user authentication.",
    ]

    vectors = embedding_model.encode(sample_texts)

    print("EMBEDDING MODEL TEST PASSED")
    print(f"Model: {MODEL_NAME}")
    print(f"Number of vectors: {len(vectors)}")
    print(f"Vector dimension: {vectors.shape[1]}")