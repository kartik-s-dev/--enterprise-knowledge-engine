# Service Relationship Architecture: Fraud Detection Service

## Document Information

- Document ID: DOC-050
- Service ID: SVC-015
- Service Name: Fraud Detection Service
- Owner Team: TEAM-002 — Payments Engineering
- Access Level: restricted
- Criticality: critical

## Service Description

Identifies potentially fraudulent transactions

## Declared Outgoing Dependencies

- SVC-016 — Risk Scoring Service

## Declared Incoming Dependencies

- SVC-005 — Payment Orchestrator

## Architecture Interpretation

This document records the service ownership and dependency relationships declared in the synthetic enterprise service catalog.

An outgoing dependency identifies another service that this service is declared to depend on. An incoming dependency identifies a service whose catalog entry declares this service as a dependency.

These relationships describe catalog-level architecture metadata. They do not establish runtime call order, network protocols, deployment topology, availability, latency, or actual runtime dependency health.

## Evidence Scope and Limitations

- Source of facts: synthetic enterprise service catalog.
- Ownership and dependency statements reflect catalog metadata.
- No runtime traces, API specifications, deployment records, or production telemetry are represented.
- This document is synthetic and is intended for project evaluation.
