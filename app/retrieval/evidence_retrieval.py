
from app.ingestion.pipeline import run_ingestion
from app.security.permissions import UserRole, AccessLevel, can_access


class EvidenceRetriever:

    def __init__(self, chunks):
        if not isinstance(chunks, list):
            raise ValueError("Chunks must be a list")

        self.chunks = chunks
        self.document_chunks = {}

        for chunk in chunks:
            if not isinstance(chunk, dict):
                continue

            document_id = chunk.get("document_id")

            if not isinstance(document_id, str) or not document_id.strip():
                continue

            self.document_chunks.setdefault(
                document_id, []
            ).append(chunk)

    @staticmethod
    def is_chunk_accessible(chunk, role):
        if not isinstance(chunk, dict):
            return False

        access_level = chunk.get("access_level")

        try:
            access_level = AccessLevel(access_level)
        except (ValueError, TypeError):
            return False

        return can_access(role, access_level)

    def retrieve_by_document_ids(self, document_ids, role):
        role = UserRole(role)

        if not isinstance(document_ids, (list, tuple, set)):
            raise ValueError("Document IDs must be a list, tuple, or set")

        results = []
        seen_chunk_ids = set()

        for document_id in document_ids:

            if not isinstance(document_id, str) or not document_id.strip():
                continue

            matching_chunks = self.document_chunks.get(
                document_id, []
            )

            for chunk in matching_chunks:

                chunk_id = chunk.get("chunk_id")

                if not isinstance(chunk_id, str) or not chunk_id.strip():
                    continue

                if chunk_id in seen_chunk_ids:
                    continue

                if not self.is_chunk_accessible(chunk, role):
                    continue

                required_fields = (
                    "title",
                    "content",
                    "source_path",
                )

                if not all(
                    isinstance(chunk.get(field), str)
                    and chunk[field].strip()
                    for field in required_fields
                ):
                    continue

                seen_chunk_ids.add(chunk_id)

                results.append({
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "title": chunk["title"],
                    "document_type": chunk.get(
                        "document_type", "unknown"
                    ),
                    "version": chunk.get("version"),
                    "content": chunk["content"],
                    "access_level": chunk["access_level"],
                    "source_path": chunk["source_path"],
                })

        return results

    def retrieve_for_graph_paths(self, graph_paths, role):
        if not isinstance(graph_paths, list):
            raise ValueError("Graph paths must be a list")

        document_ids = []

        for path in graph_paths:

            if not isinstance(path, dict):
                continue

            relationships = path.get("relationships", [])

            for relationship in relationships:

                if not isinstance(relationship, dict):
                    continue

                document_id = relationship.get(
                    "source_document_id"
                )

                if (
                    isinstance(document_id, str)
                    and document_id.strip()
                    and document_id not in document_ids
                ):
                    document_ids.append(document_id)

        return self.retrieve_by_document_ids(
            document_ids=document_ids,
            role=role,
        )


def main():
    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    retriever = EvidenceRetriever(chunks)

    test_document_ids = [
        "DOC-001",
        "SERVICE-CATALOG-001",
    ]

    print("EVIDENCE RETRIEVAL RBAC TEST")
    print("=" * 65)

    for role in UserRole:

        evidence = retriever.retrieve_by_document_ids(
            document_ids=test_document_ids,
            role=role,
        )

        print(f"\nROLE: {role.value}")
        print("Requested documents:", test_document_ids)
        print("Evidence chunks retrieved:", len(evidence))

        access_levels = {
            item["access_level"] for item in evidence
        }

        print("Accessible levels:", sorted(access_levels))

        for item in evidence:
            print(
                f"Document: {item['document_id']} | "
                f"Access: {item['access_level']} | "
                f"Type: {item['document_type']} | "
                f"Version: {item['version']} | "
                f"Chunk: {item['chunk_id']}"
            )

        if role == UserRole.EMPLOYEE:
            assert all(
                item["access_level"] != "restricted"
                for item in evidence
            )

        if role == UserRole.INCIDENT_RESPONDER:
            assert any(
                item["access_level"] == "restricted"
                for item in evidence
            )

    print("\nEVIDENCE RETRIEVAL RBAC TEST PASSED")


if __name__ == "__main__":
    main()
