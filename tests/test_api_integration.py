from fastapi.testclient import TestClient

from app.api import main as api_main


class StubPipeline:

    def answer(self, query, role, entity_ids=None, retrieval_limit=5, graph_depth=2):
        return {
            "status": "success",
            "query": query,
            "role": role,
            "answer": "Payment Orchestrator is owned by Payments Engineering. [C1]",
            "citations": [{"citation_id": "C1"}],
        }

    def close(self):
        pass


def test_root_and_health_endpoints(monkeypatch):
    monkeypatch.setattr(
        api_main,
        "EnterpriseQueryPipeline",
        StubPipeline,
    )

    with TestClient(api_main.app) as client:
        root_response = client.get("/")
        health_response = client.get("/health")

        assert root_response.status_code == 200
        assert health_response.status_code == 200
        assert health_response.json()["status"] == "healthy"


def test_query_endpoint_success(monkeypatch):
    monkeypatch.setattr(
        api_main,
        "EnterpriseQueryPipeline",
        StubPipeline,
    )

    with TestClient(api_main.app) as client:
        response = client.post(
            "/query",
            json={
                "query": "Who owns Payment Orchestrator?",
                "role": "employee",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "success"
        assert response.json()["citations"][0]["citation_id"] == "C1"


def test_query_validation_rejects_invalid_graph_depth(monkeypatch):
    monkeypatch.setattr(
        api_main,
        "EnterpriseQueryPipeline",
        StubPipeline,
    )

    with TestClient(api_main.app) as client:
        response = client.post(
            "/query",
            json={
                "query": "Test query",
                "role": "employee",
                "graph_depth": 4,
            },
        )

        assert response.status_code == 422
