
from app.graph.builder import KnowledgeGraphBuilder
from app.retrieval.graph_search import GraphSearch
from app.retrieval.evidence_retrieval import EvidenceRetriever
from app.ingestion.pipeline import run_ingestion
from app.security.permissions import UserRole


class GraphEvidenceEngine:

    def __init__(self, graph, chunks):
        self.graph_search = GraphSearch(graph)
        self.evidence_retriever = EvidenceRetriever(chunks)

    def search(self, entity_ids, role, max_depth=2):

        role = UserRole(role)

        if not isinstance(entity_ids, (list, tuple)):
            raise ValueError("Entity IDs must be a list or tuple")

        graph_paths = self.graph_search.search(
            entity_ids=entity_ids,
            role=role,
            max_depth=max_depth,
        )

        results = []

        for path in graph_paths:

            relationship_evidence = []

            for edge in path["relationships"]:

                source_document_id = edge["source_document_id"]

                evidence_chunks = (
                    self.evidence_retriever.retrieve_by_document_ids(
                        document_ids=[source_document_id],
                        role=role,
                    )
                )

                matching_evidence = []

                for chunk in evidence_chunks:

                    content = chunk["content"]

                    if (
                        edge["source"] in content
                        and edge["target"] in content
                    ):
                        matching_evidence.append({
                            "chunk_id": chunk["chunk_id"],
                            "document_id": chunk["document_id"],
                            "title": chunk["title"],
                            "document_type": chunk["document_type"],
                            "version": chunk["version"],
                            "content": content,
                            "access_level": chunk["access_level"],
                            "source_path": chunk["source_path"],
                        })

                relationship_evidence.append({
                    "source": edge["source"],
                    "target": edge["target"],
                    "relationship": edge["relationship"],
                    "source_document_id": source_document_id,
                    "matching_evidence": matching_evidence,
                    "evidence_found": bool(matching_evidence),
                    "evidence_method": "entity_id_co_occurrence",
                    "semantic_entailment_verified": False,
                })

            results.append({
                "start_entity": path["start_entity"],
                "nodes": path["nodes"],
                "relationships": path["relationships"],
                "depth": path["depth"],
                "relationship_evidence": relationship_evidence,
            })

        return results


def main():

    builder = KnowledgeGraphBuilder()
    graph = builder.build()

    ingestion_result = run_ingestion()
    chunks = ingestion_result["chunks"]

    engine = GraphEvidenceEngine(graph, chunks)

    print("GRAPH + PRECISE EVIDENCE WITH RBAC TEST")
    print("=" * 70)

    entity_ids = ["INC-001"]

    for role in UserRole:

        print(f"\nROLE: {role.value}")

        try:
            results = engine.search(
                entity_ids=entity_ids,
                role=role,
                max_depth=2,
            )

            print("Starting entity:", entity_ids[0])
            print("Graph paths:", len(results))

            for index, result in enumerate(results, start=1):

                print(f"\nRESULT {index}")

                print("Entity path:")

                for node in result["nodes"]:
                    print(
                        f"  {node['node_id']} "
                        f"({node['entity_type']}) "
                        f"- {node['name']}"
                    )

                print("Relationship evidence:")

                for evidence in result["relationship_evidence"]:

                    print(
                        f"  {evidence['source']} "
                        f"--{evidence['relationship']}--> "
                        f"{evidence['target']}"
                    )

                    print(
                        "  Source document:",
                        evidence["source_document_id"],
                    )

                    print(
                        "  Evidence found:",
                        evidence["evidence_found"],
                    )

                    print(
                        "  Evidence method:",
                        evidence["evidence_method"],
                    )

                    print(
                        "  Semantic entailment verified:",
                        evidence["semantic_entailment_verified"],
                    )

                    for chunk in evidence["matching_evidence"]:
                        print(
                            "  Matching chunk:",
                            chunk["chunk_id"],
                            "| Type:",
                            chunk["document_type"],
                            "| Version:",
                            chunk["version"],
                        )

        except PermissionError as error:
            print("ACCESS DENIED:", error)

    print("\nGRAPH EVIDENCE RBAC TEST COMPLETED")


if __name__ == "__main__":
    main()
