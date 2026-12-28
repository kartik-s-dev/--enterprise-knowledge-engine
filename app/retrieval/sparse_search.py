
from rank_bm25 import BM25Okapi

from app.ingestion.pipeline import run_ingestion
from app.security.permissions import UserRole, ROLE_ACCESS


class SparseSearch:
    def __init__(self, chunks):
        if not chunks:
            raise ValueError("Cannot initialize BM25 with empty chunks")

        self.chunks = chunks

        self.role_indexes = {}

        for role in UserRole:
            allowed_levels = {
                level.value for level in ROLE_ACCESS[role]
            }

            authorized_chunks = [
                chunk for chunk in chunks
                if chunk["access_level"] in allowed_levels
            ]

            if authorized_chunks:
                tokenized_corpus = [
                    self.tokenize(chunk["content"])
                    for chunk in authorized_chunks
                ]

                self.role_indexes[role] = {
                    "chunks": authorized_chunks,
                    "bm25": BM25Okapi(tokenized_corpus),
                }

    @staticmethod
    def tokenize(text):
        return text.lower().split()

    def search(self, query, role, limit=5):
        if limit <= 0:
            raise ValueError("Search limit must be greater than zero")

        role = UserRole(role)

        index = self.role_indexes.get(role)

        if index is None:
            return []

        query_tokens = self.tokenize(query)

        scores = index["bm25"].get_scores(query_tokens)
        authorized_chunks = index["chunks"]

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True,
        )

        results = []

        for i in ranked_indices:
            if scores[i] <= 0:
                continue

            results.append({
                "score": float(scores[i]),
                "chunk": authorized_chunks[i],
            })

            if len(results) >= limit:
                break

        return results


if __name__ == "__main__":
    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    sparse_search = SparseSearch(chunks)

    queries = [
        "Payment Orchestrator",
        "Identity Service",
        "SVC-002",
        "TEAM-003",
    ]

    print("BM25 SPARSE SEARCH TEST")

    for role in UserRole:
        print(f"\nROLE: {role.value}")

        for query in queries:
            results = sparse_search.search(
                query=query,
                role=role,
                limit=3,
            )

            print(f"\nQUERY: {query}")

            for rank, result in enumerate(results, start=1):
                chunk = result["chunk"]

                print(
                    f"Rank: {rank} | "
                    f"Document: {chunk['document_id']} | "
                    f"Access: {chunk['access_level']}"
                )

    print("\nBM25 RBAC TEST COMPLETED")
