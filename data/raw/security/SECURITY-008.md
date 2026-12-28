# Credential and Secret Handling Guidelines

## Document Information

- Document ID: DOC-098
- Document Type: Security and access reference
- Owner Team: TEAM-006 — Security Operations
- Access Level: restricted
- Version: 1
- Classification: Synthetic project documentation

## 1. Purpose

This document describes security and access-control principles for the Enterprise Knowledge Intelligence Engine.

It uses the permission definitions implemented in app/security/permissions.py as its source of truth.

## 2. Implemented Roles

The application defines two roles:

- employee
- incident_responder

## 3. Implemented Access Levels

The application defines three access levels:

- public
- internal
- restricted

## 4. Implemented Permission Matrix

Employee:
- Public evidence: allowed.
- Internal evidence: allowed.
- Restricted evidence: denied.

Incident responder:
- Public evidence: allowed.
- Internal evidence: allowed.
- Restricted evidence: allowed.

The permission function can_access(role, access_level) checks whether the requested access level belongs to the role's configured permission set.

## 5. Security Handling Guidelines

- Apply authorization before returning protected evidence.
- Do not expose restricted evidence to unauthorized roles.
- Avoid placing credentials or secrets in documents.
- Preserve source-document access metadata.
- Record authorization failures where appropriate.
- Validate access behavior through automated tests.

## 6. Verification Reference

The project includes RBAC security tests covering employee and incident-responder access to restricted evidence.

The intended security property is that unauthorized users must not receive restricted evidence through retrieval or graph traversal.

## 7. Implemented Versus Recommended Controls

Implemented in the inspected permission module:
- Two user roles.
- Three access levels.
- Role-to-access-level mapping.
- can_access authorization function.

Not established by this module alone:
- Centralized identity-provider integration.
- Multi-factor authentication.
- Credential rotation.
- Complete audit logging.
- Periodic access certification.
- Production identity lifecycle management.

These controls require separate implementation and verification.

## 8. Evidence Scope and Limitations

This is synthetic project documentation based on the inspected permission configuration.

It describes the configured role and access-level mapping. It does not independently prove the security of every API, retrieval, graph or deployment path.

Security claims must be supported by relevant implementation inspection and automated tests.
