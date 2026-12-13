---
id: DR-008
title: No access scoping in v1
status: Decided
date: 2026-11-16
---

## Context

OQ-008 asked whether a role applies to every broker profile in an installation, or only to some (per team, broker or queue). The decided rule that an operation record is readable only by "users allowed to see that queue" implied scoping, but no scoping rule existed, and THR-018 (a user reaching another team's queues) had no answer.

## Decision

1. In v1, a role applies to every broker profile and every queue in the installation. There is no scoping by team, broker profile or queue.
2. Teams that need separation run separate installations.
3. "Users allowed to see that queue" means users whose role holds the capability the API operation needs (`model/roles.yaml`).
4. DOC-PRODUCT §5 (Beyond v1) gains a row: **Access scoping** — limiting an identity mapping to some broker profiles.
5. THR-018 is answered as an accepted limit of v1, by this DR.

## Consequences

- No scope check is added to any request or list.
- FR-IAM-003 and FR-AUD-005 lose their notes that pointed at OQ-008.
- A future scoping change adds a dimension to `model/roles.yaml` and is a minor version (new optional behaviour) if mappings default to "all".

## Alternatives rejected

- **Scope per broker profile in v1.** Adds a scope check to every request and every list, for a need no stage of v1 depends on.
- **Scope per team.** The largest change, and it introduces a new entity (team) with its own administration.

## Affects

DOC-PRODUCT §5; FR-IAM-003; FR-AUD-005; DOC-SECURITY (scoping paragraph, THR-018); `model/roles.yaml`.

## Supersedes (old set)

none
