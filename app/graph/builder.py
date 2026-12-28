
import csv
from pathlib import Path

import networkx as nx


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CATALOG_DIR = PROJECT_ROOT / "data" / "catalog"


class KnowledgeGraphBuilder:

    def __init__(self):
        self.graph = nx.MultiDiGraph()

    @staticmethod
    def load_csv(filename):
        file_path = CATALOG_DIR / filename

        with file_path.open(
            mode="r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            return list(csv.DictReader(file))

    def add_service_nodes(self):
        services = self.load_csv("services.csv")

        for service in services:
            self.graph.add_node(
                service["service_id"],
                entity_type="Service",
                name=service["service_name"],
                access_level=service["access_level"],
                criticality=service["criticality"],
            )

    def add_team_nodes(self):
        teams = self.load_csv("teams.csv")

        for team in teams:
            self.graph.add_node(
                team["team_id"],
                entity_type="Team",
                name=team["team_name"],
                access_level=team["access_level"],
            )

    def add_incident_nodes(self):
        incidents = self.load_csv("incidents.csv")

        for incident in incidents:
            self.graph.add_node(
                incident["incident_id"],
                entity_type="Incident",
                name=incident["title"],
                access_level=incident["access_level"],
                severity=incident["severity"],
                status=incident["status"],
            )

    def add_ownership_relationships(self):
        services = self.load_csv("services.csv")

        for service in services:
            source = service["service_id"]
            target = service["owner_team_id"]

            self.graph.add_edge(
                source,
                target,
                relationship="OWNED_BY",
                source_document_id="SERVICE-CATALOG-001",
                source_path="data/raw/services/SERVICE-CATALOG-001.md",
                access_level="internal",
            )

    def add_dependency_relationships(self):
        services = self.load_csv("services.csv")

        for service in services:
            dependencies = service["dependencies"].strip()

            if not dependencies:
                continue

            for dependency_id in dependencies.split(";"):
                dependency_id = dependency_id.strip()

                if not dependency_id:
                    continue

                self.graph.add_edge(
                    service["service_id"],
                    dependency_id,
                    relationship="DEPENDS_ON",
                    source_document_id="SERVICE-CATALOG-001",
                    source_path="data/raw/services/SERVICE-CATALOG-001.md",
                    access_level="internal",
                )

    def add_incident_relationships(self):
        incidents = self.load_csv("incidents.csv")

        for incident in incidents:
            affected_services = incident["affected_services"].strip()

            if not affected_services:
                continue

            for service_id in affected_services.split(";"):
                service_id = service_id.strip()

                if not service_id:
                    continue

                self.graph.add_edge(
                    incident["incident_id"],
                    service_id,
                    relationship="AFFECTS",
                    source_document_id=incident["source_document_id"],
                    source_path=(
                        f"data/raw/incidents/"
                        f"{incident['source_document_id']}.md"
                    ),
                    access_level=incident["access_level"],
                )

    def build(self):
        self.add_service_nodes()
        self.add_team_nodes()
        self.add_incident_nodes()

        self.add_ownership_relationships()
        self.add_dependency_relationships()
        self.add_incident_relationships()

        return self.graph


def main():
    builder = KnowledgeGraphBuilder()
    graph = builder.build()

    entity_types = {
        data["entity_type"]
        for _, data in graph.nodes(data=True)
    }

    relationship_types = {
        data["relationship"]
        for _, _, data in graph.edges(data=True)
    }

    print("KNOWLEDGE GRAPH BUILD TEST")
    print("=" * 50)

    print("Total nodes:", graph.number_of_nodes())
    print("Total relationships:", graph.number_of_edges())

    print("\nEntity types:", sorted(entity_types))
    print("Relationship types:", sorted(relationship_types))

    print("\nNODE COUNTS")

    for entity_type in sorted(entity_types):
        count = sum(
            1
            for _, data in graph.nodes(data=True)
            if data["entity_type"] == entity_type
        )

        print(f"{entity_type}: {count}")

    print("\nRELATIONSHIP COUNTS")

    for relationship in sorted(relationship_types):
        count = sum(
            1
            for _, _, data in graph.edges(data=True)
            if data["relationship"] == relationship
        )

        print(f"{relationship}: {count}")

    print("\nKNOWLEDGE GRAPH BUILD COMPLETED")


if __name__ == "__main__":
    main()
