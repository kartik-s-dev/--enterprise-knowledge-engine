import csv
import re
from pathlib import Path

from app.security.permissions import AccessLevel


BASE_DIR = Path(__file__).resolve().parents[2]
CATALOG_DIR = BASE_DIR / "data" / "catalog"


def load_csv(filename):
    file_path = CATALOG_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(f"Missing catalog file: {file_path}")

    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def validate_unique_ids(records, id_field, filename, errors):
    seen = set()

    for row_number, record in enumerate(records, start=2):
        record_id = record.get(id_field, "").strip()

        if not record_id:
            errors.append(f"{filename}, row {row_number}: Missing {id_field}")
        elif record_id in seen:
            errors.append(
                f"{filename}, row {row_number}: Duplicate {id_field} {record_id}"
            )
        else:
            seen.add(record_id)

    return seen


def validate_access_levels(records, filename, errors):
    valid_levels = {level.value for level in AccessLevel}

    for row_number, record in enumerate(records, start=2):
        level = record.get("access_level", "").strip()

        if level not in valid_levels:
            errors.append(
                f"{filename}, row {row_number}: Invalid access_level '{level}'"
            )


def extract_markdown_field(content, field_name):
    pattern = rf"^{re.escape(field_name)}:\s*(.*?)\s*$"
    match = re.search(pattern, content, re.MULTILINE)

    return match.group(1).strip() if match else None


def extract_affected_services(content):
    section_match = re.search(
        r"^## Affected Services\s*$([\s\S]*?)(?=^## |\Z)",
        content,
        re.MULTILINE,
    )

    if not section_match:
        return set()

    service_ids = re.findall(
        r"^\s*-\s*(SVC-\d+)\s*:",
        section_match.group(1),
        re.MULTILINE,
    )

    return set(service_ids)


def validate_incident_documents(incidents, documents, errors):
    document_map = {
        document.get("document_id", "").strip(): document
        for document in documents
    }

    incident_document_ids = set()

    for row_number, incident in enumerate(incidents, start=2):
        incident_id = incident.get("incident_id", "").strip()
        source_document_id = incident.get("source_document_id", "").strip()

        if not source_document_id:
            continue

        if source_document_id in incident_document_ids:
            errors.append(
                f"incidents.csv, row {row_number}: "
                f"Duplicate source document reference '{source_document_id}'"
            )

        incident_document_ids.add(source_document_id)

        document = document_map.get(source_document_id)

        if document is None:
            continue

        if document.get("document_type", "").strip() != "incident_report":
            errors.append(
                f"{incident_id}: Source document {source_document_id} "
                f"is not an incident_report"
            )
            continue

        source_path = document.get("source_path", "").strip()
        full_path = (BASE_DIR / source_path).resolve()

        if not full_path.is_relative_to(BASE_DIR) or not full_path.is_file():
            continue

        try:
            content = full_path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            errors.append(
                f"{incident_id}: Cannot read {source_document_id}: {exc}"
            )
            continue

        expected_fields = {
            "Document ID": source_document_id,
            "Incident ID": incident_id,
            "Title": incident.get("title", "").strip(),
            "Severity": incident.get("severity", "").strip(),
            "Status": incident.get("status", "").strip(),
            "Created": incident.get("created_at", "").strip(),
            "Access Level": incident.get("access_level", "").strip(),
        }

        for field_name, expected_value in expected_fields.items():
            actual_value = extract_markdown_field(content, field_name)

            if actual_value is None:
                errors.append(
                    f"{source_document_id}: Missing Markdown field '{field_name}'"
                )
            elif actual_value != expected_value:
                errors.append(
                    f"{source_document_id}: {field_name} mismatch "
                    f"(catalog='{expected_value}', document='{actual_value}')"
                )

        document_access = document.get("access_level", "").strip()
        incident_access = incident.get("access_level", "").strip()

        if document_access != incident_access:
            errors.append(
                f"{source_document_id}: documents.csv access_level "
                f"'{document_access}' does not match incidents.csv "
                f"'{incident_access}'"
            )

        expected_services = {
            item.strip()
            for item in incident.get("affected_services", "").split(";")
            if item.strip()
        }

        actual_services = extract_affected_services(content)

        if not actual_services:
            errors.append(
                f"{source_document_id}: Missing or invalid affected services section"
            )
        elif actual_services != expected_services:
            errors.append(
                f"{source_document_id}: Affected services mismatch "
                f"(catalog={sorted(expected_services)}, "
                f"document={sorted(actual_services)})"
            )

    incident_report_ids = {
        document.get("document_id", "").strip()
        for document in documents
        if document.get("document_type", "").strip() == "incident_report"
    }

    unreferenced_reports = incident_report_ids - incident_document_ids

    for document_id in sorted(unreferenced_reports):
        errors.append(
            f"{document_id}: Incident report is not referenced by incidents.csv"
        )


