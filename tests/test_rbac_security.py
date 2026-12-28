from app.security.permissions import UserRole
from app.retrieval.evidence_retrieval import EvidenceRetriever
from app.graph.traversal import GraphTraversal


def test_evidence_rbac(chunks):
    retriever = EvidenceRetriever(chunks)

    all_document_ids = list(retriever.document_chunks.keys())

    employee_evidence = retriever.retrieve_by_document_ids(
        all_document_ids,
        UserRole.EMPLOYEE,
    )

    responder_evidence = retriever.retrieve_by_document_ids(
        all_document_ids,
        UserRole.INCIDENT_RESPONDER,
    )

    assert all(
        item["access_level"] != "restricted"
        for item in employee_evidence
    )

    assert len(responder_evidence) >= len(employee_evidence)

    print("PASS: Employee cannot retrieve restricted evidence")
    print("PASS: Incident responder can retrieve authorized evidence")


def test_graph_rbac(graph):
    traversal = GraphTraversal(graph)

    restricted_nodes = [
        node_id
        for node_id, data in graph.nodes(data=True)
        if data.get("access_level") == "restricted"
    ]

    assert restricted_nodes, "No restricted graph nodes found"

    for node_id in restricted_nodes:

        try:
            traversal.get_relationship_paths(
                start_node=node_id,
                role=UserRole.EMPLOYEE,
                max_depth=2,
            )

        except PermissionError:
            pass

        else:
            raise AssertionError(
                f"Employee accessed restricted node: {node_id}"
            )

        traversal.get_relationship_paths(
            start_node=node_id,
            role=UserRole.INCIDENT_RESPONDER,
            max_depth=2,
        )

    print(
        f"PASS: Employee denied access to "
        f"{len(restricted_nodes)} restricted graph nodes"
    )

    print("PASS: Incident responder can traverse restricted nodes")
