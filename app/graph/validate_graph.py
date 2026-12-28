
import csv
from pathlib import Path

from app.graph.builder import KnowledgeGraphBuilder


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DOCUMENT_CATALOG = PROJECT_ROOT / "data" / "catalog" / "documents.csv"

ALLOWED_ENTITIES = {
    "Service",
    "Team",
    "Incident",
}

ALLOWED_RELATIONSHIPS = {
    "OWNED_BY",
    "DEPENDS_ON",
    "AFFECTS",
}

VALID_ACCESS_LEVELS = {
    "public",
    "internal",
    "restricted",
}

EXPECTED_DIRECTIONS = {
    "OWNED_BY": ("Service", "Team"),
    "DEPENDS_ON": ("Service", "Service"),
    "AFFECTS": ("Incident", "Service"),
}


def load_document_catalog():
    if not DOCUMENT_CATALOG.is_file():
        raise FileNotFoundError(
            f"Document catalog not found: {DOCUMENT_CATALOG}"
        )

    documents = {}

    with DOCUMENT_CATALOG.open(
        "r",
       encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            document_id = row.get("document_id")
            if not document_id:
                continue

            documents[document_id] = row

    return documents


def validate_graph(graph):
    errors = []
    documents = load_document_catalog()

    # Validate entity types and node access levels
    for node_id, data in graph.nodes(data=True):
        entity_type = data.get("entity_type")

        if entity_type not in ALLOWED_ENTITIES:
            errors.append(
                f"Invalid entity type on node {node_id}"
            )

        access_level = data.get("access_level")

        if access_level not in VALID_ACCESS_LEVELS:
            errors.append(
                f"Invalid access level on node {node_id}: "
                f"{access_level}"
            )

    # Validate relationships, provenance and edge permissions
    for source, target, data in graph.edges(data=True):
        relationship = data.get("relationship")

        if relationship not in ALLOWED_RELATIONSHIPS:
            errors.append(
                f"Invalid relationship: {source} -> {target}"
            )
            continue

        source_type = graph.nodes[source].get("entity_type")
        target_type = graph.nodes[target].get("entity_type")

        expected_source, expected_target = (
            EXPECTED_DIRECTIONS[relationship]
        )

        if (source_type, target_type) != (
            expected_source,
            expected_target,
        ):
            errors.append(
                f"Invalid direction for {relationship}: "
                f"{source} -> {target}"
            )

        # Validate provenance
        document_id = data.get("source_document_id")
        source_path = data.get("source_path")

        if not document_id or not source_path:
            errors.append(
                f"Missing provenance: {source} -> {target}"
            )
            continue

        document = documents.get(document_id)

        if document is None:
            errors.append(
                f"Unregistered source document: {document_id}"
            )
            continue

        # Validate source path
        resolved_path = (PROJECT_ROOT / source_path).resolve()

        if not resolved_path.is_relative_to(PROJECT_ROOT):
            errors.append(
                f"Source path escapes project directory: {source_path}"
            )
        elif not resolved_path.is_file():
            errors.append(
                f"Source document does not exist: {source_path}"
            )

        registered_path = document.get("source_path", "")

        if source_path != registered_path:
            errors.append(
                f"Source path does not match catalog for {document_id}"
            )

        # Validate edge access level
        edge_access = data.get("access_level")
        document_access = document.get("access_level")

        if edge_access not in VALID_ACCESS_LEVELS:
            errors.append(
                f"Invalid edge access level: "
                f"{source} -> {target}: {edge_access}"
            )

        if document_access not in VALID_ACCESS_LEVELS:
            errors.append(
                f"Invalid catalog access level for {document_id}: "
                f"{document_access}"
            )

        elif edge_access != document_access:
            errors.append(
                f"Edge ACL mismatch for {source} -> {target}: "
                f"edge={edge_access}, document={document_access}"
            )

    # Validate exact entity and relationship types
    actual_entities = {
        data["entity_type"]
        for _, data in graph.nodes(data=True)
        if "entity_type" in data
    }

    actual_relationships = {
        data["relationship"]
        for _, _, data in graph.edges(data=True)
        if "relationship" in data
    }

    if actual_entities != ALLOWED_ENTITIES:
        errors.append("Entity type set does not match schema")

    if actual_relationships != ALLOWED_RELATIONSHIPS:
        errors.append("Relationship type set does not match schema")

    return errors


def main():
    builder = KnowledgeGraphBuilder()
    graph = builder.build()

    print("KNOWLEDGE GRAPH INTEGRITY VALIDATION")
    print("=" * 55)

    errors = validate_graph(graph)

    print("Nodes checked:", graph.number_of_nodes())
    print("Relationships checked:", graph.number_of_edges())

    if errors:
        print("\nVALIDATION FAILED")

        for error in errors:
            print("-", error)

        raise SystemExit(1)

    print("\nEntity schema: VALID")
    print("Relationship schema: VALID")
    print("Relationship directions: VALID")
    print("Edge provenance: VALID")
    print("Source document paths: VALID")
    print("Node access levels: VALID")
    print("Edge access levels: VALID")
    print("Source document ACL consistency: VALID")

    print("\nGRAPH INTEGRITY VALIDATION PASSED")


if __name__ == "__main__":
    main()
