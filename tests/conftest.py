import pytest

from app.ingestion.pipeline import run_ingestion
from app.graph.builder import KnowledgeGraphBuilder


@pytest.fixture(scope="session")
def chunks():
    ingestion_result = run_ingestion()
    return ingestion_result["chunks"]


@pytest.fixture(scope="session")
def graph():
    return KnowledgeGraphBuilder().build()
