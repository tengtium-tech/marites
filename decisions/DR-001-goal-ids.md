---
id: DR-001
title: Add goal IDs to the ID scheme
status: Decided
date: 2026-11-16
---

## Context

DOC-PRODUCT states one goal per role and needs a stable way to cite them. DOC-REQ will state which goal each requirement serves. DOC-CONV §4 has no ID kind for goals, and DOC-CONV is `Decided`, so adding one needs a decision record (CONV-028).

## Decision

Add this row to the ID table in DOC-CONV §4:

| Kind | Format | Example | Defined in |
|---|---|---|---|
| Goal | `G-<n>` | `G-3` | DOC-PRODUCT |

Add a `Goals:` field to the requirement template in DOC-CONV §7.2, after `Stage:`. Its value is one or more goal IDs.

Add a specgen check: every requirement names at least one goal, and every goal is served by at least one requirement.

## Consequences

- Each requirement in DOC-REQ carries `Goals: G-…`.
- `generated/traceability.md` gains a goal → requirement view.
- Version: the spec is unreleased (0.1.0), so no bump is made now. The first release carries this change.

## Alternatives rejected

- **Cite goals by name.** Names change, and specgen cannot check them.
- **No goals; trace requirements to stages only.** A stage says *when*, not *why*. It cannot show that a requirement serves no one.

## Affects

DOC-CONV §4, §7.2, §10; DOC-PRODUCT §2; every requirement in DOC-REQ.

## Supersedes (old set)

none
