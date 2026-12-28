
from app.ingestion.pipeline import run_ingestion
from app.graph.builder import KnowledgeGraphBuilder
from app.retrieval.embeddings import EmbeddingModel
from app.retrieval.vector_store import VectorStore
from app.retrieval.hybrid_search import HybridSearch
from app.retrieval.graph_evidence import GraphEvidenceEngine
from app.generation.context_builder import ContextBuilder
from app.security.permissions import UserRole, AccessLevel


def verify_context(context_result, role):

    citations = context_result["citations"]

    assert (
        context_result["context_chars"]
        <= context_result["max_context_chars"]
    )

    chunk_ids = [
        item["chunk_id"] for item in citations
    ]

    assert len(chunk_ids) == len(set(chunk_ids))

    citation_ids = {
        item["citation_id"] for item in citations
    }

    for citation in citations:

        assert citation["citation_id"]
        assert citation["chunk_id"]
        assert citation["document_id"]
        assert citation["title"]
        assert citation["document_type"]
        assert citation["source_path"]
        assert citation["access_level"]

        if role == UserRole.EMPLOYEE:
            assert citation["access_level"] != "restricted"

        if role == UserRole.INCIDENT_RESPONDER:
            assert citation["access_level"] in {
                "public",
                "internal",
                "restricted",
            }

    for relationship in context_result["graph_relationships"]:

        assert relationship["source"]
        assert relationship["target"]
        assert relationship["relationship"]
        assert relationship["source_document_id"]
        assert relationship["citation_id"]
        assert relationship["chunk_id"]
        assert relationship["evidence_method"]

        assert (
            relationship["citation_id"] in citation_ids
        )

        assert (
            relationship["semantic_entailment_verified"]
            is False
        )


def main():

    print("HYBRID RAG + GRAPHRAG CONTEXT INTEGRATION TEST")
    print("=" * 70)

    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    graph = KnowledgeGraphBuilder().build()

    graph_engine = GraphEvidenceEngine(
        graph=graph,
        chunks=chunks,
    )

    embedding_model = EmbeddingModel()
    vector_store = VectorStore()

    try:

        hybrid_search = HybridSearch(
            chunks=chunks,
            embedding_model=embedding_model,
            vector_store=vector_store,
        )

        builder = ContextBuilder(
            max_context_chars=10000
        )

        query = "How does notification delivery work?"

        for role in UserRole:

            print(f"\nROLE: {role.value}")
            print("-" * 65)

            retrieval_results = hybrid_search.search(
                query=query,
                role=role,
                limit=10,
            )

            print(
                "Hybrid retrieval results:",
                len(retrieval_results),
            )

            if role == UserRole.EMPLOYEE:
                entity_ids = ["SVC-008"]
            else:
                entity_ids = ["INC-001"]

            graph_results = graph_engine.search(
                entity_ids=entity_ids,
                role=role,
                max_depth=2,
            )

            print(
                "Graph paths retrieved:",
                len(graph_results),
            )

            # GraphRAG-only test.
            graph_only = builder.build_context(
                retrieval_results=[],
                role=role,
                graph_results=graph_results,
            )

            print(
                "Graph-only evidence:",
                graph_only["graph_evidence_count"],
            )

            assert graph_only["graph_evidence_count"] > 0
            assert len(graph_only["graph_relationships"]) > 0

            verify_context(graph_only, role)

            print("Graph evidence and provenance: PASSED")

            # Duplicate hybrid candidate test.
            if retrieval_results:
                retrieval_results.append(
                    retrieval_results[0].copy()
                )

            # Combined Hybrid RAG + GraphRAG context.
            combined = builder.build_context(
                retrieval_results=retrieval_results,
                role=role,
                graph_results=graph_results,
            )

            print(
                "Hybrid evidence:",
                combined["hybrid_evidence_count"],
            )

            print(
                "Graph evidence:",
                combined["graph_evidence_count"],
            )

            print(
                "Total selected chunks:",
                combined["selected_chunks"],
            )

            print(
                "Graph relationships preserved:",
                len(combined["graph_relationships"]),
            )

            print(
                "Context characters:",
                combined["context_chars"],
            )

            print(
                "Context budget:",
                combined["max_context_chars"],
            )

            verify_context(combined, role)

            assert (
                combined["selected_chunks"]
                == len(combined["citations"])
            )

            assert (
                combined["selected_chunks"]
                <= combined["hybrid_evidence_count"]
                + combined["graph_evidence_count"]
            )

            assert combined["hybrid_evidence_count"] > 0
            assert combined["graph_evidence_count"] > 0

            assert len(combined["graph_relationships"]) > 0

            citation_ids = {
                item["citation_id"]
                for item in combined["citations"]
            }

            for relationship in combined["graph_relationships"]:

                assert (
                    relationship["citation_id"]
                    in citation_ids
                )

            print("RBAC validation: PASSED")
            print("Deduplication: PASSED")
            print("Context budget: PASSED")
            print("Citation metadata: PASSED")
            print("Graph relationship linking: PASSED")
            print("Combined context validation: PASSED")

        print(
            "\nALL HYBRID RAG + GRAPHRAG "
            "INTEGRATION TESTS PASSED"
        )

    finally:
        vector_store.close()


