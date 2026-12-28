
from app.ingestion.pipeline import run_ingestion
from app.graph.builder import KnowledgeGraphBuilder
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.hybrid_search import HybridSearch
from app.retrieval.graph_evidence import GraphEvidenceEngine
from app.generation.context_builder import ContextBuilder
from app.generation.answer_generator import AnswerGenerator
from app.security.permissions import UserRole


class EnterpriseQueryPipeline:
    """
    End-to-end Enterprise Knowledge Intelligence pipeline.

    Flow:
        Ingestion
        -> Incremental Vector Indexing
        -> Hybrid Retrieval
        -> Graph Evidence Retrieval
        -> Context Building
        -> Gemini Generation
        -> Citation Validation
    """

    def __init__(self):

        self.vector_store = None
        self.closed = False
        self.indexing_result = None

        try:
            # 1. Load source documents and chunks.
            ingestion_result = run_ingestion()
            self.chunks = ingestion_result["chunks"]

            if not self.chunks:
                raise ValueError("No ingestion chunks available")

            # 2. Initialize embedding model.
            self.embedding_model = EmbeddingModel()

            # 3. Initialize persistent vector store.
            self.vector_store = VectorStore()

            # 4. Incrementally synchronize vector index.
            self.indexing_result = self.vector_store.sync_chunks(
                chunks=self.chunks,
                embedding_model=self.embedding_model,
            )

            # 5. Initialize hybrid retrieval.
            self.hybrid_search = HybridSearch(
                chunks=self.chunks,
                embedding_model=self.embedding_model,
                vector_store=self.vector_store,
            )

            # 6. Build knowledge graph.
            graph_builder = KnowledgeGraphBuilder()
            self.graph = graph_builder.build()

            # 7. Initialize graph evidence retrieval.
            self.graph_engine = GraphEvidenceEngine(
                graph=self.graph,
                chunks=self.chunks,
            )

            # 8. Initialize context builder.
            self.context_builder = ContextBuilder(
                max_context_chars=10000,
            )

            # 9. Initialize answer generator.
            self.answer_generator = AnswerGenerator()

        except Exception:
            # Cleanup must not hide the original initialization error.
            try:
                self.close()
            except Exception:
                pass

            raise

    def answer(
        self,
        query,
        role,
        entity_ids=None,
        retrieval_limit=5,
        graph_depth=2,
    ):
        """
        Generate an authorized, citation-validated answer.

        entity_ids:
            Optional graph starting IDs, such as INC-001.
        """

        if self.closed:
            raise RuntimeError("Query pipeline is closed")

        # Validate query.
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must be a non-empty string")

        # Validate role.
        role = UserRole(role)

        # Validate retrieval limit.
        if (
            isinstance(retrieval_limit, bool)
            or not isinstance(retrieval_limit, int)
            or retrieval_limit <= 0
        ):
            raise ValueError(
                "Retrieval limit must be a positive integer"
            )

        # Validate graph depth.
        if (
            isinstance(graph_depth, bool)
            or not isinstance(graph_depth, int)
            or not 1 <= graph_depth <= 3
        ):
            raise ValueError(
                "Graph depth must be between 1 and 3"
            )

        # Validate graph entity IDs.
        if entity_ids is None:
            entity_ids = []

        if not isinstance(entity_ids, (list, tuple)):
            raise ValueError(
                "Entity IDs must be a list or tuple"
            )

        if any(
            not isinstance(entity_id, str)
            or not entity_id.strip()
            for entity_id in entity_ids
        ):
            raise ValueError(
                "Every entity ID must be a non-empty string"
            )

        if len(set(entity_ids)) != len(entity_ids):
            raise ValueError("Duplicate entity IDs are not allowed")

        # STEP 1: Hybrid retrieval with RBAC.
        hybrid_results = self.hybrid_search.search(
            query=query,
            role=role,
            limit=retrieval_limit,
        )

        # STEP 2: Graph evidence retrieval with RBAC.
        graph_results = []

        if entity_ids:
            graph_results = self.graph_engine.search(
                entity_ids=entity_ids,
                role=role,
                max_depth=graph_depth,
            )

        # STEP 3: Build unified authorized context.
        context_result = self.context_builder.build_context(
            retrieval_results=hybrid_results,
            role=role,
            graph_results=graph_results,
        )

        # STEP 4: Generate and validate answer.
        generation_result = self.answer_generator.generate(
            query=query,
            context_result=context_result,
        )

        # STEP 5: Preserve complete evidence provenance.
        # Answer citations and evidence citations serve
        # different purposes and must remain separate.

        evidence_citations = context_result["citations"]

        graph_evidence_citations = [
            citation
            for citation in evidence_citations
            if "graphrag" in citation.get("evidence_types", [])
        ]

        return {
            "status": generation_result["status"],
            "query": query,
            "role": role.value,
            "answer": generation_result["answer"],

            # Citations actually used in the generated answer.
            "citations": generation_result["citations"],

            # All citations supplied to the generation context.
            "evidence_citations": evidence_citations,

            # Citations associated with GraphRAG evidence.
            "graph_evidence_citations": graph_evidence_citations,

            "validation": generation_result["validation"],
            "reason": generation_result["reason"],
            "model": generation_result["model"],
            "semantic_entailment_verified": False,
            "indexing": self.indexing_result,

            "retrieval": {
                "hybrid_results": len(hybrid_results),
                "graph_paths": len(graph_results),
                "selected_chunks": context_result["selected_chunks"],
                "hybrid_evidence": context_result[
                    "hybrid_evidence_count"
                ],
                "graph_evidence": context_result[
                    "graph_evidence_count"
                ],
                "context_chars": context_result["context_chars"],
            },

            "graph_relationships": context_result[
                "graph_relationships"
            ],
        }

    def close(self):
        """
        Idempotent resource cleanup.
        """

        if self.closed:
            return

        self.closed = True

        vector_store = self.vector_store
        self.vector_store = None

        if vector_store is not None:
            vector_store.close()


if __name__ == "__main__":

    pipeline = EnterpriseQueryPipeline()

    try:
        result = pipeline.answer(
            query=(
                "Which services are affected by "
                "the payment processing incident?"
            ),
            role=UserRole.INCIDENT_RESPONDER,
            entity_ids=["INC-001"],
            retrieval_limit=5,
            graph_depth=2,
        )

        print("\nENTERPRISE KNOWLEDGE INTELLIGENCE ENGINE")
        print("=" * 65)
        print("Status:", result["status"])
        print("Role:", result["role"])
        print("Indexing:", result["indexing"])
        print("Answer:", result["answer"])
        print("Retrieval:", result["retrieval"])
        print("Answer citations:", len(result["citations"]))
        print("All evidence citations:", len(result["evidence_citations"]))
        print(
            "Graph evidence citations:",
            len(result["graph_evidence_citations"]),
        )
        print(
            "Semantic entailment verified:",
            result["semantic_entailment_verified"],
        )

    finally:
        pipeline.close()