def validate_catalog():
    errors = []

    services = load_csv("services.csv")
    teams = load_csv("teams.csv")
    incidents = load_csv("incidents.csv")
    documents = load_csv("documents.csv")

    service_ids = validate_unique_ids(
        services, "service_id", "services.csv", errors
    )
    team_ids = validate_unique_ids(
        teams, "team_id", "teams.csv", errors
    )
    validate_unique_ids(incidents, "incident_id", "incidents.csv", errors)
    document_ids = validate_unique_ids(
        documents, "document_id", "documents.csv", errors
    )

    validate_access_levels(services, "services.csv", errors)
    validate_access_levels(teams, "teams.csv", errors)
    validate_access_levels(incidents, "incidents.csv", errors)
    validate_access_levels(documents, "documents.csv", errors)

    # Validate document source files and entity references.
    for row_number, document in enumerate(documents, start=2):
        source_path = document.get("source_path", "").strip()
        service_id = document.get("service_id", "").strip()
        team_id = document.get("team_id", "").strip()

        if not source_path:
            errors.append(
                f"documents.csv, row {row_number}: Missing source_path"
            )
        elif not (BASE_DIR / source_path).is_file():
            errors.append(
                f"documents.csv, row {row_number}: Source file not found: "
                f"{source_path}"
            )

        if service_id and service_id not in service_ids:
            errors.append(
                f"documents.csv, row {row_number}: Unknown service '{service_id}'"
            )

        if team_id and team_id not in team_ids:
            errors.append(
                f"documents.csv, row {row_number}: Unknown team '{team_id}'"
            )

    # Validate service ownership and dependencies.
    for row_number, service in enumerate(services, start=2):
        owner = service.get("owner_team_id", "").strip()

        if owner not in team_ids:
            errors.append(
                f"services.csv, row {row_number}: Unknown owner team '{owner}'"
            )

        dependencies = service.get("dependencies", "").strip()

        if dependencies:
            for dependency in dependencies.split(";"):
                dependency = dependency.strip()

                if dependency not in service_ids:
                    errors.append(
                        f"services.csv, row {row_number}: "
                        f"Unknown dependency '{dependency}'"
                    )

    # Validate incident-to-service and incident-to-document references.
    for row_number, incident in enumerate(incidents, start=2):
        affected_services = incident.get("affected_services", "").strip()

        if not affected_services:
            errors.append(
                f"incidents.csv, row {row_number}: Missing affected_services"
            )
        else:
            for service_id in affected_services.split(";"):
                service_id = service_id.strip()

                if service_id not in service_ids:
                    errors.append(
                        f"incidents.csv, row {row_number}: "
                        f"Unknown affected service '{service_id}'"
                    )

        source_document_id = incident.get("source_document_id", "").strip()

        if not source_document_id:
            errors.append(
                f"incidents.csv, row {row_number}: Missing source_document_id"
            )
        elif source_document_id not in document_ids:
            errors.append(
                f"incidents.csv, row {row_number}: "
                f"Unknown source document '{source_document_id}'"
            )

    # Validate incident catalog against Markdown source documents.
    validate_incident_documents(incidents, documents, errors)

    if errors:
        print("CATALOG VALIDATION FAILED")

        for error in errors:
            print(f"- {error}")

        return False

    print("CATALOG VALIDATION PASSED")
    print(f"Services: {len(services)}")
    print(f"Teams: {len(teams)}")
    print(f"Incidents: {len(incidents)}")
    print(f"Documents: {len(documents)}")
    print("Document source paths: VALID")
    print("Document entity references: VALID")
    print("Incident evidence references: VALID")
    print(f"Incident Markdown consistency: VALID ({len(incidents)} reports)")

    return True


if __name__ == "__main__":
    if not validate_catalog():
        raise SystemExit(1)
