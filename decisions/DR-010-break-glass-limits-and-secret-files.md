---
id: DR-010
title: Break-glass attempt limits, and secret references are mounted files in v1
status: Decided
date: 2026-11-16
---

## Context

SEC-009 limits failed break-glass sign-ins with two parameters that DOC-REQ did not yet define (OQ-020). SEC-011 allowed secret references without saying what form they take (OQ-021).

## Decision

1. Two parameters are added to DOC-REQ §1:

| ID | Meaning | Default | Range or hard maximum | Unit | Admin-settable | Status | Source |
|---|---|---|---|---|---|---|---|
| PRM-BREAK-GLASS-MAX-ATTEMPTS | Most failed break-glass sign-ins allowed in one attempt window | 5 | fixed | attempts | no | Decided | DR-010 |
| PRM-BREAK-GLASS-ATTEMPT-WINDOW | Length of the attempt window | 15 | fixed | minutes | no | Decided | DR-010 |

2. In v1, a secret reference names a mounted secret file, as `file:<absolute path>`. No external secret manager is supported in v1.
3. DOC-PRODUCT §5 (Beyond v1) gains a row: **Secret managers** — secret references to named secrets in external secret managers.

## Consequences

- FR-IAM-006 gains a parameter line naming both parameters.
- SEC-011 states the `file:` form and no longer points at OQ-021.
- DOC-ARCH's configuration reference uses `file:` references.

## Alternatives rejected

- **Support named secrets in external secret managers in v1.** Each manager is its own integration and test matrix; none is needed to run v1.

## Affects

DOC-REQ §1, FR-IAM-006; SEC-009; SEC-011; DOC-PRODUCT §5; DOC-ARCH.

## Supersedes (old set)

none
