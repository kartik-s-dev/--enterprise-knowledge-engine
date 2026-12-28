from app.ingestion import validate_catalog


def make_incident():
    return {
        "incident_id": "INC-001",
        "title": "Payment Processing Degradation",
        "severity": "SEV-1",
        "status": "Resolved",
        "created_at": "2026-10-12",
        "access_level": "restricted",
        "affected_services": "SVC-005;SVC-007",
        "source_document_id": "DOC-001",
    }


def make_document():
    return {
        "document_id": "DOC-001",
        "document_type": "incident_report",
        "source_path": "DOC-001.md",
        "access_level": "restricted",
    }


def make_markdown():
    return """# Incident Report: INC-001

Document ID: DOC-001
Incident ID: INC-001
Title: Payment Processing Degradation
Severity: SEV-1
Status: Resolved
Created: 2026-10-12
Access Level: restricted

## Summary

Synthetic incident test.

## Affected Services

- SVC-005: Payment Orchestrator
- SVC-007: Payment Processor

## Technical Findings

Test evidence.
"""


def run_validation(tmp_path, monkeypatch, content):
    monkeypatch.setattr(validate_catalog, "BASE_DIR", tmp_path)

    (tmp_path / "DOC-001.md").write_text(
        content,
        encoding="utf-8",
    )

    errors = []

    validate_catalog.validate_incident_documents(
        [make_incident()],
        [make_document()],
        errors,
    )

    return errors


def test_valid_incident_document(tmp_path, monkeypatch):
    errors = run_validation(
        tmp_path,
        monkeypatch,
        make_markdown(),
    )

    assert errors == []

    print("PASS: Valid incident document accepted")


def test_severity_mismatch_rejected(tmp_path, monkeypatch):
    content = make_markdown().replace(
        "Severity: SEV-1",
        "Severity: SEV-2",
    )

    errors = run_validation(tmp_path, monkeypatch, content)

    assert any("Severity mismatch" in error for error in errors)

    print("PASS: Severity mismatch detected")


def test_affected_services_mismatch_rejected(tmp_path, monkeypatch):
    content = make_markdown().replace(
        "- SVC-007: Payment Processor",
        "- SVC-006: Payment Ledger",
    )

    errors = run_validation(tmp_path, monkeypatch, content)

    assert any("Affected services mismatch" in error for error in errors)

    print("PASS: Affected services mismatch detected")


def test_missing_markdown_field_rejected(tmp_path, monkeypatch):
    content = make_markdown().replace(
        "Status: Resolved\n",
        "",
    )

    errors = run_validation(tmp_path, monkeypatch, content)

    assert any("Missing Markdown field 'Status'" in error for error in errors)

    print("PASS: Missing Markdown field detected")
