
from app.graph.builder import KnowledgeGraphBuilder
from app.security.permissions import UserRole, AccessLevel, can_access


class GraphTraversal:

    def __init__(self, graph):
        self.graph = graph

    def is_node_accessible(self, node_id, role):
        if node_id not in self.graph:
            return False

        access_level = self.graph.nodes[node_id].get("access_level")

        if access_level is None:
            return False

        try:
            access_level = AccessLevel(access_level)
        except ValueError:
            return False

        return can_access(role, access_level)

    def is_edge_accessible(self, edge_data, role):
        access_level = edge_data.get("access_level")

        if access_level is None:
            return False

        try:
            access_level = AccessLevel(access_level)
        except ValueError:
            return False

        return can_access(role, access_level)

    def get_node_details(self, node_id, role):
        if not self.is_node_accessible(node_id, role):
            return None

        data = self.graph.nodes[node_id]

        return {
            "node_id": node_id,
            "entity_type": data["entity_type"],
            "name": data["name"],
            "access_level": data["access_level"],
        }

    def get_relationship_paths(
        self,
        start_node,
        role,
        max_depth=2,
        allowed_relationships=None,
    ):
        role = UserRole(role)

        if start_node not in self.graph:
            raise ValueError(
                f"Unknown starting node: {start_node}"
            )

        if not self.is_node_accessible(start_node, role):
            raise PermissionError(
                f"Role '{role.value}' cannot access "
                f"starting node '{start_node}'"
            )

        if max_depth < 1:
            raise ValueError("max_depth must be at least 1")

        if max_depth > 3:
            raise ValueError("Maximum traversal depth is 3")

        if allowed_relationships is None:
            allowed_relationships = {
                "OWNED_BY",
                "DEPENDS_ON",
                "AFFECTS",
            }

        paths = []

        def explore(current_node, visited_nodes, path_edges):
            if len(path_edges) >= max_depth:
                return

            for _, target, edge_data in self.graph.out_edges(
                current_node,
                data=True,
            ):
                relationship = edge_data.get("relationship")

                if relationship not in allowed_relationships:
                    continue

                if target in visited_nodes:
                    continue

                if not self.is_node_accessible(target, role):
                    continue

                if not self.is_edge_accessible(edge_data, role):
                    continue

                edge_evidence = {
                    "source": current_node,
                    "target": target,
                    "relationship": relationship,
                    "source_document_id": edge_data[
                        "source_document_id"
                    ],
                    "source_path": edge_data["source_path"],
                    "access_level": edge_data["access_level"],
                }

                next_edges = path_edges + [edge_evidence]
                next_nodes = visited_nodes + [target]

                node_details = [
                    self.get_node_details(node_id, role)
                    for node_id in next_nodes
                ]

                paths.append({
                    "nodes": node_details,
                    "relationships": next_edges,
                    "depth": len(next_edges),
                })

                explore(
                    target,
                    next_nodes,
                    next_edges,
                )

        explore(start_node, [start_node], [])

        return paths


def main():
    builder = KnowledgeGraphBuilder()
    graph = builder.build()

    traversal = GraphTraversal(graph)

    test_cases = [
        {
            "start": "INC-001",
            "description": "Payment incident affected services",
            "depth": 2,
        },
        {
            "start": "SVC-005",
            "description": "Payment Orchestrator ownership and dependencies",
            "depth": 2,
        },
    ]

    print("KNOWLEDGE GRAPH TRAVERSAL WITH RBAC")

    for role in UserRole:
        print("\n" + "=" * 65)
        print("ROLE:", role.value)
        print("=" * 65)

        for test in test_cases:
            print("\nQUERY:", test["description"])
            print("START NODE:", test["start"])

            try:
                paths = traversal.get_relationship_paths(
                    start_node=test["start"],
                    role=role,
                    max_depth=test["depth"],
                )

                print("Accessible paths:", len(paths))

                for path in paths:
                    node_ids = [
                        node["node_id"]
                        for node in path["nodes"]
                    ]
                    print("Path:", " -> ".join(node_ids))

            except PermissionError as error:
                print("ACCESS DENIED:", error)

    print("\nGRAPH RBAC TRAVERSAL TEST COMPLETED")


if __name__ == "__main__":
    main()
