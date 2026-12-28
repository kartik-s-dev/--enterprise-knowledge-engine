
from app.graph.builder import KnowledgeGraphBuilder
from app.graph.traversal import GraphTraversal
from app.security.permissions import UserRole


class GraphSearch:

    def __init__(self, graph):
        self.graph = graph
        self.traversal = GraphTraversal(graph)

    def search(
        self,
        entity_ids,
        role,
        max_depth=2,
        allowed_relationships=None,
    ):
        role = UserRole(role)
        results = []

        for entity_id in entity_ids:

            if entity_id not in self.graph:
                continue

            paths = self.traversal.get_relationship_paths(
                start_node=entity_id,
                role=role,
                max_depth=max_depth,
                allowed_relationships=allowed_relationships,
            )

            for path in paths:
                results.append({
                    "start_entity": entity_id,
                    "nodes": path["nodes"],
                    "relationships": path["relationships"],
                    "depth": path["depth"],
                })

        return results


def main():

    builder = KnowledgeGraphBuilder()
    graph = builder.build()

    graph_search = GraphSearch(graph)

    print("GRAPH SEARCH WITH RBAC TEST")
    print("=" * 65)

    query_entities = ["INC-001"]

    for role in UserRole:

        print(f"\nROLE: {role.value}")

        try:
            results = graph_search.search(
                entity_ids=query_entities,
                role=role,
                max_depth=2,
            )

            print("Starting entities:", query_entities)
            print("Total accessible graph paths:", len(results))

            for index, result in enumerate(results, start=1):

                print(f"\nRESULT {index}")
                print("Starting entity:", result["start_entity"])
                print("Traversal depth:", result["depth"])

                print("Entity path:")

                for node in result["nodes"]:
                    print(
                        f"  {node['node_id']} "
                        f"({node['entity_type']}) "
                        f"- {node['name']}"
                    )

                print("Relationship evidence:")

                for edge in result["relationships"]:
                    print(
                        f"  {edge['source']} "
                        f"--{edge['relationship']}--> "
                        f"{edge['target']}"
                    )

                    print(
                        f"  Source document: "
                        f"{edge['source_document_id']}"
                    )

        except PermissionError as error:
            print("ACCESS DENIED:", error)

    print("\nGRAPH SEARCH RBAC TEST COMPLETED")


if __name__ == "__main__":
    main()
