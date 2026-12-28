from app.generation import query_pipeline


def test_real_retrieval_graph_and_context_pipeline(
    chunks,
    graph,
    monkeypatch,
):
    # Reuse existing session fixtures to avoid rebuilding ingestion and graph.
    monkeypatch.setattr(
        query_pipeline,
        "run_ingestion",
        lambda: {"chunks": chunks},
    )

    class FixtureGraphBuilder:
        def build(self):
            return graph

    monkeypatch.setattr(
        query_pipeline,
        "KnowledgeGraphBuilder",
        lambda: FixtureGraphBuilder(),
    )

    # Mock only answer generation. Retrieval and evidence processing stay real.
    class StubAnswerGenerator:
        def generate(self, query, context_result):
            citations = context_result["citations"]

            assert citations, "Context should contain evidence citations"

            first_citation = citations[0]

            return {
                "status": "success",
                "answer": (
                    f"Evidence retrieved from "
                    f"{first_citation['title']}. "
                    f"[{first_citation['citation_id']}]"
                ),
                "citations": [first_citation],
                "validation": {
                    "valid": True,
                    "errors": [],
                    "semantic_entailment_verified": False,
                },
                "reason": None,
                "model": "integration-test-mock",
            }

    monkeypatch.setattr(
        query_pipeline,
        "AnswerGenerator",
        StubAnswerGenerator,
    )

    pipeline = query_pipeline.EnterpriseQueryPipeline()

    try:
        result = pipeline.answer(
            query="Which services are affected by the payment processing incident?",
            role="incident_responder",
            entity_ids=["INC-001"],
            retrieval_limit=5,
            graph_depth=2,
        )

        assert result["status"] == "success"
        assert result["retrieval"]["hybrid_results"] > 0
        assert result["retrieval"]["graph_paths"] > 0
        assert result["retrieval"]["selected_chunks"] > 0
        assert result["retrieval"]["context_chars"] > 0
        assert result["evidence_citations"]
        assert result["graph_evidence_citations"]
        assert result["citations"]
        assert result["semantic_entailment_verified"] is False

        evidence_ids = {
            item["citation_id"]
            for item in result["evidence_citations"]
        }

        for citation in result["citations"]:
            assert citation["citation_id"] in evidence_ids

    finally:
        pipeline.close()
