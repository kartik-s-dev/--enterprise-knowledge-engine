
import math

from app.security.permissions import (
    UserRole,
    AccessLevel,
    can_access,
)


class ContextBuilder:

    REQUIRED_FIELDS = (
        "chunk_id",
        "document_id",
        "title",
        "document_type",
        "content",
        "access_level",
        "source_path",
    )

    ALLOWED_RELATIONSHIPS = {
        "OWNED_BY",
        "DEPENDS_ON",
        "AFFECTS",
    }

    def __init__(self, max_context_chars=6000):

        if (
            isinstance(max_context_chars, bool)
            or not isinstance(max_context_chars, int)
            or max_context_chars <= 0
        ):
            raise ValueError(
                "Context budget must be a positive integer"
            )

        self.max_context_chars = max_context_chars

    @staticmethod
    def is_accessible(chunk, role):

        if not isinstance(chunk, dict):
            return False

        try:
            access_level = AccessLevel(
                chunk.get("access_level")
            )
        except (ValueError, TypeError):
            return False

        return can_access(role, access_level)

    @classmethod
    def validate_chunk(cls, chunk):

        if not isinstance(chunk, dict):
            return False

        for field in cls.REQUIRED_FIELDS:

            value = chunk.get(field)

            if not isinstance(value, str) or not value.strip():
                return False

        return True

    @classmethod
    def validate_candidate(cls, candidate):

        if not isinstance(candidate, dict):
            return False

        chunk = candidate.get("chunk")

        if not cls.validate_chunk(chunk):
            return False

        score = candidate.get("rrf_score", 0.0)

        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
        ):
            return False

        return True

    def _build_hybrid_context(self, retrieval_results, role):

        authorized_candidates = []

        for candidate in retrieval_results:

            if not self.validate_candidate(candidate):
                continue

            chunk = candidate["chunk"]

            if not self.is_accessible(chunk, role):
                continue

            authorized_candidates.append(candidate)

        authorized_candidates.sort(
            key=lambda item: item.get("rrf_score", 0.0),
            reverse=True,
        )

        selected_chunks = []
        seen_chunk_ids = set()

        for candidate in authorized_candidates:

            chunk = candidate["chunk"]
            chunk_id = chunk["chunk_id"]

            if chunk_id in seen_chunk_ids:
                continue

            seen_chunk_ids.add(chunk_id)
            selected_chunks.append(candidate)

        return selected_chunks

    def build_context(
        self,
        retrieval_results,
        role,
        graph_results=None,
    ):

        role = UserRole(role)

        if not isinstance(retrieval_results, list):
            raise ValueError(
                "Retrieval results must be a list"
            )

        if graph_results is None:
            graph_results = []

        if not isinstance(graph_results, list):
            raise ValueError(
                "Graph results must be a list"
            )

        hybrid_candidates = self._build_hybrid_context(
            retrieval_results,
            role,
        )

        context_parts = []
        citations = []
        graph_relationships = []

        used_chars = 0


        graph_reserve = (
            int(self.max_context_chars * 0.25)
            if graph_results
            else 0
        )
        hybrid_budget = self.max_context_chars - graph_reserve
        citation_by_chunk_id = {}

        hybrid_chunk_ids = set()
        graph_chunk_ids = set()

        seen_graph_relationships = set()

        # --------------------------------------------------
        # STEP 1: Add authorized Hybrid RAG evidence.
        # --------------------------------------------------

        for candidate in hybrid_candidates:

            chunk = candidate["chunk"]
            chunk_id = chunk["chunk_id"]

            content = chunk["content"].strip()

            source_block = (
                f"[EVIDENCE TYPE: HYBRID RAG]\n"
                f"[SOURCE: {chunk['document_id']}]\n"
                f"[CHUNK: {chunk_id}]\n"
                f"[TITLE: {chunk['title']}]\n"
                f"[DOCUMENT TYPE: {chunk['document_type']}]\n"
                f"[VERSION: {chunk.get('version', 'unknown')}]\n"
                f"[SOURCE PATH: {chunk['source_path']}]\n"
                f"[CONTENT]\n"
                f"{content}\n"
            )

            separator = "\n---\n" if context_parts else ""
            required_chars = len(separator) + len(source_block)

            if used_chars + required_chars > hybrid_budget:
                continue

            context_parts.append(source_block)
            used_chars += required_chars

            citation_id = f"C{len(citations) + 1}"

            citations.append({
                "citation_id": citation_id,
                "evidence_type": "hybrid_rag",
                "evidence_types": ["hybrid_rag"],
                "chunk_id": chunk_id,
                "document_id": chunk["document_id"],
                "title": chunk["title"],
                "document_type": chunk["document_type"],
                "version": chunk.get("version"),
                "source_path": chunk["source_path"],
                "access_level": chunk["access_level"],
                "retrieval_score": candidate.get(
                    "rrf_score",
                    0.0,
                ),
            })

            citation_by_chunk_id[chunk_id] = citation_id
            hybrid_chunk_ids.add(chunk_id)

        # --------------------------------------------------
        # STEP 2: Validate and preserve GraphRAG evidence.
        # --------------------------------------------------

        for graph_result in graph_results:

            if not isinstance(graph_result, dict):
                continue

            relationships = graph_result.get(
                "relationship_evidence",
                [],
            )

            if not isinstance(relationships, list):
                continue

            for relationship in relationships:

                if not isinstance(relationship, dict):
                    continue

                source = relationship.get("source")
                target = relationship.get("target")

                relationship_type = relationship.get(
                    "relationship"
                )

                source_document_id = relationship.get(
                    "source_document_id"
                )

                if not all(
                    isinstance(value, str) and value.strip()
                    for value in (
                        source,
                        target,
                        relationship_type,
                        source_document_id,
                    )
                ):
                    continue

                if relationship_type not in self.ALLOWED_RELATIONSHIPS:
                    continue

                matching_evidence = relationship.get(
                    "matching_evidence",
                    [],
                )

                if not isinstance(matching_evidence, list):
                    continue

                for chunk in matching_evidence:

                    if not self.validate_chunk(chunk):
                        continue

                    if not self.is_accessible(chunk, role):
                        continue

                    if chunk["document_id"] != source_document_id:
                        continue

                    chunk_id = chunk["chunk_id"]

                    relationship_key = (
                        source,
                        target,
                        relationship_type,
                        source_document_id,
                        chunk_id,
                    )

                    if relationship_key in seen_graph_relationships:
                        continue

                    citation_id = citation_by_chunk_id.get(
                        chunk_id
                    )

                    # --------------------------------------
                    # CASE A: Chunk already exists in context.
                    # Reuse its citation.
                    # --------------------------------------

                    if citation_id is not None:

                        existing_citation = next(
                            (
                                item for item in citations
                                if item["citation_id"] == citation_id
                            ),
                            None,
                        )

                        if existing_citation is None:
                            continue

                        if "graphrag" not in existing_citation["evidence_types"]:
                            existing_citation["evidence_types"].append(
                                "graphrag"
                            )

                    # --------------------------------------
                    # CASE B: New GraphRAG chunk.
                    # Add only if context budget permits.
                    # --------------------------------------

                    else:

                        content = chunk["content"].strip()

                        source_block = (
                            f"[EVIDENCE TYPE: GRAPHRAG]\n"
                            f"[GRAPH RELATIONSHIP: "
                            f"{source} --{relationship_type}--> "
                            f"{target}]\n"
                            f"[SOURCE: {chunk['document_id']}]\n"
                            f"[CHUNK: {chunk_id}]\n"
                            f"[TITLE: {chunk['title']}]\n"
                            f"[DOCUMENT TYPE: "
                            f"{chunk['document_type']}]\n"
                            f"[VERSION: "
                            f"{chunk.get('version', 'unknown')}]\n"
                            f"[SOURCE PATH: "
                            f"{chunk['source_path']}]\n"
                            f"[CONTENT]\n"
                            f"{content}\n"
                        )

                        separator = (
                            "\n---\n" if context_parts else ""
                        )

                        required_chars = (
                            len(separator) + len(source_block)
                        )

                        if used_chars + required_chars > self.max_context_chars:
                            continue

                        context_parts.append(source_block)
                        used_chars += required_chars

                        citation_id = f"C{len(citations) + 1}"

                        citations.append({
                            "citation_id": citation_id,
                            "evidence_type": "graphrag",
                            "evidence_types": ["graphrag"],
                            "chunk_id": chunk_id,
                            "document_id": chunk["document_id"],
                            "title": chunk["title"],
                            "document_type": chunk["document_type"],
                            "version": chunk.get("version"),
                            "source_path": chunk["source_path"],
                            "access_level": chunk["access_level"],
                            "semantic_entailment_verified": False,
                        })

                        citation_by_chunk_id[chunk_id] = citation_id

                    # --------------------------------------
                    # Count graph evidence only after the
                    # evidence is confirmed in the context.
                    # --------------------------------------

                    seen_graph_relationships.add(
                        relationship_key
                    )

                    graph_chunk_ids.add(chunk_id)

                    graph_relationships.append({
                        "source": source,
                        "target": target,
                        "relationship": relationship_type,
                        "source_document_id": source_document_id,
                        "citation_id": citation_id,
                        "chunk_id": chunk_id,
                        "evidence_method": relationship.get(
                            "evidence_method",
                            "entity_id_co_occurrence",
                        ),
                        "semantic_entailment_verified": False,
                    })

        # --------------------------------------------------
        # STEP 3: Return unified context and provenance.
        # --------------------------------------------------

        return {
            "context": "\n---\n".join(context_parts),
            "citations": citations,
            "graph_relationships": graph_relationships,
            "selected_chunks": len(citations),
            "hybrid_evidence_count": len(hybrid_chunk_ids),
            "graph_evidence_count": len(graph_chunk_ids),
            "context_chars": used_chars,
            "max_context_chars": self.max_context_chars,
            "role": role.value,
        }