def test_context_builder_validation():

    print("\nCONTEXT BUILDER FAILURE-HANDLING TEST")
    print("=" * 70)

    builder = ContextBuilder(max_context_chars=1000)

    valid_chunk = {
        "chunk_id": "DOC-TEST::chunk_0001",
        "document_id": "DOC-TEST",
        "title": "Test Document",
        "document_type": "runbook",
        "content": "This is test evidence.",
        "access_level": "internal",
        "source_path": "data/raw/test.md",
        "version": "1",
    }

    valid_candidate = {
        "rrf_score": 0.05,
        "chunk": valid_chunk,
    }

    # Test 1: Malformed hybrid candidate.
    result = builder.build_context(
        [{"rrf_score": 0.05}],
        UserRole.EMPLOYEE,
    )

    assert result["selected_chunks"] == 0
    print("PASS: Malformed candidates rejected")

    # Test 2: Invalid access level.
    invalid_access = {
        "rrf_score": 0.05,
        "chunk": {
            **valid_chunk,
            "access_level": "unknown",
        },
    }

    result = builder.build_context(
        [invalid_access],
        UserRole.EMPLOYEE,
    )

    assert result["selected_chunks"] == 0
    print("PASS: Invalid access levels rejected")

    # Test 3: Invalid retrieval score.
    invalid_score = {
        **valid_candidate,
        "rrf_score": float("nan"),
    }

    result = builder.build_context(
        [invalid_score],
        UserRole.EMPLOYEE,
    )

    assert result["selected_chunks"] == 0
    print("PASS: Invalid retrieval scores rejected")

    # Test 4: Missing metadata.
    missing_metadata = {
        "rrf_score": 0.05,
        "chunk": {
            **valid_chunk,
            "title": "",
        },
    }

    result = builder.build_context(
        [missing_metadata],
        UserRole.EMPLOYEE,
    )

    assert result["selected_chunks"] == 0
    print("PASS: Missing metadata rejected")

    # Test 5: Invalid context budgets.
    invalid_budgets = [0, -100, 1.5, "6000", True]

    for budget in invalid_budgets:

        try:
            ContextBuilder(max_context_chars=budget)

        except ValueError:
            continue

        raise AssertionError(
            f"Invalid budget accepted: {budget}"
        )

    print("PASS: Invalid context budgets rejected")

    # Test 6: Invalid retrieval input.
    try:
        builder.build_context(
            "not-a-list",
            UserRole.EMPLOYEE,
        )

    except ValueError:
        pass

    else:
        raise AssertionError(
            "Invalid retrieval input accepted"
        )

    print("PASS: Invalid retrieval input rejected")

    # Test 7: Restricted hybrid evidence denied.
    restricted_candidate = {
        "rrf_score": 0.05,
        "chunk": {
            **valid_chunk,
            "access_level": AccessLevel.RESTRICTED.value,
        },
    }

    result = builder.build_context(
        [restricted_candidate],
        UserRole.EMPLOYEE,
    )

    assert result["selected_chunks"] == 0
    print("PASS: Restricted hybrid evidence denied")

    # Test 8: Valid hybrid evidence accepted.
    result = builder.build_context(
        [valid_candidate],
        UserRole.EMPLOYEE,
    )

    assert result["hybrid_evidence_count"] == 1
    print("PASS: Valid hybrid evidence accepted")

    # Test 9: Valid GraphRAG evidence accepted.
    valid_graph_results = [{
        "relationship_evidence": [{
            "source": "SVC-001",
            "target": "TEAM-001",
            "relationship": "OWNED_BY",
            "source_document_id": "DOC-TEST",
            "evidence_method": "entity_id_co_occurrence",
            "matching_evidence": [valid_chunk],
        }]
    }]

    result = builder.build_context(
        retrieval_results=[],
        role=UserRole.EMPLOYEE,
        graph_results=valid_graph_results,
    )

    assert result["graph_evidence_count"] == 1
    assert len(result["graph_relationships"]) == 1
    print("PASS: Valid GraphRAG evidence accepted")

    # Test 10: Restricted GraphRAG evidence denied.
    restricted_graph_chunk = {
        **valid_chunk,
        "chunk_id": "DOC-RESTRICTED::chunk_0001",
        "document_id": "DOC-RESTRICTED",
        "access_level": "restricted",
    }

    restricted_graph_results = [{
        "relationship_evidence": [{
            "source": "INC-001",
            "target": "SVC-001",
            "relationship": "AFFECTS",
            "source_document_id": "DOC-RESTRICTED",
            "matching_evidence": [restricted_graph_chunk],
        }]
    }]

    result = builder.build_context(
        retrieval_results=[],
        role=UserRole.EMPLOYEE,
        graph_results=restricted_graph_results,
    )

    assert result["graph_evidence_count"] == 0
    print("PASS: Restricted GraphRAG evidence denied")

    # Test 11: Invalid graph evidence rejected.
    invalid_graph_results = [{
        "relationship_evidence": [{
            "source": "SVC-001",
            "target": "TEAM-001",
            "relationship": "OWNED_BY",
            "source_document_id": "DOC-TEST",
            "matching_evidence": [{
                "chunk_id": "INVALID",
            }],
        }]
    }]

    result = builder.build_context(
        retrieval_results=[],
        role=UserRole.EMPLOYEE,
        graph_results=invalid_graph_results,
    )

    assert result["graph_evidence_count"] == 0
    print("PASS: Invalid GraphRAG evidence rejected")

    # Test 12: Invalid graph input rejected.
    try:
        builder.build_context(
            retrieval_results=[],
            role=UserRole.EMPLOYEE,
            graph_results="invalid",
        )

    except ValueError:
        pass

    else:
        raise AssertionError(
            "Invalid graph input accepted"
        )

    print("PASS: Invalid graph input rejected")

    print("\nALL FAILURE-HANDLING TESTS PASSED")


