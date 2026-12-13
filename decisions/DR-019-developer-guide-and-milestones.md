---
id: DR-019
title: Developer guide and generated milestones
status: Decided
date: 2026-12-12
---

## Context

Phase 6 hands the spec to developers. The Phase 3 plan puts the developer guide at the spec root and the milestones in the handoff. CONV-001 needs a DR to add files to the layout. CONV-005 keeps lists of IDs out of prose, so the per-milestone lists of requirements, controls, UX tasks and cases are generated, not hand-written.

## Decision

1. Add to the layout table of DOC-CONV §2:

| Path | Contents | Owner doc |
|---|---|---|
| `DEVELOPER.md` | How a developer builds a variant from this spec: reading order, rules, workflow, repository hygiene | DOC-CONV |
| `delivery/milestones.yaml` | The milestones of the first variant: each one's stage, goal, areas and explicitly placed items | DOC-PRODUCT |
| `generated/milestones/` | One issue-ready file per milestone, listing its requirements, controls, UX tasks, screens and cases | generated |

2. Add check 14 to DOC-CONV §10: every requirement, security control, UX task and test case belongs to exactly one milestone in `delivery/milestones.yaml`. It enforces this DR.
3. A milestone is done when one recorded run (DOC-VERIFY §9) passes every case of that milestone and of every earlier one. A stage is complete when its last milestone is done (DOC-PRODUCT §3, DOC-VERIFY §10).

## Consequences

- The milestone files can be copied into an issue tracker as they are, one issue per milestone.
- Moving an item between milestones is an edit to `delivery/milestones.yaml`, checked by specgen.

## Alternatives rejected

- **Hand-written milestone lists.** They break CONV-005 and drift from the requirements.
- **One milestone per stage.** S1 holds most of the requirements, which is too much for one unit of work.

## Affects

DOC-CONV §2, §10; DOC-PRODUCT (*Facts owned here*).

## Supersedes (old set)

none
