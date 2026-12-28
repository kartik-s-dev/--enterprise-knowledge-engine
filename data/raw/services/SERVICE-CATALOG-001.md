
# Enterprise Service Catalog

Document ID: SERVICE-CATALOG-001
Document Type: service_catalog
Version: 1
Access Level: internal
Created: 2026-12-22

## Purpose

This document defines the ownership and dependency relationships
of enterprise services.

It is the authoritative evidence source for service ownership
and declared service dependencies in this synthetic environment.

## Service Ownership

| Service ID | Service Name | Owner Team |
|---|---|---|
| SVC-001 | API Gateway | TEAM-001 |
| SVC-002 | Identity Service | TEAM-003 |
| SVC-003 | Token Service | TEAM-003 |
| SVC-004 | Customer Profile Service | TEAM-005 |
| SVC-005 | Payment Orchestrator | TEAM-002 |
| SVC-006 | Payment Ledger | TEAM-002 |
| SVC-007 | Payment Processor | TEAM-002 |
| SVC-008 | Notification Service | TEAM-005 |
| SVC-009 | Order Service | TEAM-005 |
| SVC-010 | Inventory Service | TEAM-005 |
| SVC-011 | Product Catalog Service | TEAM-005 |
| SVC-012 | Search Service | TEAM-005 |
| SVC-013 | Checkout Service | TEAM-005 |
| SVC-014 | Pricing Service | TEAM-005 |
| SVC-015 | Fraud Detection Service | TEAM-002 |
| SVC-016 | Risk Scoring Service | TEAM-002 |
| SVC-017 | Data Ingestion Service | TEAM-004 |
| SVC-018 | Event Bus | TEAM-001 |
| SVC-019 | Analytics Service | TEAM-004 |
| SVC-020 | Monitoring Service | TEAM-001 |
| SVC-021 | Configuration Service | TEAM-001 |
| SVC-022 | Secrets Management Service | TEAM-003 |
| SVC-023 | Deployment Service | TEAM-001 |
| SVC-024 | Audit Logging Service | TEAM-006 |
| SVC-025 | Incident Management Service | TEAM-006 |

## Dependency Relationships

| Source Service | Depends On |
|---|---|
| SVC-001 | SVC-002, SVC-003 |
| SVC-003 | SVC-002 |
| SVC-004 | SVC-002 |
| SVC-005 | SVC-006, SVC-007, SVC-015 |
| SVC-007 | SVC-006 |
| SVC-008 | SVC-018 |
| SVC-009 | SVC-004, SVC-010, SVC-013 |
| SVC-012 | SVC-011 |
| SVC-013 | SVC-001, SVC-014, SVC-005 |
| SVC-014 | SVC-011 |
| SVC-015 | SVC-016 |
| SVC-017 | SVC-018 |
| SVC-019 | SVC-017 |
| SVC-020 | SVC-018 |
| SVC-023 | SVC-021, SVC-022 |
| SVC-024 | SVC-018 |
| SVC-025 | SVC-020, SVC-024 |

## Evidence Scope

This document supports:

- Service-to-team ownership relationships.
- Declared service-to-service dependencies.
- Knowledge graph construction for the service catalog.

It does not establish incident history, incident severity,
or incident resolution status.

For incident evidence, refer to the corresponding incident reports.