def test_context_budget_regression():

    print("\nCONTEXT BUDGET REGRESSION TEST")
    print("=" * 70)

    valid_chunk = {
        "chunk_id": "DOC-TEST::chunk_0001",
        "document_id": "DOC-TEST",
        "title": "Test Document",
        "document_type": "runbook",
        "content": "This is test evidence.",
        "access_level": "internal",
        "source_path": "data/raw/test.md",
        "version": "1",
    }

    graph_results = [{
        "relationship_evidence": [{
            "source": "SVC-001",
            "target": "TEAM-001",
            "relationship": "OWNED_BY",
            "source_document_id": "DOC-TEST",
            "evidence_method": "entity_id_co_occurrence",
            "matching_evidence": [valid_chunk],
        }]
    }]

    # Test 1: Evidence exceeding context budget
    # must not be counted or cited.

    small_builder = ContextBuilder(max_context_chars=10)

    result = small_builder.build_context(
        retrieval_results=[],
        role=UserRole.EMPLOYEE,
        graph_results=graph_results,
    )

    assert result["graph_evidence_count"] == 0
    assert len(result["graph_relationships"]) == 0
    assert result["selected_chunks"] == 0
    assert result["context_chars"] == 0

    print("PASS: Rejected graph evidence is not counted")

    # Test 2: Evidence within budget must be counted.

    normal_builder = ContextBuilder(max_context_chars=1000)

    result = normal_builder.build_context(
        retrieval_results=[],
        role=UserRole.EMPLOYEE,
        graph_results=graph_results,
    )

    assert result["graph_evidence_count"] == 1
    assert len(result["graph_relationships"]) == 1
    assert result["selected_chunks"] == 1

    print("PASS: Accepted graph evidence is counted")

    # Test 3: Hybrid and GraphRAG must reuse
    # the same chunk without duplicate context.

    hybrid_candidate = {
        "rrf_score": 0.05,
        "chunk": valid_chunk,
    }

    result = normal_builder.build_context(
        retrieval_results=[hybrid_candidate],
        role=UserRole.EMPLOYEE,
        graph_results=graph_results,
    )

    assert result["hybrid_evidence_count"] == 1
    assert result["graph_evidence_count"] == 1
    assert result["selected_chunks"] == 1
    assert len(result["citations"]) == 1
    assert len(result["graph_relationships"]) == 1

    assert result["citations"][0]["evidence_types"] == [
        "hybrid_rag",
        "graphrag",
    ]

    assert result["context"].count("[SOURCE: DOC-TEST]") == 1

    print("PASS: Hybrid and GraphRAG reuse one citation")

    print("\nALL CONTEXT BUDGET REGRESSION TESTS PASSED")


if __name__ == "__main__":

    main()

    test_context_builder_validation()

    test_context_budget_regression()
