
import unittest


class TestAPIResponseConsistency(unittest.TestCase):

    def setUp(self):
        self.response = {
            "citations": [
                {"citation_id": "C1"}
            ],
            "evidence_citations": [
                {
                    "citation_id": "C1",
                    "evidence_types": ["hybrid_rag", "graphrag"],
                },
                {
                    "citation_id": "C2",
                    "evidence_types": ["graphrag"],
                },
                {
                    "citation_id": "C3",
                    "evidence_types": ["hybrid_rag"],
                },
            ],
            "graph_evidence_citations": [
                {
                    "citation_id": "C1",
                    "evidence_types": ["hybrid_rag", "graphrag"],
                },
                {
                    "citation_id": "C2",
                    "evidence_types": ["graphrag"],
                },
            ],
            "graph_relationships": [
                {"citation_id": "C1"},
                {"citation_id": "C2"},
            ],
        }

    def test_graph_relationships_reference_existing_evidence(self):
        evidence_ids = {
            item["citation_id"]
            for item in self.response["evidence_citations"]
        }

        for relationship in self.response["graph_relationships"]:
            self.assertIn(
                relationship["citation_id"],
                evidence_ids,
            )

    def test_graph_citations_are_graph_evidence(self):
        for citation in self.response["graph_evidence_citations"]:
            self.assertIn(
                "graphrag",
                citation["evidence_types"],
            )

    def test_answer_citations_are_subset_of_evidence(self):
        evidence_ids = {
            item["citation_id"]
            for item in self.response["evidence_citations"]
        }

        for citation in self.response["citations"]:
            self.assertIn(
                citation["citation_id"],
                evidence_ids,
            )


if __name__ == "__main__":
    unittest.main()
